"""Command line entry for the VibeVoice agent."""

import argparse
import sys
from collections.abc import Sequence

from src.agents.agents import MAX_STEPS, run_agent

SAFE_TOOLS = {"search_files", "read_files"}


def _approve_bash(name: str, args: dict) -> bool:
    if name != "bash":
        return True

    print("\nBash approval needed")
    print(f"  command: {args.get('command', '')}")
    print(f"  cwd    : {args.get('cwd', '.')}")
    try:
        answer = input("Run it? [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vibevoice-agent",
        description="Send one prompt to the VibeVoice tool agent.",
        epilog="Press Ctrl+C to stop the run early.",
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        help="Prompt to run. Omit it to type the prompt interactively.",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=MAX_STEPS,
        help=f"Maximum model steps before stopping (default {MAX_STEPS}).",
    )
    parser.add_argument(
        "--allow-bash",
        action="store_true",
        help="Enable bash and ask for approval before each command.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.max_steps < 1:
        parser.error("--max-steps must be at least 1")

    prompt = args.prompt
    if prompt is None:
        try:
            prompt = input("Ask > ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 130

    prompt = prompt.strip()
    if not prompt:
        print("No prompt given.", file=sys.stderr)
        return 2

    allowed_tools = set(SAFE_TOOLS)
    if args.allow_bash:
        allowed_tools.add("bash")

    def log(line: str) -> None:
        print(line, flush=True)

    try:
        answer = run_agent(
            prompt,
            max_steps=args.max_steps,
            log_hud=log,
            allowed_tools=allowed_tools,
            approve_tool=_approve_bash if args.allow_bash else None,
        )
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130

    print(f"\nAnswer:\n{answer}")
    failed = answer.startswith(("[ERROR]", "Reached maximum"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
