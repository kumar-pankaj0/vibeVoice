import json
from collections.abc import Callable

from openai import AsyncOpenAI, OpenAIError

from src.agents.context import append_step_group, build_messages, estimate_token_count, compact_step_groups
from src.agents.tools import bash, read_files, grep_files
from src.agents.tools import tools as agent_tools
from src.agents.utils import load_config

CONFIG = load_config()
COMPACTION_THRESHOLD = CONFIG["compaction_threshold"]

tools_mapping = {
    "grep_files": grep_files,
    "bash": bash,
    "read_files": read_files,
}


def execute_tool(
    tool_call,
) -> str:
    """Run one tool call dict and return its output as a string.

    If the tool name is unknown or the arguments are invalid, returns an
    error string starting with "[ERROR]".
    """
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


async def call_llm(
    client: AsyncOpenAI,
    messages: list[dict],
    model: str,
    stream: bool = True,
    print_fn: Callable[..., None] = print,
) -> tuple[str, list[dict]]:
    """Call the model once and return its reply text and tool calls.

    When stream is True, prints text pieces as they arrive and joins the
    split tool call pieces into complete dicts.
    """
    response = await client.chat.completions.create(
        stream_options={"include_usage": True} if stream else None,
        model=model,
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

        msg = choice.message
        if msg.content:
            print_fn(msg.content)
        return (
            msg.content or "",
            [tc.model_dump() for tc in (msg.tool_calls or [])],
        )

    # Store text pieces here so we can put the full text into messages for tool calls.
    full_response = []
    # Map each tool call number (tc.index: 0, 1, 2...) to its one dict.
    # Step 1: With stream=True, response yields one small chunk at a time.
    # Each chunk uses .delta (the new piece only), not .message (the full reply).
    tool_calls = {}

    async with response:
        async for chunk in response:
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
    return "".join(full_response), list(tool_calls.values())


async def run_agent(
    client: AsyncOpenAI,
    model: str,
    step_group: list[list[dict]],
    user_prompt: str,
    print_fn: Callable[..., None] = print,
    stream: bool = False,
    log_hud: Callable[[str], None] | None = None,
) -> tuple[list[list[dict]], str]:
    """Run the agent loop until it gives a final answer or stops.

    Before each model call, compacts old step groups when the estimated
    token count is over COMPACTION_THRESHOLD. Returns the updated
    step_group list and the final answer string (or an error message).
    """
    while True: 
        step_group, messages = build_messages(step_group, user_prompt)
        total_tokens = sum(
            estimate_token_count(msg.get('content')) 
            + estimate_token_count(
                json.dumps(msg["tool_calls"]) if msg.get("tool_calls") else None
            )
            for msg in messages
        ) 
        if total_tokens > COMPACTION_THRESHOLD:
            try:
                old_group_count = len(step_group)
                if print_fn:
                    print_fn(
                        f"[compact] starting (tokens={total_tokens}, limit={COMPACTION_THRESHOLD}, groups={old_group_count})"
                    )
                step_group = await compact_step_groups(client, model, step_group)
                step_group, messages = build_messages(step_group, user_prompt)
                if print_fn:
                    new_tokens = sum(
                        estimate_token_count(msg.get("content"))
                        + estimate_token_count(
                            json.dumps(msg["tool_calls"]) if msg.get("tool_calls") else None
                        )
                        for msg in messages
                    )
                    print_fn(
                        f"[compact] done (groups={old_group_count} -> {len(step_group)}, tokens={total_tokens} -> {new_tokens})"
                    )
            except OpenAIError as err:
                if print_fn:
                    print_fn(f"[ERROR] {err}")
                return step_group, f"[ERROR] {err}"

        groups = []
        try:
            full_response, tool_calls = await call_llm(
                client=client,
                messages=messages,
                model=model,
                stream=stream,
                print_fn=print_fn,
            )
        except OpenAIError as err:
            if print_fn:
                print_fn(f"[ERROR] {err}")
            return step_group, f"[ERROR] {err}"

        if not tool_calls:
            groups.append(
                {
                    "role": "assistant",
                    "content": full_response or None,
                }
            )
            step_group = append_step_group(
                step_groups=step_group,
                messages=groups,
            )
            return step_group, full_response

        groups.append(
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
                    f" : {tool_call['function']['arguments']}"
                )
            result = execute_tool(tool_call)
            groups.append(
                {"role": "tool", "tool_call_id": tool_call["id"], "content": result}
            )
        step_group = append_step_group(
            step_groups=step_group,
            messages=groups,
            print_fn=print_fn,
        )
