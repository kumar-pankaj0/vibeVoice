from unittest.mock import Mock, patch

from openai import OpenAIError

from src.agents import cli
from src.agents.agents import execute_tool, run_agent
from src.agents.tools import read_files, search_files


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
@patch("src.agents.agents.check_api")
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


@patch("src.agents.agents.OpenAI")
@patch("src.agents.agents.check_api")
@patch("src.agents.agents.os.getenv", return_value="fake-key")
def test_run_agent_sends_only_allowed_tools(
    mock_getenv, mock_check_key, mock_openai_cls
):
    mock_client = Mock()
    mock_client.chat.completions.create.return_value = make_response(
        make_message(content="done")
    )
    mock_openai_cls.return_value = mock_client

    answer = run_agent("Find PORT", allowed_tools={"search_files", "read_files"})

    sent_tools = mock_client.chat.completions.create.call_args.kwargs["tools"]
    assert answer == "done"
    assert {t["function"]["name"] for t in sent_tools} == {
        "search_files",
        "read_files",
    }


@patch("src.agents.agents.OpenAI")
@patch("src.agents.agents.check_api")
def test_run_agent_can_stop_before_the_first_step(mock_check_key, mock_openai_cls):
    answer = run_agent("long job", should_stop=lambda: True)

    assert answer == "Stopped by user."
    mock_openai_cls.assert_not_called()


def test_execute_tool_denies_unlisted_and_rejected_calls():
    call = make_tool_call("call_1", "bash", '{"command": "ls", "cwd": "."}')

    assert "not allowed" in execute_tool(call, allowed_tools={"read_files"})

    seen = {}

    def reject(name, args):
        seen["name"] = name
        seen["args"] = args
        return False

    result = execute_tool(call, allowed_tools={"bash"}, approve_tool=reject)

    assert "rejected" in result
    assert seen == {"name": "bash", "args": {"command": "ls", "cwd": "."}}


def test_cli_prints_step_log_and_answer(capsys):
    def fake_run_agent(prompt, **kwargs):
        kwargs["log_hud"]('Step 1 tool: search_files {"query": "PORT"}')
        kwargs["log_hud"]("Step 1 result: app.py:1: PORT = 8080")
        return "PORT is 8080."

    with patch("src.agents.cli.run_agent", side_effect=fake_run_agent):
        code = cli.main(["Where is PORT defined?"])

    out = capsys.readouterr().out
    assert code == 0
    assert 'Step 1 tool: search_files {"query": "PORT"}' in out
    assert "Step 1 result: app.py:1: PORT = 8080" in out
    assert "PORT is 8080." in out


def test_cli_uses_safe_tools_and_opts_into_bash():
    calls = []

    def fake_run_agent(prompt, **kwargs):
        calls.append(kwargs)
        return "ok"

    with patch("src.agents.cli.run_agent", side_effect=fake_run_agent):
        assert cli.main(["hi"]) == 0
        assert cli.main(["--allow-bash", "hi"]) == 0

    assert calls[0]["allowed_tools"] == {"search_files", "read_files"}
    assert calls[0]["approve_tool"] is None
    assert calls[1]["allowed_tools"] == {"search_files", "read_files", "bash"}
    assert calls[1]["approve_tool"] is cli._approve_bash


def test_approve_bash_reads_confirmation(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    assert cli._approve_bash("bash", {"command": "ls", "cwd": "."}) is True
    assert cli._approve_bash("read_files", {}) is True


def test_cli_ctrl_c_stops_early(capsys):
    with patch("src.agents.cli.run_agent", side_effect=KeyboardInterrupt):
        code = cli.main(["long task"])

    captured = capsys.readouterr()
    assert code == 130
    assert "Stopped." in captured.err


def test_cli_returns_failure_when_agent_reports_error(capsys):
    error = "[ERROR] All providers failed: missing key"

    with patch("src.agents.cli.run_agent", return_value=error):
        code = cli.main(["hello"])

    assert code == 1
    assert error in capsys.readouterr().out
