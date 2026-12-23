import asyncio
from unittest.mock import AsyncMock, Mock, patch

from openai import OpenAIError

from src.agents import cli, context
from src.agents.agents import execute_tool, run_agent
from src.agents.prompts.compaction import COMPACT_SYSTEM_PROMPT
from src.agents.tools import grep_files, read_files
from src.agents.tools import tools as agent_tools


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


def test_run_agent_reports_error_when_provider_fails():
    client = Mock()
    client.chat.completions.create = AsyncMock(
        side_effect=OpenAIError("simulated Groq failure")
    )

    step_group, answer = asyncio.run(
        run_agent(client, "test-model", [], agent_tools = [], user_prompt = "Where is PORT defined?")
    )

    assert answer.startswith("[ERROR] simulated Groq failure")
    assert client.chat.completions.create.call_count == 1


def test_run_agent_sends_all_tools():
    client = Mock()
    client.chat.completions.create = AsyncMock(
        return_value=make_response(make_message(content="done"))
    )

    step_group, answer = asyncio.run(run_agent(client, "test-model", [], agent_tools, "Find PORT"))

    sent_tools = client.chat.completions.create.call_args.kwargs["tools"]
    assert answer == "done"
    assert {t["function"]["name"] for t in sent_tools} == {
        "grep_files",
        "read_files",
        "bash",
        "spawn_subagent",
        "wait",
    }


def test_cli_prints_step_log_and_answer(capsys):
    async def fake_run_agent(client, model, step_group, user_prompt, **kwargs):
        kwargs["print_fn"]('Step 1 tool: grep_files {"query": "PORT"}')
        kwargs["print_fn"]("Step 1 result: app.py:1: PORT = 8080")
        kwargs["print_fn"]("PORT is 8080.")
        return step_group, "PORT is 8080."

    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="fake-key"),
        patch("src.agents.cli.AsyncOpenAI"),
        patch("src.agents.cli.run_agent", side_effect=fake_run_agent),
    ):
        code = cli.main(["Where is PORT defined?"])

    out = capsys.readouterr().out
    assert code == 0
    assert 'Step 1 tool: grep_files {"query": "PORT"}' in out
    assert "Step 1 result: app.py:1: PORT = 8080" in out
    assert "PORT is 8080." in out


def test_cli_ctrl_c_stops_early(capsys):
    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="fake-key"),
        patch("src.agents.cli.AsyncOpenAI"),
        patch("src.agents.cli.run_agent", side_effect=KeyboardInterrupt),
    ):
        code = cli.main(["long task"])

    captured = capsys.readouterr()
    assert code == 130
    assert "Stopped." in captured.err


def test_cli_returns_failure_when_agent_reports_error(capsys):
    error = "[ERROR] All providers failed: missing key"

    async def fake_run_agent(client, model, step_group, user_prompt, **kwargs):
        kwargs["print_fn"](error)
        return step_group, error

    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="fake-key"),
        patch("src.agents.cli.AsyncOpenAI"),
        patch("src.agents.cli.run_agent", side_effect=fake_run_agent),
    ):
        code = cli.main(["hello"])

    assert code == 1
    assert error in capsys.readouterr().out


def test_token_count_estimates_from_characters():
    assert context.estimate_token_count(None) == 0
    assert context.estimate_token_count("") == 0
    assert context.estimate_token_count("abcd") == 1
    assert context.estimate_token_count("a" * 4000) == 1000


def test_get_messages_list_flattens_step_groups():
    groups = [
        [
            {"role": "assistant", "content": None, "tool_calls": []},
            {"role": "tool", "tool_call_id": "call_1", "content": "ok"},
        ]
    ]

    step_groups, messages = context.build_messages(groups, "do the task")

    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "do the task"}
    assert messages[2:] == groups[0]


def test_append_store_group_stores_long_tool_result(tmp_path, monkeypatch):
    monkeypatch.setattr(context, "TOOL_OUTPUT_DIR", tmp_path)
    long_content = "a" * (context.MAX_TOKEN_COUNT * 4 + 100)
    messages = [
        {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1"}]},
        {"role": "tool", "tool_call_id": "call_1", "content": long_content},
        {"role": "tool", "tool_call_id": "call_2", "content": "small result"},
    ]
    groups = []

    returned = context.append_step_group(groups, messages)

    assert returned is groups
    assert len(groups) == 1
    group = groups[0]
    assert group[0] is messages[0]
    assert group[2] is messages[2]
    stored_msg = group[1]
    assert stored_msg["role"] == "tool"
    assert stored_msg["tool_call_id"] == "call_1"
    saved_path = tmp_path / "call_1" / "content.md"
    assert saved_path.read_text(encoding="utf-8") == long_content
    assert str(saved_path) in stored_msg["content"]
    assert "was compacted" in stored_msg["content"]
    assert long_content[: context.START_CONTENT_LEN] in stored_msg["content"]
    assert long_content[-context.END_CONTENT_LEN :] in stored_msg["content"]


def test_compaction_does_nothing_when_groups_are_small():
    client = Mock()
    groups = [[{"role": "assistant", "content": "hello"}]]

    assert asyncio.run(context.compact_step_groups(client, "test-model", groups)) is groups
    client.chat.completions.create.assert_not_called()


def test_compaction_summarizes_old_groups_and_keeps_recent():
    client = Mock()
    response = Mock()
    response.choices = [Mock(message=Mock(content="summary text"))]
    client.chat.completions.create = AsyncMock(return_value=response)
    groups = [
        [
            {
                "role": "assistant",
                "content": f"step {index}",
                "tool_calls": [
                    {"function": {"name": "bash", "arguments": '{"command": "ls"}'}}
                ],
            }
        ]
        for index in range(context.KEEP_RECENT_STEP_GROUPS + 4)
    ]

    compacted = asyncio.run(context.compact_step_groups(client, "test-model", groups))

    assert len(compacted) == 1 + context.KEEP_RECENT_STEP_GROUPS
    assert "summary text" in compacted[0][0]["content"]
    assert compacted[1:] == groups[-context.KEEP_RECENT_STEP_GROUPS :]
    prompt_messages = client.chat.completions.create.call_args.kwargs["messages"]
    assert prompt_messages[0] == {
        "role": "system",
        "content": COMPACT_SYSTEM_PROMPT,
    }
    assert "step 0" in prompt_messages[1]["content"]
    assert 'bash({"command": "ls"})' in prompt_messages[1]["content"]
    assert "step 5" not in prompt_messages[1]["content"]
    assert "step 6" not in prompt_messages[1]["content"]
     
