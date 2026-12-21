from unittest.mock import Mock, patch

from openai import OpenAIError

from src.agents import cli
from src.agents.agents import execute_tool, run_agent
from src.agents.tools import read_files, grep_files


def make_tool_call(call_id: str, name: str, arguments: str) -> Mock:
    """Build a fake OpenAI SDK tool_call object."""
    tool_call = {
            "id" : call_id, 
            "function" : {
                "name" : name, 
                "arguments": arguments
            }, 
        }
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


def test_grep_files_finds_match_and_rejects_empty(tmp_path):
    sample = tmp_path / "demo.py"
    sample.write_text("MAX_OUTPUT_TOKEN = 4000\n", encoding="utf-8")

    found = grep_files("MAX_OUTPUT_TOKEN", str(tmp_path))

    assert "demo.py" in found
    assert grep_files("   ", str(tmp_path)) == "Error: empty search query"


def test_read_files_valid_and_missing(tmp_path):
    sample = tmp_path / "notes.txt"
    sample.write_text("line one\nline two\nline three\n", encoding="utf-8")

    content = read_files(str(sample), 1, 2)
    missing = read_files(str(tmp_path / "missing.txt"), 1, 2)

    assert content.startswith("Showing lines 1-2 of total 3 lines")
    assert "1: line one" in content
    assert missing.startswith("Error reading file")

    defaulted = read_files(str(sample))
    assert defaulted.startswith("Showing lines 1-3 of total 3 lines")

    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    assert read_files(str(empty)) == "File is empty"

    past = read_files(str(sample), 4, 4)
    assert past == "Error: start_line 4 is greater than total lines in file (3 lines)"

    too_many = read_files(str(sample), 1, 501)
    assert too_many == "Error: too many lines requested. Read at most 500 lines at a time."

    clamped = read_files(str(sample), 0, 1)
    assert clamped.startswith("Showing lines 1-1 of total 3 lines")

    backwards = read_files(str(sample), 2, 1)
    assert backwards == "Error: end_line must be greater than or equal to start_line"


def test_execute_tool_valid_unknown_and_bad_json(tmp_path):
    sample = tmp_path / "hello.txt"
    sample.write_text("hi\n", encoding="utf-8")

    ok_call = make_tool_call(
        "call_1",
        "read_files",
        f'{{"path": "{sample}", "start_line": 1, "end_line": 1}}',
    )
    unknown_call = make_tool_call("call_2", "delete_all", "{}")
    bad_json_call = make_tool_call("call_3", "grep_files", "{bad-json")

    assert "1: hi" in execute_tool(ok_call)
    assert "unknown tool" in execute_tool(unknown_call)
    assert "[ERROR]" in execute_tool(bad_json_call)


@patch("src.agents.agents.OpenAI")
@patch("src.agents.agents.check_api")
@patch("src.agents.agents.os.getenv", return_value="fake-key")
def test_run_agent_reports_error_when_provider_fails(
    mock_getenv, mock_check_key, mock_openai_cls
):
    mock_client = Mock()
    mock_client.chat.completions.create.side_effect = OpenAIError(
        "simulated Groq failure"
    )
    mock_openai_cls.return_value = mock_client

    answer = run_agent("Where is PORT defined?")

    assert answer.startswith(
        "[ERROR] All providers failed: Groq error: simulated Groq failure"
    )
    assert mock_client.chat.completions.create.call_count == 1
    assert "api.groq.com" in mock_openai_cls.call_args_list[0].kwargs["base_url"]


@patch("src.agents.agents.OpenAI")
@patch("src.agents.agents.check_api")
@patch("src.agents.agents.os.getenv", return_value="fake-key")
def test_run_agent_sends_all_tools(mock_getenv, mock_check_key, mock_openai_cls):
    mock_client = Mock()
    mock_client.chat.completions.create.return_value = make_response(
        make_message(content="done")
    )
    mock_openai_cls.return_value = mock_client

    answer = run_agent("Find PORT")

    sent_tools = mock_client.chat.completions.create.call_args.kwargs["tools"]
    assert answer == "done"
    assert {t["function"]["name"] for t in sent_tools} == {
        "grep_files",
        "read_files",
        "bash",
    }


def test_cli_prints_step_log_and_answer(capsys):
    def fake_run_agent(prompt, **kwargs):
        kwargs["print_fn"]('Step 1 tool: grep_files {"query": "PORT"}')
        kwargs["print_fn"]("Step 1 result: app.py:1: PORT = 8080")
        kwargs["print_fn"]("PORT is 8080.")
        return "PORT is 8080."

    with patch("src.agents.cli.run_agent", side_effect=fake_run_agent):
        code = cli.main(["Where is PORT defined?"])

    out = capsys.readouterr().out
    assert code == 0
    assert 'Step 1 tool: grep_files {"query": "PORT"}' in out
    assert "Step 1 result: app.py:1: PORT = 8080" in out
    assert "PORT is 8080." in out


def test_cli_ctrl_c_stops_early(capsys):
    with patch("src.agents.cli.run_agent", side_effect=KeyboardInterrupt):
        code = cli.main(["long task"])

    captured = capsys.readouterr()
    assert code == 130
    assert "Stopped." in captured.err


def test_cli_returns_failure_when_agent_reports_error(capsys):
    error = "[ERROR] All providers failed: missing key"

    def fake_run_agent(prompt, **kwargs):
        kwargs["print_fn"](error)
        return error

    with patch("src.agents.cli.run_agent", side_effect=fake_run_agent):
        code = cli.main(["hello"])

    assert code == 1
    assert error in capsys.readouterr().out
