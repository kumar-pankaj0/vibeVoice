import json
import os
from typing import Callable

from openai import OpenAI, OpenAIError
from src.agents.tools import tools as agent_tools
from src.agents.tools import bash, read_files, search_files
from src.text_refiner.llm_router import PROVIDERS
from src.utils.env_manager import check_api

MAX_STEPS = 10

SYSTEM_PROMPT = (
    "You are a local codebase research agent. "
    "Use search_files (or bash) to locate files, then use read_files to inspect code. "
    f"The current workspace directory is {os.getcwd()}. "
    "Answer only from files you actually read."
)

tools_mapping = {
    "search_files": search_files,
    "bash": bash,
    "read_files": read_files,
}


def execute_tool(tool_call) -> str:
    function_name = tool_call.function.name

    func = tools_mapping.get(function_name, None)
    if func is None:
        return f"[ERROR] unknown tool : {function_name}"

    try:
        args = json.loads(tool_call.function.arguments or "{}")
        return str(func(**args))
    except (json.JSONDecodeError, TypeError, OSError, ValueError) as e:
        return f"[ERROR] : {e}"


def call_with_fallback(messages: list[dict], start_index: int = 0):
    """Call OpenAI-compatible providers in order until one succeeds."""
    last_error = None
    total = len(PROVIDERS)

    for offset in range(total):
        provider = PROVIDERS[(start_index + offset) % total]
        check_api(provider["name"], provider["env_var"])
        api_key = os.getenv(provider["env_var"], None)
        if not api_key:
            last_error = f"missing {provider['env_var']}"
            continue

        base_url = provider["url"].removesuffix("/chat/completions")
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=30)
        try:
            response = client.chat.completions.create(
                model=provider["model"],
                tools=agent_tools,
                temperature=0.0,
                messages=messages,
            )
            return response.choices[0].message, (start_index + offset) % total
        except OpenAIError as err:
            last_error = f"{provider['name']} error: {err}"

    raise RuntimeError(f"All providers failed: {last_error}")


def run_agent(
    user_prompt: str,
    max_steps: int = MAX_STEPS,
    messages: list[dict] | None = None,
    log_hud: Callable[[str], None] = None,
):
    if messages is None:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append({"role": "user", "content": user_prompt})

    provider_index = 0
    for _ in range(max_steps):
        try:
            assistant_message, provider_index = call_with_fallback(
                messages, start_index=provider_index
            )
        except RuntimeError as err:
            if log_hud:
                log_hud(f"[ERROR] {err}")
            return f"[ERROR] {err}"

        if not assistant_message.tool_calls:
            text = (assistant_message.content or "").strip()
            messages.append({"role": "assistant", "content": text})
            return text

        messages.append(assistant_message.model_dump(exclude_none=True))

        for tool_call in assistant_message.tool_calls:
            if log_hud:
                log_hud(
                    f"Tool: {tool_call.function.name} {tool_call.function.arguments}"
                )
            result = execute_tool(tool_call)
            if log_hud:
                log_hud(f"Result : {result}")
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )
    if log_hud:
        log_hud("Reached maximum tool steps without a final answer")
    return "Reached maximum tool steps without a final answer."


if __name__ == "__main__":
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}]
    print("Phase 1 Agent ready. Type 'exit' or 'quit' to stop.")
    while True:
        try:
            user_prompt = input("\nAsk > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_prompt or user_prompt.lower() in {"exit", "quit"}:
            break
        print(run_agent(user_prompt, messages=conversation))
