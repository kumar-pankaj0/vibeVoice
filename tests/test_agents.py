from unittest.mock import Mock, patch
from openai import OpenAIError

from src.agents.tools import read_files, search_files
from src.agents.agents import execute_tool, run_agent


def make_tool_call(call_id: str, name: str, arguments: str) -> Mock:
    """Build a fake OpenAI SDK tool_call object."""
    tool_call = Mock()
    tool_call.id = call_id
    tool_call.function = Mock()
    tool_call.function.name = name
    tool_call.function.arguments = arguments
    return tool_call


def make_message(content: str | None = None, tool_calls=None) -> Mock:
    """Build a fake ChatCompletionMessage returned by OpenAI."""
    msg = Mock()
    msg.content = content
    msg.tool_calls = tool_calls
    msg.model_dump.return_value = {
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in (tool_calls or [])
        ],
    }
    return msg


def make_response(message: Mock) -> Mock:
    """Wrap a fake message inside response.choices[0].message."""
    response = Mock()
    response.choices = [Mock(message=message)]
    return response


def test_search_files_finds_match_and_rejects_empty(tmp_path):
    sample = tmp_path / "demo.py"
    sample.write_text("MAX_OUTPUT_TOKEN = 4000\n", encoding="utf-8")

    found = search_files("MAX_OUTPUT_TOKEN", str(tmp_path))

    assert "demo.py" in found
    assert search_files("   ", str(tmp_path)) == "Error: empty search query"


def test_read_files_valid_and_missing(tmp_path):
    sample = tmp_path / "notes.txt"
    sample.write_text("line one\nline two\nline three\n", encoding="utf-8")

    content = read_files(str(sample), 1, 2)
    missing = read_files(str(tmp_path / "missing.txt"), 1, 2)

    assert content.startswith("Showing lines 1-2 of total 3")
    assert "1: line one" in content
    assert missing.startswith("Error reading file")


def test_execute_tool_valid_unknown_and_bad_json(tmp_path):
    sample = tmp_path / "hello.txt"
    sample.write_text("hi\n", encoding="utf-8")

    ok_call = make_tool_call(
        "call_1",
        "read_files",
        f'{{"path": "{sample}", "start_line": 1, "end_line": 1}}',
    )
    unknown_call = make_tool_call("call_2", "delete_all", "{}")
    bad_json_call = make_tool_call("call_3", "search_files", "{bad-json")

    assert "1: hi" in execute_tool(ok_call)
    assert "unknown tool" in execute_tool(unknown_call)
    assert "[ERROR]" in execute_tool(bad_json_call)


@patch("src.agents.agents.OpenAI")
@patch("src.agents.agents.check_and_ask_for_api_key")
@patch("src.agents.agents.os.getenv", return_value="fake-key")
def test_run_agent_tool_call_and_provider_fallback(
    mock_getenv, mock_check_key, mock_openai_cls, tmp_path
):
    sample = tmp_path / "app.py"
    sample.write_text("PORT = 8080\n", encoding="utf-8")

    tool_req = make_tool_call(
        "call_search",
        "search_files",
        f'{{"query": "PORT", "path": "{tmp_path}"}}',
    )
    mock_client = Mock()
    mock_client.chat.completions.create.side_effect = [
        OpenAIError("simulated Groq failure"),
        make_response(make_message(content=None, tool_calls=[tool_req])),
        make_response(make_message(content="PORT is 8080 in app.py.")),
    ]
    mock_openai_cls.return_value = mock_client

    answer = run_agent("Where is PORT defined?")

    assert answer == "PORT is 8080 in app.py."
    assert mock_client.chat.completions.create.call_count == 3
    assert "api.groq.com" in mock_openai_cls.call_args_list[0].kwargs["base_url"]
    assert "api.cerebras.ai" in mock_openai_cls.call_args_list[1].kwargs["base_url"]
