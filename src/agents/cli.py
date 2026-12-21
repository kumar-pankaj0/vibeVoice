"""Command line entry for the VibeVoice agent."""

import argparse
import sys
from collections.abc import Sequence

from src.agents.agents import MAX_STEPS, run_agent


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
        "--stream",
        action="store_true",
        help="Print model output pieces as they arrive.",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=MAX_STEPS,
        help=f"Maximum model steps before stopping (default {MAX_STEPS}).",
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

    def log(*args, **kwargs) -> None:
        kwargs.setdefault("flush", True)
        print(*args, **kwargs)

    try:
        answer = run_agent(
            prompt,
            max_steps=args.max_steps,
            # logs_hud implementation is pending for ui componet
            log_hud=None,
            print_fn = log, 
            stream = args.stream
        )
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130

    failed = bool(answer) and answer.startswith(("[ERROR]", "Reached maximum"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
