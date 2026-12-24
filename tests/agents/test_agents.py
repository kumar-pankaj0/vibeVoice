import asyncio
from unittest.mock import AsyncMock, Mock, patch

from openai import OpenAIError

from src.agents import cli, context
from src.agents.agents import (
    CONFIG as AGENT_CONFIG,
    collect_finished_subagents,
    execute_tool,
    run_agent,
    run_tool_calls,
    spawn_subagent,
)
from src.agents.prompts.agent import AGENT_SYSTEM_PROMPT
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

    too_many = read_files(str(sample), 1, 201)
    assert too_many == "Error: too many lines requested. Read at most 200 lines at a time."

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

    
    user_prompt="Where is PORT defined?",
    step_group = [
        [
            {"role": "user", "content": user_prompt}
        ]
    ]
    step_group, answer = asyncio.run(
        run_agent(
            client = client,
            model = "test-model",
            step_group=step_group,
            agent_tools=[],
            system_prompt=AGENT_SYSTEM_PROMPT,
        )
    )

    assert answer.startswith("[ERROR] simulated Groq failure")
    assert client.chat.completions.create.call_count == 1


def test_run_agent_sends_all_tools():
    client = Mock()
    client.chat.completions.create = AsyncMock(
        return_value=make_response(make_message(content="done"))
    )
    user_prompt="Find PORT"
    step_group = [
        [
            {"role": "user", "content": user_prompt}
        ]
    ]    
    step_group, answer = asyncio.run(
        run_agent(
            client = client, 
            model = "test-model", 
            step_group = [], 
            agent_tools = agent_tools, 
            system_prompt = AGENT_SYSTEM_PROMPT,
        ) 
    )

    sent_tools = client.chat.completions.create.call_args.kwargs["tools"]
    assert answer == "done"
    assert {t["function"]["name"] for t in sent_tools} == {
        "grep_files",
        "read_files",
        "bash",
        "spawn_subagent",
    }


def test_cli_prints_step_log_and_answer(capsys):
    async def fake_run_agent(client, model, step_group,**kwargs):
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


def test_token_count_estimates_from_characters():
    assert context.estimate_token_count(None) == 0
    assert context.estimate_token_count("") == 0
    assert context.estimate_token_count("abcd") == 1
    assert context.estimate_token_count("a" * 4000) == 1000


def test_get_messages_list_flattens_step_groups():
    groups = [
        [
            {"role": "user", "content":"do the task"},
            {"role": "assistant", "content": None, "tool_calls": []},
            {"role": "tool", "tool_call_id": "call_1", "content": "ok"},
        ]
    ]

    step_groups, messages = context.build_messages(
        step_groups = groups, 
        system_prompt = AGENT_SYSTEM_PROMPT
    ) 

    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "do the task"}
    assert messages[1:] == groups[0]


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
     

def test_cli_returns_failure_when_agent_reports_error(capsys):
    error = "All providers failed: missing key"

    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="fake-key"),
        patch("src.agents.cli.AsyncOpenAI"),
        patch("src.agents.cli.run_agent", side_effect=OpenAIError(error)),
    ):
        code = cli.main(["hello"])

    assert code == 1
    assert f"[ERROR] {error}" in capsys.readouterr().err


def test_cli_multi_turn_keeps_history_and_exits_on_eof():
    seen_histories = []

    async def fake_run_agent(client, model, step_group, **kwargs):
        seen_histories.append([list(group) for group in step_group])
        reply = f"reply {len(seen_histories)}"
        new_step_group = list(step_group) + [[{"role": "assistant", "content": reply}]]
        return new_step_group, reply

    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="mock-api_key"),
        patch("src.agents.cli.AsyncOpenAI", return_value=AsyncMock()),
        patch(
            "builtins.input",
            side_effect=["first_question", "second question", EOFError],
        ),
        patch("src.agents.cli.run_agent", side_effect=fake_run_agent),
    ):
        code: int = cli.main([])

    assert code == 130
    assert seen_histories == [
        [[{"role": "user", "content": "first_question"}]],
        [
            [{"role": "user", "content": "first_question"}],
            [{"role": "assistant", "content": "reply 1"}],
            [{"role": "user", "content": "second question"}],
        ],
    ]


def test_cli_ctrl_c_in_multi_turn_continues_chat(capsys):
    """Task: Check that pressing Ctrl+C during one chat turn does not exit the CLI loop.

    What this test checks:
    When KeyboardInterrupt happens during turn 1, agent_loop_handler prints
    "Turn stopped." to stderr, stays inside the while True loop, and runs turn 2.
    """
    with (
        patch("src.agents.cli.check_api"),
        patch("src.agents.cli.os.getenv", return_value="fake-key"),
        patch("src.agents.cli.AsyncOpenAI"),
        patch(
            "builtins.input",
            side_effect=["first question", "second question", EOFError],
        ),
        patch(
            "src.agents.cli.run_agent",
            side_effect=[KeyboardInterrupt, ([], "ok")],
        ) as mock_run_agent,
    ):
        code = cli.main([])

    assert code == 130
    assert "Turn stopped." in capsys.readouterr().err
    assert mock_run_agent.call_count == 2


