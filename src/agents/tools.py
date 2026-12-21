import shutil
import subprocess

MAX_OUTPUT_TOKEN = 4000
TIMEOUT = 400


def _truncate(text: str, output_limit: int = MAX_OUTPUT_TOKEN):
    if len(text) > output_limit:
        output_text = text[:output_limit]
        return output_text
    return text


def bash(command, cwd):

    if command.strip() == "":
        return "invalid empty command"

    try:
        process = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            shell=True,
            cwd=cwd,
            text=True,
            errors="replace",
            check=False,
            encoding="utf-8",
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired as exe:
        parts = []
        for stream in (exe.stdout, exe.stderr):
            if isinstance(stream, bytes):
                parts.append(stream.decode("utf-8", errors="replace"))
            elif stream:
                parts.append(stream)

        msg = "\n".join(parts).strip()
        return f"timeout after {exe.timeout}s, errors = {_truncate(msg)}"

    output_parts = []
    for stream in (process.stdout, process.stderr):
        if stream:
            output_parts.append(stream)

    return _truncate("\n".join(output_parts).strip())


def grep_files(query: str, path: str = ".") -> str:
    """Search file contents with rg, or file names with find as fallback."""
    if not query or not query.strip():
        return "Error: empty search query"

    rg_bin = shutil.which("rg")
    cmd = (
        [rg_bin, "-n", "--no-heading", "--color=never", query, path]
        if rg_bin
        else ["grep", "-rn", query, path]
    )
    try:
        process = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            encoding="utf-8",
            timeout=TIMEOUT,
        )
    except (subprocess.TimeoutExpired, OSError) as err:
        return f"Error searching files: {err}"

    output = "\n".join(s for s in (process.stdout, process.stderr) if s).strip()
    return _truncate(output) if output else "No matches found."


def read_files(path: str, start_line: int, end_line: int):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError as err:
        return f"Error reading file '{path}': {err}"

    total_lines = len(lines)
    if total_lines == 0:
        return "File is empty"

    start = max(1, start_line)
    end = total_lines if end_line is None else min(total_lines, end_line)

    if start > total_lines:
        return f"Start line {start} is past end of file ({total_lines} lines)"
    if end < start:
        return "end_line must be >= start_line"

    selected = lines[start - 1 : end]
    numbered_lines = [
        f"{idx}: {content}" for idx, content in enumerate(selected, start=start)
    ]
    headers = f"Showing lines {start}-{end} of total {total_lines}"
    return headers + "\n" + "\n".join(numbered_lines)


tools: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "grep_files",
            "description": "Search inside files for a non-empty text string or pattern using available search tools. Never pass an empty query string.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Non-empty word or pattern to search for. Must not be empty.",
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory or file path to search inside (defaults to '.').",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_files",
            "description": "Read numbered lines from one file path between start_line and end_line.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file to read.",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "First line number to read (starts at 1).",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Last line number to read (inclusive).",
                    },
                },
                "required": ["path", "start_line", "end_line"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": "Execute any shell command or program inside the directory cwd and return its combined standard output and standard error text. Capable of inspecting directory contents and file metadata, searching or transforming text, checking system or version control state, running programs, scripts, builds, and tests, and performing any operation supported by installed command-line tools.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Non-empty shell command to run.",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Directory path where the command runs.",
                    },
                },
                "required": ["command", "cwd"],
                "additionalProperties": False,
            },
        },
    },
]

if __name__ == "__main__":
    import os

    print(
        read_files(
            path=f"{os.getcwd()}/backend/backend_parakeet.py",
            start_line=34,
            end_line=46,
        )
    )
