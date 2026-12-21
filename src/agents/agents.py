import json
import os
from collections.abc import Callable

from openai import OpenAI, OpenAIError

from src.agents.tools import bash, read_files, grep_files
from src.agents.tools import tools as agent_tools
from src.text_refiner.llm_router import PROVIDERS
from src.utils.env_manager import check_api

MAX_STEPS = 10

SYSTEM_PROMPT = (
    "You inspect a local directory and answer the user's question. "
    f"The current directory is {os.getcwd()}. "
    "Use bash to execute any shell command or program inside a working directory and read its standard output and error output. "
    "Through bash, you can inspect directory contents and file metadata, search or transform text, check system or version control state, execute programs, scripts, builds, and tests, and perform any task supported by installed command-line tools. "
    "Use grep_files only to find a non-empty text string or pattern. Never pass an empty query string. "
    "Use read_files to read numbered lines from a single file before making statements about that file's contents. "
    "State only facts confirmed by tool output you actually received. "
    "If you did not inspect something or do not know the answer, state that directly."
)

tools_mapping = {
    "grep_files": grep_files,
    "bash": bash,
    "read_files": read_files,
}


def execute_tool(
    tool_call,
) -> str:
    function_name = tool_call["function"]["name"]

    func = tools_mapping.get(function_name, None)
    if func is None:
        return f"[ERROR] unknown tool : {function_name}"

    try:
        # If arguments is an empty string "", replace it with "{}" before json.loads runs.
        args = json.loads(tool_call["function"]["arguments"] or "{}")
        if not isinstance(args, dict):
            raise TypeError("tool arguments must be a JSON object")
        return str(func(**args))
    except (json.JSONDecodeError, TypeError, OSError, ValueError) as e:
        return f"[ERROR] : {e}"


def call_with_fallback(
        messages: list[dict], 
        start_index: int = 0, 
        stream: bool = True,
        print_fn : Callable = print, 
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
                stream_options={"include_usage" : True} \
                    if stream else None,
                model=provider["model"],
                temperature=0.0,
                messages=messages,
                stream=stream,
                tools=agent_tools,
            )

            if not stream:
                if response.usage:
                    print_fn(
                        f"[tokens] input={response.usage.prompt_tokens} |"
                        f"output={response.usage.completion_tokens} |"
                        f"total={response.usage.total_tokens}"
                    )

                choice = response.choices[0] 
                if choice.finish_reason == "length":
                    print_fn("\n[WARNING] Reply was cut off at max token limit.")
                 
                msg= choice.message
                if msg.content:
                    print_fn(msg.content)
                return (
                    msg.content or "",
                    [tc.model_dump() for tc in (msg.tool_calls or [])],
                    (start_index + offset) % total,
                )

            # Store text pieces here so we can put the full text into messages for tool calls.
            full_response = []
            # Map each tool call number (tc.index: 0, 1, 2...) to its one dict.
            # Step 1: With stream=True, response yields one small chunk at a time.
            # Each chunk uses .delta (the new piece only), not .message (the full reply).
            tool_calls = {}

            with response:
                for chunk in response:
                    # when inlcude_usage : True in ..completions.create() openai give all users in last token where .uses have choice missing.
                    if chunk.usage:
                        print_fn(
                            f"\n[tokens] input={chunk.usage.prompt_tokens} |"
                            f"output={chunk.usage.completion_tokens} |"
                            f"total={chunk.usage.total_tokens}" 
                        )
                    if not chunk.choices:
                        continue

                    choice = chunk.choices[0]
                    if choice.finish_reason == "length":
                        print_fn("\n[WARNING] Reply was cut off at max token limit.")

                    # Step 2: Print each new text piece right away and save it.
                    if choice.delta.content:
                        print_fn(choice.delta.content, end="", flush=True)
                        full_response.append(choice.delta.content)

                    # Step 3: Collect tool call pieces across chunks.
                    # One tool call is often split across many chunks.
                    # All chunks for the same tool call share the same tc.index (for example, 0).
                    if choice.delta.tool_calls:
                        for tc in choice.delta.tool_calls:
                            # Create the dict ONLY the first time we see this tc.index.
                            # Later chunks with the same tc.index reuse this same dict instead of overwriting it.
                            tc_dict = tool_calls.setdefault(
                                tc.index,
                                {
                                    "id": "",
                                    "type": "function",
                                    "function": {
                                        "arguments": "",
                                        "name": "",
                                    },
                                },
                            )
                            # The server usually sends tc.id only in the first chunk, and None in later chunks.
                            # Checking "if tc.id:" stops later empty chunks from erasing the saved id.
                            if tc.id:
                                tc_dict["id"] = tc.id
                            # Use += so new text pieces are added to the end instead of overwriting old text.
                            if tc.function and tc.function.name:
                                tc_dict["function"]["name"] += tc.function.name
                            if tc.function and tc.function.arguments:
                                tc_dict["function"]["arguments"] += tc.function.arguments

            if full_response:
                print_fn()

            # Step 4: Return the joined text string and a list of complete tool call dicts.
            # list(tool_calls.values()) drops the index keys (0, 1...) and keeps only the dicts.
            return (
                "".join(full_response),
                list(tool_calls.values()),
                (start_index + offset) % total,
            )
        except OpenAIError as err:
            last_error = f"{provider['name']} error: {err}"

    raise RuntimeError(f"All providers failed: {last_error}")


def run_agent(
    user_prompt: str,
    print_fn : Callable = print, 
    max_steps: int = MAX_STEPS,
    stream: bool = False,  
    log_hud: Callable[[str], None] | None = None,
):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    provider_index = 0

    for step in range(1, max_steps + 1):
        try:
            full_response, tool_calls, provider_index = call_with_fallback(
                messages,
                start_index=provider_index,
                stream=stream,
                print_fn = print_fn,
            )
        except RuntimeError as err:
            if print_fn:
                print_fn(f"[ERROR] {err}")
            return f"[ERROR] {err}"

        if not tool_calls:
            return full_response

        messages.append(
            {
                "role": "assistant",
                "content": full_response or None,
                "tool_calls": tool_calls,
            }
        )

        for tool_call in tool_calls:
            if print_fn:
                print_fn(
                    f"({tool_call['function']['name']})"
                    f" > {tool_call['function']['arguments']}"
                )
            result = execute_tool(tool_call)
            if print_fn:
                print_fn(f"             < {result}")
            messages.append(
                {"role": "tool", "tool_call_id": tool_call["id"], "content": result}
            )

    if print_fn:
        print_fn("Reached maximum tool steps without a final answer")
    return "Reached maximum tool steps without a final answer"
