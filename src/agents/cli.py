"""Command line entry for the VibeVoice agent."""

import argparse
import asyncio
import os
import openai
import sys
from collections.abc import Sequence

from openai import AsyncOpenAI

from src.agents.agents import run_agent
from src.agents.prompts.agent import AGENT_SYSTEM_PROMPT
from src.agents.tools import tools as agent_tools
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
        "--provider",
        choices=[provider["name"] for provider in PROVIDERS],
        default=PROVIDERS[0]["name"],
        help=f"Provider to use (default {PROVIDERS[0]['name']}).",
    )

    return parser

 
async def spin_agent(
    step_group, user_prompt, provider, client, stream: bool = False
) -> tuple[list[list[dict]], str | None, int]:
    """Append the user prompt to step_group, run the agent once, and return updated state and exit code."""
    user_prompt = user_prompt.strip()
    if not user_prompt:
        print("No prompt given.", file=sys.stderr)
        return step_group, None, 1 

    try:
        step_group.append([{"role": "user", "content": user_prompt}])
        step_group, answer = await run_agent(
            client=client,
            model=provider["model"],
            step_group=step_group,
            agent_tools=agent_tools,
            running_subagents=[],
            system_prompt=AGENT_SYSTEM_PROMPT,
            # logs_hud implementation is pending for ui componet
            log_hud=None,
            print_fn=log,
            stream=stream,
        )
        return step_group, answer, 0
    except openai.OpenAIError as err:
        print(f"[ERROR] {err}", file=sys.stderr)
        return step_group, None, 1
     

async def agent_loop_handler(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, build the provider client, and run single-shot or multi-turn chat."""
    parser = build_parser()
    args = parser.parse_args(argv)

    step_group: list[list[dict]] = []
    provider = next(p for p in PROVIDERS if p["name"] == args.provider)
    check_api(provider["name"], provider["env_var"])
    api_key = os.getenv(provider["env_var"], None)
    if not api_key:
        print(f"[ERROR] missing {provider['env_var']}", file=sys.stderr)
        return 1

    base_url = provider["url"].removesuffix("/chat/completions")
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    if args.prompt is not None:
        try:
            _, _, code = await spin_agent(
                client=client,
                step_group=step_group,
                provider=provider,
                user_prompt=args.prompt,
                stream=args.stream,
            )
            return code
        except KeyboardInterrupt:
            print("\nStopped.", file=sys.stderr)
            return 130

    while True:
        try:
            user_prompt = input("Ask > ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 130
        try:
            step_group, answer, code = await spin_agent(
                client=client,
                step_group=step_group,
                provider=provider,
                user_prompt=user_prompt,
                stream=args.stream,
            )
        except KeyboardInterrupt:
            print("\nTurn stopped.", file=sys.stderr)
            continue


def log(*args, **kwargs) -> None:
    kwargs.setdefault("flush", True)
    print(*args, **kwargs)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the async CLI entry point and return the exit code."""
    return asyncio.run(agent_loop_handler(argv))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
