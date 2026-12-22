COMPACT_SYSTEM_PROMPT = (
    "You write a summary of earlier steps from an agent session. "
    "The user message lists those steps in order. "
    "Each message line starts with the role that sent it. "
    "Each tool call line shows the tool name and the exact arguments. "
    "The agent reads your summary to continue its work without reading those earlier steps again. "
    "Write the summary as plain text for the agent. "
    "Keep every fact that came from tool output. "
    "Keep every file path, command, function name, error text, number, and name exactly as it appears in the steps. "
    "Keep the user goal, every requirement, every decision already made, and every task that is not finished. "
    "Do not add facts that do not appear in the steps. "
    "Do not guess or fill a missing detail. "
    "If a tool failed, write that it failed and copy the error text. "
    "Drop repeated text and tool output that no later step uses. "
    "Use short sentences with common words. "
    "Write only the summary. Do not add a title, an introduction, or a closing note."
)


def build_compact_user_prompt(step_groups: list[list[dict]]) -> str:
    """Turn old step groups into one plain text prompt for the summary writer.

    Steps:
    1. Start with one line that explains the step list.
    2. Visit each step group in order and write its step number.
    3. For each message, write its role and its content when content is not empty.
    4. For each tool call, write the tool name and the exact arguments as name(arguments).
    5. Add one empty line after each step.
    6. End with one line that asks for the summary.
    7. Join all lines with newline characters and return the text.
    """
    lines = [
        "The earlier steps are below. Each step has a number. Each line below a step number comes from that step.",
        "",
    ]
    for step_number, group in enumerate(step_groups):
        # The number lets the summary writer point to a step later.
        lines.append(f"Step {step_number}:")
        for msg in group:
            role = msg.get("role", "")
            content = msg.get("content")
            # An assistant message can have content and tool calls at the same time.
            # We write the content first, then every tool call in that message.
            if content:
                lines.append(f"- {role}: {content}")
            for tool_call in msg.get("tool_calls") or []:
                function = tool_call.get("function", {})
                name = function.get("name", "")
                arguments = function.get("arguments", "")
                # A tool call is part of a message, not a message by itself.
                # We write name(arguments) so the tool name and the exact arguments stay visible.
                lines.append(f"- assistant tool call: {name}({arguments})")
        lines.append("")
    lines.append("Write the summary of the steps above.")
    return "\n".join(lines)
