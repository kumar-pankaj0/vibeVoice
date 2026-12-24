import asyncio
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from src.agents.context import append_step_group, build_messages, estimate_token_count, compact_step_groups
from src.agents.tools import bash, read_files, grep_files
from src.agents.prompts.agent import SUBAGENT_SYSTEM_PROMPT
from src.agents.tools import tools as agent_tools
from src.agents.utils import format_tool_log, load_config

CONFIG = load_config()
COMPACTION_THRESHOLD = CONFIG["compaction_threshold"]

tools_mapping = {
    "grep_files": grep_files,
    "bash": bash,
    "read_files": read_files,
}


def execute_tool(
    tool_call: dict,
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


def print_usage(usage: Any, print_fn: Callable[..., None], prefix: str = "") -> None:
    """Print token usage counts when the provider returns usage data.

    Steps:
    1. If usage is missing, return without printing.
    2. Format input, output, and total token counts into one line.
    3. Pass that line to print_fn with any leading prefix.
    """
    if not usage:
        return
    print_fn(
        f"{prefix}[tokens] input={usage.prompt_tokens} |"
        f"output={usage.completion_tokens} |"
        f"total={usage.total_tokens}"
    )


def merge_tool_call_deltas(
    tool_calls: dict[int, dict],
    delta_tool_calls: list[Any],
) -> dict[int, dict]:
    """Add streamed tool call pieces into the tool_calls dict and return it.

    Steps:
    1. Visit each streamed tool call piece in delta_tool_calls.
    2. Reuse or create the dict entry for that piece's index.
    3. Save tc.id when present so later empty chunks do not erase it.
    4. Append function name and arguments text pieces to the end of the saved strings.
    5. Return the updated tool_calls dict.
    """
    for tc in delta_tool_calls:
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
        if tc.id:
            tc_dict["id"] = tc.id
        if tc.function and tc.function.name:
            tc_dict["function"]["name"] += tc.function.name
        if tc.function and tc.function.arguments:
            tc_dict["function"]["arguments"] += tc.function.arguments
    return tool_calls


def parse_non_stream_response(
    response: Any,
    print_fn: Callable[..., None],
) -> tuple[str, list[dict]]:
    """Turn a complete non-stream response into reply text and tool call dicts.

    Steps:
    1. Print token usage when response.usage is present.
    2. Warn when finish_reason is length (reply cut off at max token limit).
    3. Print choice.message.content when it is not empty.
    4. Return the reply text (or empty string) and the list of tool call dicts.
    """
    print_usage(response.usage, print_fn)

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


async def parse_stream_response(
    response: Any,
    print_fn: Callable[..., None],
) -> tuple[str, list[dict]]:
    """Read a streamed response into full reply text and complete tool call dicts.

    Steps:
    1. Start an empty full_response list and an empty tool_calls dict.
    2. Read each chunk from response.
    3. Print token usage when chunk.usage is present, and skip chunks with no choices.
    4. Warn when finish_reason is length (reply cut off at max token limit).
    5. Print and save each new text piece from choice.delta.content.
    6. Merge any streamed tool call pieces into tool_calls with merge_tool_call_deltas.
    7. Print a final newline if any text pieces were printed.
    8. Return the joined reply text and list(tool_calls.values()).
    """
    full_response: list[str] = []
    tool_calls: dict[int, dict] = {}

    async with response:
        async for chunk in response:
            print_usage(chunk.usage, print_fn, prefix="\n")
            if not chunk.choices:
                continue

            choice = chunk.choices[0]
            if choice.finish_reason == "length":
                print_fn("\n[WARNING] Reply was cut off at max token limit.")

            if choice.delta.content:
                print_fn(choice.delta.content, end="", flush=True)
                full_response.append(choice.delta.content)

            if choice.delta.tool_calls:
                tool_calls = merge_tool_call_deltas(tool_calls, choice.delta.tool_calls)

    if full_response:
        print_fn()

    return "".join(full_response), list(tool_calls.values())


async def call_llm(
    client: AsyncOpenAI,
    messages: list[dict],
    tools: list[dict],
    model: str,
    stream: bool = True,
    print_fn: Callable[..., None] = print,
) -> tuple[str, list[dict]]:
    """Call the model once and return its full reply text and tool calls.

    Steps:
    1. Send messages, tools, and model settings to client.chat.completions.create.
    2. When stream is False, pass response to parse_non_stream_response and return its result.
    3. When stream is True, pass response to parse_stream_response and return its result.
    """
    extra = {"stream_options": {"include_usage": True}} if stream else {}
    response = await client.chat.completions.create(
        model=model,
        temperature=0.0,
        messages=messages,
        stream=stream,
        tools=tools,
        **extra,
    )

    if not stream:
        return parse_non_stream_response(response, print_fn)

    return await parse_stream_response(response, print_fn)

async def spawn_subagent(
    client: AsyncOpenAI,
    model: str,
    args: dict,
    step_group: list[list[dict]],
    running_subagents: list[asyncio.Task],
    agent_tools: list[dict],
    stream: bool = False,
    log_hud: Callable[[str], None] | None = None,
) -> tuple[list[asyncio.Task], str]:
    user_prompt = args.get("user_prompt")
    subagent_name = args.get("subagent_name")
    if not isinstance(user_prompt, str) or not user_prompt.strip():
        return running_subagents, "[ERROR] missing or empty user_prompt"
    if not isinstance(subagent_name, str) or not subagent_name.strip():
        return running_subagents, "[ERROR] missing or empty subagent_name"

    log_dir = Path(CONFIG.get("subagent_log_dir", "/tmp/subagents")) / subagent_name
    log_path = log_dir / "execution_logs.log"
    log_dir.mkdir(parents=True, exist_ok=True)

    def subagent_print_fn(*parts: Any, **kwargs: Any) -> None:
        line = " ".join(str(p) for p in parts)
        with open(log_path, "a", encoding="utf-8") as log_file:
            log_file.write(line + kwargs.get("end", "\n"))

    subagent_task_object = asyncio.create_task(
        run_agent(
            client=client,
            model=model,
            step_group=[[{"role": "user", "content": user_prompt}]],
            system_prompt=SUBAGENT_SYSTEM_PROMPT,
            agent_tools=agent_tools,
            running_subagents=None,
            print_fn=subagent_print_fn,
            stream=stream,
        ),
        name=subagent_name,
    )
    running_subagents.append(subagent_task_object)
    running_count = sum(1 for task in running_subagents if not task.done())
    spawn_message = (
        f"Started background subagent '{subagent_name}'. "
        f"It is now running separately while you continue working. "
        f"Total subagents currently running: {running_count}. "
        f"Its live logs are saved at {log_path}. "
        f"When it finishes, its final result will be sent to you automatically."
    )
    return running_subagents , spawn_message

def create_subagent_result_message(
    subagent_name: str,
    subagent_task: asyncio.Task,
) -> str:
    """Turn a finished subagent task into a plain text message for the main agent."""
    try:
        _, answer = subagent_task.result()
        return f"Subagent '{subagent_name}' finished.\nResult:\n{answer}"
    except Exception as err:
        return f"Subagent '{subagent_name}' failed with error: {err}"


def collect_finished_subagents(
    step_group: list[list[dict]],
    running_subagents: list[asyncio.Task] | None,
    print_fn: Callable[..., None] = print,
) -> list[list[dict]]:
    """Save results from finished background subagents into step_group.

    Steps:
    1. If running_subagents is None or empty, return step_group unchanged.
    2. Walk through a copy of running_subagents so removing a finished task is safe.
    3. For each task that is done, build its result message with create_subagent_result_message.
    4. Append that message to step_group so the model keeps seeing it on later turns.
    5. Print a short finished log when print_fn is set.
    6. Remove the finished task from running_subagents.
    7. Return the updated step_group.
    """
    if not running_subagents:
        return step_group

    for subagent_task in list(running_subagents):
        if subagent_task.done():
            subagent_name = subagent_task.get_name()
            content = create_subagent_result_message(subagent_name, subagent_task)
            step_group = append_step_group(
                step_groups=step_group,
                messages=[{"role": "user", "content": content}],
                print_fn=print_fn,
            )
            running_subagents.remove(subagent_task)
            if print_fn:
                print_fn(
                    f"[subagent] finished: {subagent_name} "
                    f"(result sent to main agent, still running={len(running_subagents)})"
                )

    return step_group


async def compact_if_needed(
    client: AsyncOpenAI,
    model: str,
    step_group: list[list[dict]],
    messages: list[dict],
    system_prompt: str,
    print_fn: Callable[..., None] = print,
) -> tuple[list[list[dict]], list[dict], str | None]:
    """Summarize old step groups when the estimated token count is over the limit.

    Steps:
    1. Add up the estimated tokens for every message content and tool_calls field.
    2. If total_tokens is not over COMPACTION_THRESHOLD, return step_group, messages, and None.
    3. Log that compaction is starting when print_fn is set.
    4. Call compact_step_groups to replace old step groups with one summary.
    5. Rebuild messages from the compacted step_group and user_prompt.
    6. Log the group and token counts before and after compaction when print_fn is set.
    7. If OpenAIError happens, log the error and return it as the third item.
    8. Return step_group, messages, and None when compaction succeeds.
    """
    total_tokens = sum(
        estimate_token_count(msg.get("content"))
        + estimate_token_count(
            json.dumps(msg["tool_calls"]) if msg.get("tool_calls") else None
        )
        for msg in messages
    )
    if total_tokens <= COMPACTION_THRESHOLD:
        return step_group, messages, None

    try:
        # user_prompt also have in step_groups, so user_prompt also compacting and its right behaviour 
        old_group_count = len(step_group)
        if print_fn:
            print_fn(
                f"[compact] starting (tokens={total_tokens}, limit={COMPACTION_THRESHOLD}, groups={old_group_count})"
            )
        step_group = await compact_step_groups(client, model, step_group)
        step_group, messages = build_messages(
            step_groups=step_group,
            system_prompt=system_prompt
        )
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
        return step_group, messages, None
    except OpenAIError as err:
        if print_fn:
            print_fn(f"[ERROR] {err}")
        return step_group, messages, f"[ERROR] {err}"


async def run_tool_calls(
    client: AsyncOpenAI,
    model: str,
    tool_calls: list[dict],
    agent_tools: list[dict],
    groups: list[dict], 
    running_subagents: list[asyncio.Task] | None,
    print_fn: Callable[..., None] | None= None,
) -> tuple[list[dict], list[asyncio.Task] | None]:
    """Run every tool call from one model reply and append the tool messages to groups.

    Steps:
    1. Walk through each tool_call in order and print its short log when print_fn is set.
    2. If the tool name is spawn_subagent, block subagents from spawning another subagent.
    3. Parse the JSON arguments for spawn_subagent and append an error message if invalid.
    4. Remove spawn_subagent from the subagent tool list so the subagent cannot spawn more.
    5. Call spawn_subagent with the main agent running_subagents list and append its reply.
    6. For any other tool name, run execute_tool and append its result message to groups.
    7. Return the updated groups list and the updated running_subagents list.
    """
    

    for tool_call in tool_calls:
        if print_fn:
            print_fn(format_tool_log(tool_call))

        if tool_call["function"]["name"] == "spawn_subagent":
            # The main agent receives a list (even when empty). Only a subagent receives None
            # from spawn_subagent, so this check blocks a subagent from spawning another subagent.
            if running_subagents is None:
                groups.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": "[ERROR] subagents cannot spawn other subagents",
                    }
                )
                continue

            try:
                args = json.loads(tool_call["function"]["arguments"] or "{}")
                if not isinstance(args, dict):
                    raise TypeError("tool arguments must be a JSON object")
            except (json.JSONDecodeError, TypeError) as err:
                groups.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": f"[ERROR] : {err}",
                    }
                )
                continue

            # Remove spawn_subagent from the subagent's tool list so the subagent does not see
            # or call spawn_subagent to start another subagent.
            subagent_tools = [
                t for t in agent_tools if t["function"]["name"] != "spawn_subagent"
            ]
            running_subagents, spawn_message = await spawn_subagent(
                client=client,
                model=model,
                args=args,
                # Pass the main agent's list so spawn_subagent func appends the new task into it.
                running_subagents=running_subagents,
                step_group=[],
                agent_tools=subagent_tools,
                stream=False,
                log_hud=None,
            )
            groups.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": spawn_message,
                }
            )
            continue

        result = execute_tool(tool_call)
        groups.append(
            {"role": "tool", "tool_call_id": tool_call["id"], "content": result}
        )

    return groups, running_subagents

