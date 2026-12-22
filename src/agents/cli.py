"""Command line entry for the VibeVoice agent."""

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence

from openai import AsyncOpenAI

from src.agents.agents import MAX_STEPS, run_agent
from src.text_refiner.llm_router import PROVIDERS
from src.utils.env_manager import check_api


def build_parser() -> argparse.ArgumentParser:
    """Create and return the command line argument parser."""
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
    parser.add_argument(
        "--provider",
        choices=[provider["name"] for provider in PROVIDERS],
        default=PROVIDERS[0]["name"],
        help=f"Provider to use (default {PROVIDERS[0]['name']}).",
    )

    return parser


async def _main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, build the provider client, and run the agent."""
    parser = build_parser()
    args = parser.parse_args(argv)

    step_group: list[list[dict]] = []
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

    provider = next(p for p in PROVIDERS if p["name"] == args.provider)
    check_api(provider["name"], provider["env_var"])
    api_key = os.getenv(provider["env_var"], None)
    if not api_key:
        print(f"[ERROR] missing {provider['env_var']}", file=sys.stderr)
        return 1

    base_url = provider["url"].removesuffix("/chat/completions")
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=30)

    def log(*args, **kwargs) -> None:
        kwargs.setdefault("flush", True)
        print(*args, **kwargs)

    try:
        step_group, answer = await run_agent(
            client=client,
            model=provider["model"],
            step_group=step_group,
            user_prompt=prompt,
            max_steps=args.max_steps,
            # logs_hud implementation is pending for ui componet
            log_hud=None,
            print_fn=log,
            stream=args.stream,
        )
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130

    failed = bool(answer) and answer.startswith(("[ERROR]", "Reached maximum"))
    return 1 if failed else 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the async CLI entry point and return the exit code."""
    return asyncio.run(_main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
