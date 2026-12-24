from collections.abc import Callable
from pathlib import Path

from openai import AsyncOpenAI
from src.agents.prompts.agent import AGENT_SYSTEM_PROMPT
from src.agents.prompts.compaction import build_compact_user_prompt, COMPACT_SYSTEM_PROMPT
from src.agents.utils import load_config, write_in_file

CONFIG = load_config()
MAX_TOKEN_COUNT = CONFIG["max_token_count"]
START_CONTENT_LEN = CONFIG["start_content_len"]
END_CONTENT_LEN = CONFIG["end_content_len"]
TOOL_OUTPUT_DIR = Path(CONFIG["tool_output_dir"])
KEEP_RECENT_STEP_GROUPS = CONFIG["keep_recent_step_groups"]


def estimate_token_count(content: str | None) -> int:
    """Return a rough token count for one text string.

    This does not use a real tokenizer. It assumes one token is about four characters.

    Steps:
    1. If content is None, treat it as an empty string.
    2. Count the characters in the string.
    3. Divide the count by four and drop the remainder.
    4. Return the result.
    """
    return len(content or "") // 4


def build_messages(step_groups: list[list[dict]], user_prompt: str) -> tuple[list[list[dict]], list[dict]]:
    """Build the message list for one model call.

    The list starts with the system prompt and the user prompt.
    Every message from every step group is added after them in the same order.

    Steps:
    1. Make one message with role "system" and content AGENT_SYSTEM_PROMPT.
    2. Make one message with role "user" and content user_prompt.
    3. Put both messages into a new list.
    4. Visit each step group in step_groups from first to last.
    5. Add every message in that step group to the end of the list.
    6. Return step_groups and the new list.

    This function does not change step_groups.
    """
    messages = [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    for group in step_groups:
        messages.extend(group)

    return step_groups, messages


def append_step_group(
    step_groups: list[list[dict]],
    messages: list[dict],
    print_fn: Callable[..., None] | None = None,
) -> list[list[dict]]:
    """Add one step group to step_groups and return step_groups.

    One step group holds the messages from one model call and its tool results.
    This function keeps assistant messages and tool messages, and skips other roles.

    When a tool message has more estimated tokens than MAX_TOKEN_COUNT:
    - The full content is written to TOOL_OUTPUT_DIR / <tool_call_id> / content.md.
    - The message content is replaced by a short note.
    - The note holds the file path, the start of the old content, and the end of the old content.

    Steps:
    1. Make an empty list named group for this step.
    2. Visit each message in messages in order.
    3. If the role is "tool" and the content is too long, save the full content
       and append a short replacement message to group.
    4. If the role is "tool" and the content is short enough, append the message as it is.
    5. If the role is "assistant", append the message as it is.
    6. Append group to step_groups.
    7. Return step_groups.

    This function changes step_groups in place.
    """
    group = []
    # Build a tool_call_id -> function name map so we can skip compaction for read_files.
    tool_names = {
        tc["id"]: tc.get("function", {}).get("name")
        for msg in messages
        if msg["role"] == "assistant"
        for tc in (msg.get("tool_calls") or [])
    }
    for msg in messages:
        tool_call_id = msg.get("tool_call_id")
        is_read_file = tool_names.get(tool_call_id) == "read_files"
        if (
            msg["role"] == "tool"
            and not is_read_file
            and estimate_token_count(msg["content"]) > MAX_TOKEN_COUNT
        ):
            content = msg["content"]
            start_content = content[:START_CONTENT_LEN]
            end_content = content[-END_CONTENT_LEN:]
            file_path = write_in_file(
                path=Path(TOOL_OUTPUT_DIR) / msg["tool_call_id"] / "content.md",
                content=content,
            )
            if print_fn:
                print_fn(
                    f"[compact] saved long tool output ({msg['tool_call_id']}) to {file_path}"
                )
            # The next model call does not need the middle of a huge tool result.
            # It only needs to know that the output was cut, where the full file is,
            # and how the output starts and ends.
            group.append(
                {
                    "role": msg["role"],
                    "tool_call_id": msg["tool_call_id"],
                    "content": (
                        "The tool output was compacted because it was too long. "
                        f"The full tool output is saved at this file path: {file_path}\n"
                        f"{start_content}\n"
                        "... [middle compacted] ...\n"
                        f"{end_content}"
                    ),
                }
            )
        elif msg["role"] == "tool":
            group.append(msg)
        elif msg["role"] == "assistant":
            group.append(msg)

    # The newest step goes at the end so the order matches the conversation order.
    step_groups.append(group)
    return step_groups


async def compact_step_groups(
    client: AsyncOpenAI,
    model: str,
    step_groups: list[list[dict]],
) -> list[list[dict]]:
    """Replace old step groups with one summary.

    Call this function when the history token count is over the limit.
    If there is no group older than the recent groups, there is nothing to summarize.

    Steps:
    1. If len(step_groups) <= KEEP_RECENT_STEP_GROUPS, return step_groups as it is.
    2. Split the list into old_step_groups and the last KEEP_RECENT_STEP_GROUPS groups.
    3. Turn old_step_groups into one user prompt with build_compact_user_prompt.
    4. Send the system prompt and the user prompt to client with model.
    5. Read the summary text from the model response.
    6. Make one step group that holds one assistant message with the summary.
    7. Return a new list with the summary group first and the recent groups after it.

    This function does not change step_groups.
    """
    # All groups are recent, so there is no old group to summarize.
    if len(step_groups) <= KEEP_RECENT_STEP_GROUPS:
        return step_groups

    # The last groups are the work the agent is doing right now, so keep them as they are.
    # Only the older groups become one summary.
    old_step_groups = step_groups[:-KEEP_RECENT_STEP_GROUPS]
    user_prompt = build_compact_user_prompt(old_step_groups)
    response = await client.chat.completions.create(
        model=model,
        # Temperature zero asks the model to choose the most likely words each time.
        temperature=0.0,
        messages=[
            {"role": "system", "content": COMPACT_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        # We do not stream here because we only need the final summary text.
        stream=False,
    )
    summary = response.choices[0].message.content
    # A step group is a list of messages, so this group holds the one summary message.
    summary_group = [
        {
            "role": "assistant",
            "content": f"Summary of earlier steps:\n{summary}",
        }
    ]
    # The summary goes first so the model reads the old history before the recent groups.
    return [summary_group] + step_groups[-KEEP_RECENT_STEP_GROUPS:]
