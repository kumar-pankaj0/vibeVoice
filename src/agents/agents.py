import json
import os
from openai import OpenAI
from src.agents.tools import tools as agent_tools
from src.agents.tools import bash, read_files
from src.text_refiner.llm_router import PROVIDERS
from src.utils.env_manager import check_and_ask_for_api_key

MAX_STEPS = 10

SYSTEM_PROMPT = (
    "You are a local codebase research agent. "
    "Use bash with rg or find to locate files, then use read_files to inspect code. "
    f"The current workspace directory is {os.getcwd()}. "
    "Answer only from files you actually read."
)

tools_mapping = {"bash": bash, "read_files": read_files}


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


def run_agent(
    user_prompt: str,
    max_steps: int = MAX_STEPS,
):
    provider = PROVIDERS[0]
    check_and_ask_for_api_key(provider["name"], provider["env_var"])
    base_url = provider["url"].removesuffix("/chat/completions")
    api_key = os.getenv(provider["env_var"], None)
    if not api_key:
        return f"Error: missing {provider['env_var']}"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    openai_client = OpenAI(api_key=api_key, base_url=base_url, timeout=30)
    for _ in range(max_steps):
        response = openai_client.chat.completions.create(
            model=provider["model"],
            tools=agent_tools,
            temperature=0.0,
            messages=messages,
        )
        assistant_message = response.choices[0].message

        if not assistant_message.tool_calls:
            return (assistant_message.content or "").strip()

        messages.append(assistant_message.model_dump(exclude_none=True))

        for tool_call in assistant_message.tool_calls:
            result = execute_tool(tool_call)
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )

    return "Reached maximum tool steps without a final answer."


if __name__ == "__main__":
    user_prompt = input("what you like to explore: -> ")
    print(run_agent(user_prompt))