async def wait_for_subagent_or_stall(
    active_subagent: list[asyncio.Task],
) -> list[str]:
    """Wait until one subagent finishes or a subagent log file stops changing.

    Steps:
    1. Loop while active_subagent is not empty.
    2. Wait up to 30 seconds for any task in active_subagent to finish.
    3. If any task finished, return an empty list so run_agent collects its result.
    4. Otherwise, check each running task's execution_logs.log file modified time.
    5. If a log file has not changed for more than CONFIG["subagent_timeout"] seconds,
       add a plain status message with the subagent name, wait time, and log path.
    6. When at least one stall message exists, return the list of messages.
    7. If active_subagent becomes empty, return an empty list.
    """
    while active_subagent:
        done, _ = await asyncio.wait(
            active_subagent,
            timeout=30,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if done:
            return []

        subagent_checkout_triger: list[str] = []
        for task_object in active_subagent:
            subagent_name = task_object.get_name()
            subagent_logpath = Path(CONFIG["subagent_log_dir"]) / subagent_name / "execution_logs.log"
            if subagent_logpath.exists():
                stats = subagent_logpath.stat()
                edit_gap = time.time() - stats.st_mtime
                if edit_gap > CONFIG["subagent_timeout"]:
                    msg = (
                        f"Subagent '{subagent_name}' has not written to its log for "
                        f"{int(edit_gap)} seconds. Log file: {subagent_logpath}. "
                        "You may read that log file to check progress or see if it is stuck."
                    )
                    subagent_checkout_triger.append(msg)

        if subagent_checkout_triger:
            return subagent_checkout_triger
    return []

async def run_agent(
    client: AsyncOpenAI,
    model: str,
    step_group: list[list[dict]],
    agent_tools: list[dict],
    system_prompt: str,
    print_fn: Callable[..., None] = print,
    running_subagents: list[asyncio.Task] | None = None,
    stream: bool = False,
    log_hud: Callable[[str], None] | None = None,
) -> tuple[list[list[dict]], str]:
    """Run the agent loop in a linear sequence of steps until it returns a final answer.

    Steps on each loop turn:
    1. Call collect_finished_subagents to save results from finished background subagents.
    2. Call build_messages to build the full message list from step_group and user_prompt.
    3. Call compact_if_needed to summarize old step groups when tokens are over the limit.
    4. Call call_llm to get full_response and tool_calls from the model.
    5. When tool_calls is empty, save the assistant reply, return it if no subagents are
       still running, or wait for one running subagent to finish before looping again.
    6. Create groups with the assistant message holding full_response and tool_calls.
    7. Call run_tool_calls with groups to run every tool call and return the updated groups.
    8. Call append_step_group to save the updated groups into step_group.
    """
    while True:

        step_group = collect_finished_subagents(step_group, running_subagents, print_fn)
        step_group, messages = build_messages(
            step_groups=step_group,
            system_prompt=system_prompt,
        )
        step_group, messages, error = await compact_if_needed(
            client, model, step_group, messages, system_prompt, print_fn
        )
        if error:
            return step_group, error

        try:
            full_response, tool_calls = await call_llm(
                client=client,
                tools=agent_tools,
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
            step_group = append_step_group(
                step_groups=step_group,
                messages=[{"role": "assistant", "content": full_response or None}],
            )
            if not running_subagents:
                return step_group, full_response

            stall_agents_messages = await wait_for_subagent_or_stall(running_subagents)
            for stall_messages in stall_agents_messages:
                step_group = append_step_group(
                    step_groups=step_group,
                    messages=[{"role": "assistant", "content": stall_messages}],
                    print_fn=print_fn,
                )
                if print_fn:
                    print_fn(
                        f"[subagent] timeout after {CONFIG['subagent_timeout']}s "
                        f"(still running={len(running_subagents)})"
                    )
            continue

        groups = [
            {
                "role": "assistant",
                "content": full_response or None,
                "tool_calls": tool_calls,
            }
        ] 
        groups, running_subagents = await run_tool_calls(
            client=client,
            groups = groups, 
            model=model,
            tool_calls=tool_calls,
            agent_tools=agent_tools,
            running_subagents=running_subagents,
            print_fn=print_fn,
        )

        step_group = append_step_group(
            step_groups=step_group,
            messages=groups,
            print_fn=print_fn,
        )
