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


def select_tools(allowed_tools: set[str] | None = None) -> list[dict]:
    """Return the tool schemas the model is allowed to call."""
    if allowed_tools is None:
        return agent_tools
    return [
        schema for schema in agent_tools if schema["function"]["name"] in allowed_tools
    ]


def execute_tool(
    tool_call,
    allowed_tools: set[str] | None = None,
    approve_tool: Callable[[str, dict], bool] | None = None,
) -> str:
    function_name = tool_call.function.name

    func = tools_mapping.get(function_name, None)
    if func is None:
        return f"[ERROR] unknown tool : {function_name}"
    if allowed_tools is not None and function_name not in allowed_tools:
        return f"[DENIED] tool not allowed : {function_name}"

    try:
        args = json.loads(tool_call.function.arguments or "{}")
        if not isinstance(args, dict):
            raise TypeError("tool arguments must be a JSON object")
        if approve_tool is not None and not approve_tool(function_name, args):
            return f"[DENIED] user rejected {function_name}"
        return str(func(**args))
    except (json.JSONDecodeError, TypeError, OSError, ValueError) as e:
        return f"[ERROR] : {e}"


def call_with_fallback(
    messages: list[dict],
    start_index: int = 0,
    tool_schemas: list[dict] | None = None,
):
    """Call OpenAI-compatible providers in order until one succeeds."""
    last_error = None
    total = len(PROVIDERS)
    if tool_schemas is None:
        tool_schemas = agent_tools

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
            if tool_schemas:
                response = client.chat.completions.create(
                    model=provider["model"],
                    temperature=0.0,
                    messages=messages,
                    tools=tool_schemas,
                )
            else:
                response = client.chat.completions.create(
                    model=provider["model"],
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
    log_hud: Callable[[str], None] | None = None,
    allowed_tools: set[str] | None = None,
    approve_tool: Callable[[str, dict], bool] | None = None,
    should_stop: Callable[[], bool] | None = None,
):
    if messages is None:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append({"role": "user", "content": user_prompt})

    tool_schemas = select_tools(allowed_tools)
    provider_index = 0

    for step in range(1, max_steps + 1):
        if should_stop is not None and should_stop():
            if log_hud:
                log_hud("Stopped before the next step")
            return "Stopped by user."

        try:
            assistant_message, provider_index = call_with_fallback(
                messages,
                start_index=provider_index,
                tool_schemas=tool_schemas,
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
            result = execute_tool(
                tool_call,
                allowed_tools=allowed_tools,
                approve_tool=approve_tool,
            )
            if log_hud:
                log_hud(f"Step {step} result: {result}")
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )

    if log_hud:
        log_hud("Reached maximum tool steps without a final answer")
    return "Reached maximum tool steps without a final answer."
