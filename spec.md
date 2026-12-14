# VibeVoice Agent Spec

## Goal
Turn VibeVoice into a local voice-to-action engineering agent. Target a desktop keyboard. Do not design for phone on-screen keyboards.

## Current State (Phase 1 done)
- Agent loop: `src/agents/agents.py`
  - `run_agent(user_prompt, max_steps, messages)` calls an OpenAI-compatible chat API with tool calls.
  - Providers are tried in order: Groq, then Cerebras.
  - Step limit: `MAX_STEPS = 10`.
- Tools: `src/agents/tools.py`
  - `search_files(query, path)`
  - `read_files(path, start_line, end_line)`
  - `bash(command, cwd)`
- Tests: `tests/test_agents.py` (passing).
- Agent CLI: `src/agents/cli.py`, entry point `vibevoice-agent`.
  - Runs one prompt without the voice path and prints every step.
  - Safe defaults: only `search_files` and `read_files`.
  - `--allow-bash` adds bash and asks before each command.
  - `--max-steps` sets the limit; Ctrl+C stops early.
- Text refiner now uses the OpenAI SDK: `src/text_refiner/providers/openai_client.py` (`run_refinement`). Router: `src/text_refiner/llm_router.py`. The router catches `OpenAIError` and falls back to the next provider.

## Mode Design (decided)
- The mode is chosen by the recording key. A separate key starts agent input. The normal key starts dictation.
- No spoken prefix such as "hey agent". No text classification. Text routing is replaced by key routing.
- Path 1, Dictation: Voice -> Speech-to-Text -> Text Cleaner -> paste into the active app.
- Path 2, Agent: Voice -> Speech-to-Text -> skip Text Cleaner -> raw text to the agent -> answer shown in the HUD.
- Agent text must never pass through the Text Cleaner, or the cleaner rewrites the command.
- Keep dictation as the default. Agent mode is opt-in because it is slower.

## HUD (decided)
The HUD becomes a large page box that shows the whole agent run.
- Must not steal focus, or the pasted text lands in the wrong app.
- Bounded log: cap lines, allow scroll, show a close or stop control.
- Show one state per step: running, done, error.
- Trim long command output and mask API keys, because logs can leak secrets.

## Agent CLI (done)
`src/agents/cli.py` is a separate entry. It works without the voice path.
- Run: `python -m src.agents.cli "prompt"` or the installed `vibevoice-agent "prompt"`.
- The step log shows each tool call, its arguments, and its result, then the final answer.
- `--max-steps` keeps the step limit. Ctrl+C stops the run early.
- Safe defaults: only `search_files` and `read_files`. `--allow-bash` adds bash and asks before each command.
- Provider errors and a used-up step limit exit with code 1.

## Files to Change for Agent Mode
- `src/audio/ear_runtime/runtime.py` — a second key starts agent input.
- `src/backend/brain.py` — branch before the cleaner; send agent text; route the answer to the HUD.
- `src/ui/hud.py` — large log page.
- `src/ui/hud_client.py` — send log lines and step states.
- `src/agents/agents.py` — expose the step log; keep `run_agent`.
- `src/utils/settings.py` — mode and key settings.
- Tests: `tests/test_input_hotkeys.py`, `tests/test_brain.py`, `tests/test_hud_floating_pill.py`, `tests/test_agents.py`.

## Future Phases
- Phase 3: Stateful graph plus human approval for write and shell tools.
- Phase 4: Local hybrid RAG (SQLite FTS5) plus a raw STT vs refiner benchmark.
- FastMCP server only if external clients must call the tools.
