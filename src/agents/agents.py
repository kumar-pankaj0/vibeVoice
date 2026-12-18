import json
import os
from collections.abc import Callable

from openai import OpenAI, OpenAIError

from src.agents.tools import bash, read_files, search_files
from src.agents.tools import tools as agent_tools
from src.text_refiner.llm_router import PROVIDERS
from src.utils.env_manager import check_api

MAX_STEPS = 10

SYSTEM_PROMPT = (
    "You are a local codebase research agent. "
    "Use search_files to locate files, then use read_files to inspect code. "
    f"The current workspace directory is {os.getcwd()}. "
    "Answer only from files you actually read."
)

tools_mapping = {
    "search_files": search_files,
    "bash": bash,
    "read_files": read_files,
}


def execute_tool(
    tool_call,
) -> str:
    function_name = tool_call.function.name

    func = tools_mapping.get(function_name, None)
    if func is None:
        return f"[ERROR] unknown tool : {function_name}"

    try:
        args = json.loads(tool_call.function.arguments or "{}")
        if not isinstance(args, dict):
            raise TypeError("tool arguments must be a JSON object")
        return str(func(**args))
    except (json.JSONDecodeError, TypeError, OSError, ValueError) as e:
        return f"[ERROR] : {e}"


def call_with_fallback(
    messages: list[dict],
    start_index: int = 0,
):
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
                temperature=0.0,
                messages=messages,
                tools=agent_tools,
            )
            return response.choices[0].message, (start_index + offset) % total
        except OpenAIError as err:
            last_error = f"{provider['name']} error: {err}"

    raise RuntimeError(f"All providers failed: {last_error}")


def run_agent(
    user_prompt: str,
    max_steps: int = MAX_STEPS,
    log_hud: Callable[[str], None] | None = None,
):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    provider_index = 0

    for step in range(1, max_steps + 1):
        try:
            assistant_message, provider_index = call_with_fallback(
                messages,
                start_index=provider_index,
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
                    f"Step {step} tool: {tool_call.function.name} "
                    f"{tool_call.function.arguments}"
                )
            result = execute_tool(tool_call)
            if log_hud:
                log_hud(f"Step {step} result: {result}")
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )

    if log_hud:
        log_hud("Reached maximum tool steps without a final answer")
    return "Reached maximum tool steps without a final answer."