def test_spawn_subagent_and_collect_finished_result(tmp_path, monkeypatch):
    """Task: Check that a finished background subagent sends its result to step_group as a user message.

    What this test checks:
    spawn_subagent starts a background task in running_subagents, waits for it to
    finish, and collect_finished_subagents adds its result into step_group with
    role "user" and removes the finished task from running_subagents.
    """
    monkeypatch.setitem(AGENT_CONFIG, "subagent_log_dir", str(tmp_path))

    async def _run():
        with patch(
            "src.agents.agents.run_agent",
            new=AsyncMock(return_value=([], "subagent answer")),
        ):
            running, _ = await spawn_subagent(
                client=AsyncMock(),
                model="test-model",
                args={"user_prompt": "do work", "subagent_name": "worker"},
                step_group=[[{"role": "user", "content": "do work"}]],
                running_subagents=[],
                agent_tools=agent_tools,
            )
            await running[0]
            return collect_finished_subagents([], running, print_fn=lambda *a, **k: None), running

    step_group, running = asyncio.run(_run())

    assert running == []
    assert step_group[-1][0]["role"] == "user"
    assert "subagent answer" in step_group[-1][0]["content"]


def test_subagent_cannot_spawn_another_subagent():
    """Task: Check that a subagent is blocked from calling spawn_subagent.

    What this test checks:
    When running_subagents is None (which only happens inside a subagent),
    run_tool_calls rejects spawn_subagent and returns an error tool message.
    """
    tool_calls = [
        {
            "id": "call_123", 
            "function": {
                "name": "spawn_subagent", 
                "arguments": '{"user_prompt": "fake user_prompt", "subagent_name": "fake subagents-name"}',
            }
        }
    ]
    with patch("src.agents.agents.run_agent") as mock_run_agent:
        groups, subagents = asyncio.run(
            run_tool_calls(
                client = AsyncMock(), 
                model = "temp_model", 
                tool_calls = tool_calls,
                agent_tools = agent_tools,
                groups = [], 
                running_subagents = None, 
                print_fn = print,
            ) 
        ) 

    assert subagents is None 
    assert groups == [
        {
            "role": "tool", 
            "tool_call_id": "call_123", 
            "content": "[ERROR] subagents cannot spawn other subagents"
        }
    ]
    mock_run_agent.assert_not_called() 

def test_read_files_stops_at_max_read_chars(tmp_path, monkeypatch):
    """Task: Check that read_files stops at MAX_READ_CHARS and shows the next start_line.

    What this test checks:
    When a file fits within MAX_READ_LINE lines but has more characters than
    MAX_READ_CHARS, read_files stops cleanly on a whole line and tells the caller
    which start_line to use next.
    """
    monkeypatch.setattr("src.agents.tools.MAX_READ_CHARS", 40)
    
    file_content = "text one , text two , text three, text fourth, text five, text six \n" * 20 
    file_to_read = tmp_path / 'tmp.py'
    file_to_read.write_text(file_content)
    content = read_files(str(file_to_read),1,10)
    assert "(stopped at size limit; call read_files with start_line=2 to read more)" in content 
    assert "2: text one" not in content

def test_append_step_group_skips_compaction_for_read_files(tmp_path, monkeypatch):
    """Task: Check that append_step_group skips saving long read_files outputs to disk.

    What this test checks:
    Long read_files tool results stay whole inside step_groups, while long bash
    tool results are still saved to TOOL_OUTPUT_DIR and shortened.
    """
    monkeypatch.setattr("src.agents.context.MAX_TOKEN_COUNT", 10)
    monkeypatch.setattr("src.agents.context.TOOL_OUTPUT_DIR", tmp_path)
    monkeypatch.setattr("src.agents.context.START_CONTENT_LEN", 3)
    monkeypatch.setattr("src.agents.context.END_CONTENT_LEN", 3)
    
    step_groups = []
    long_output = "1. line one" * 20
    messages = [
        {
            "role": "assistant", 
            "content": "", 
            "tool_calls": [ 
                {
                    "id": "call_123",
                    "function": {"name": "read_files"},
                }
            ],
         }, 
        {"role": "tool", "tool_call_id": "call_123", "content": long_output},
    ] 
    step_group = context.append_step_group(step_groups, messages)
    tool_file_path = tmp_path / "call_123" / "content.md" 

    assert not tool_file_path.exists()
    assert {"role": "tool", "tool_call_id": "call_123", "content": long_output} in step_group[0]







