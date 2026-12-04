# VibeVoice Agent Spec

## Goal
Upgrade `start.sh` into a Local Voice-to-Action Engineering Agent, starting simple on phone/Termux.

## Phase 1: Simple File-Search & Read Agent
- **Tools**:
  1. `search_files(query)` — runs bash search (`rg` / `find`) to locate file paths.
  2. `read_file(path, start_line, end_line)` — reads the target file content.
- **Flow**: User prompt -> Agent chooses search or read -> Returns answer.

## Future Phases
- **Phase 2**: Intent router (`Dictation Mode` vs `Agent Mode` via `start.sh`) + FastMCP server.
- **Phase 3**: Stateful LangGraph + Human-in-the-Loop approval for write/shell tools.
- **Phase 4**: Local hybrid RAG (SQLite FTS5) + Raw STT vs Fine-Tuned Refiner benchmark.
