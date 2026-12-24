# Agent Feature Catalog

Short list of what is already built in src/agents/. Keep entries brief and update this file whenever a feature is added or removed.

## Files
- agents.py: Agent loop, model calls, tool execution, background subagents, and stall watchdog.
- tools.py: Built-in tools and OpenAI function schemas.
- context.py: Token estimate, message builder, long tool output spilling, and history compaction.
- cli.py: Single-prompt and multi-turn terminal entry point.
- utils.py: Config loader and validator, UTF-8 file writer, and short tool log formatter.
- config.json: Runtime limits and directory paths.
- prompts/agent.py: Main agent system prompt and subagent system prompt.
- prompts/compaction.py: Compaction summary system prompt and history formatter.
- tests/agents/test_agents.py: Unit tests for tools, agent loop, subagents, context, compaction, and CLI.

## Built Tools
- bash: Runs a shell command in a chosen folder with timeout and truncated output.
- grep_files: Searches text or patterns across files and rejects empty queries.
- read_files: Reads numbered lines from one file, capped by line count and character count, with a continuation start_line hint.
- spawn_subagent: Starts a background helper agent task and returns immediately with its log path and running count.

Note: No wait/sleep tool. The agent loop waits automatically with asyncio.wait when no tool calls remain.

## Agent Loop (agents.py)
- Linear while True loop: collect finished subagents, build messages, compact if over token limit, call model, handle final reply or wait, run tool calls, append step group.
- Supports both streaming and non-streaming responses via call_llm (parse_stream_response, parse_non_stream_response, merge_tool_call_deltas, print_usage).
- Explicit stream_options only when streaming is True (compatible with OpenRouter).
- Explicit parameter passing for system_prompt, agent_tools, running_subagents, and groups.
- Clean short tool logs through utils.format_tool_log (full bash command, no raw tool output spam).
- OpenAIError handling in run_agent and compact_if_needed logs [ERROR] and returns error text; cli.py catches OpenAIError and exits with code 1.
- No max_steps limit.

## Subagents (agents.py)
- Background execution via asyncio.create_task inside spawn_subagent.
- Per-subagent append-mode log file at subagent_log_dir/<subagent_name>/execution_logs.log.
- Separate SUBAGENT_SYSTEM_PROMPT passed into child run_agent and preserved across compaction.
- Blocks nested spawning: child gets running_subagents=None and spawn_subagent is removed from child tool list.
- Automatic completion wakeup: collect_finished_subagents reads task results safely, appends them to step_group with role user, logs completion, and removes finished tasks.
- Stall watchdog: wait_for_subagent_or_stall wakes the main agent if a subagent log file has not changed for subagent_timeout seconds.

## Context and Compaction (context.py)
- Rough token counter (characters // 4) in estimate_token_count.
- Append-only step_groups timeline: keeps tool, user, and assistant messages in order.
- build_messages places system_prompt first, then flattens step_groups.
- Long tool output spilling in append_step_group: writes full output to tool_output_dir/<tool_call_id>/content.md, keeps start and end with a middle compacted marker, and logs the saved path.
- Skips spilling for read_files outputs to avoid compaction loops.
- History compaction in compact_if_needed and compact_step_groups: summarizes older step groups when estimated tokens exceed compaction_threshold, keeps recent groups, stores summary with role user, and logs before/after group and token counts.

## CLI (cli.py)
- argparse flags: optional positional prompt, --stream, and --provider (reads PROVIDERS from src/text_refiner/llm_router.py, currently openRouter with openrouter/free).
- API key check through check_api and os.getenv; creates AsyncOpenAI client with SDK default timeout.
- Single-prompt mode: runs one turn and returns exit code (0 success, 1 error, 130 Ctrl+C).
- Multi-turn mode (when prompt is omitted): while True chat loop reusing updated step_group returned by spin_agent; Ctrl+C stops only the current turn; Ctrl+D or Ctrl+C at Ask > exits with 130.
- Explicit main(sys.argv[1:]) entry point while keeping argv parameter for tests.

## Config Keys (config.json, validated by utils.load_config)
- max_token_count: 4000
- start_content_len: 500
- end_content_len: 500
- tool_output_dir: /tmp/tool_call
- subagent_log_dir: /tmp/subagents
- keep_recent_step_groups: 2
- compaction_threshold: 20000
- max_output_token: 4000
- max_read_line: 200
- max_read_chars: 12000
- tool_timeout: 400
- subagent_timeout: 60

## Test Coverage (tests/agents/test_agents.py — 19 tests)
- Tools: grep_files, read_files (valid, missing, limits, max_read_chars), execute_tool.
- Agent loop: provider error handling, tool list sent, blocking nested spawn_subagent.
- Subagents: spawning and collecting finished result as role user.
- Context and compaction: token estimation, message flattening, long tool spilling, skipping read_files spilling, skipping small compaction, summarizing old groups.
- CLI: step logs and answer, single-shot Ctrl+C, OpenAIError failure exit, multi-turn history keeping updated step_group, Ctrl+C continuing multi-turn chat.
