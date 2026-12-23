import shutil
import subprocess

from src.agents.utils import load_config

CONFIG = load_config()
MAX_OUTPUT_TOKEN = CONFIG["max_output_token"]
MAX_READ_LINE = CONFIG["max_read_line"]
TIMEOUT = CONFIG["tool_timeout"]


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


def read_files(path: str, start_line: int = 1, end_line: int | None = None):
    """Read some lines from one file, and put a line number in front of each line.

    read_file work in this  order: 
    1. If start_line is not given, use 1. If start_line is less than 1, also use 1.
    2. If end_line is not given, set end_line to start_line plus MAX_READ_LINE, then minus 1.
    3. If end_line is less than start_line, return an error message and stop.
    4. Count the lines from start_line to end_line, and count the start_line itself and the end_line itself too. If that count is more than MAX_READ_LINE, return an error message and stop.
    5. Open the file and read it one line at a time.
    6. Count every line in the file to learn the total number of lines.
    7. Keep each line whose number is from start_line to end_line, and count the start_line itself and the end_line itself too.
    8. If the file cannot be opened or read, return an error message and stop.
    9. If the file has 0 lines, return the text "File is empty" and stop.
    10. If start_line is greater than the total number of lines, return an error message and stop.
    11. Return one header line that tells the range and the total number of lines, then the kept lines.
    """
    total_lines = 0 
    last_line_shown = 0 
    selected_lines = [] 
    
    if start_line is None:
        start_line = 1 
    start_line = max(1, start_line)
    if end_line is None:
        end_line = start_line + MAX_READ_LINE - 1 
    
    if end_line < start_line:
        return "Error: end_line must be greater than or equal to start_line"
  
    if (end_line - start_line + 1) > MAX_READ_LINE:
         
        return f"Error: too many lines requested. Read at most {MAX_READ_LINE} lines at a time."
    
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line_number, line_text in enumerate(f, start=1):
                total_lines = line_number 
                if line_number >= start_line and line_number <= end_line:
                    last_line_shown = line_number 
                    selected_lines.append(
                        f"{line_number}: {line_text}"
                    )
                    
    except OSError as err:
        return f"Error reading file '{path}': {err}"
                                    
    if total_lines == 0:
        return "File is empty"

    if start_line > total_lines:
        return f"Error: start_line {start_line} is greater than total lines in file ({total_lines} lines)"

    header_line = f"Showing lines {start_line}-{last_line_shown} of total {total_lines} lines"
    return header_line + "\n" + "".join(selected_lines)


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
                        "description": "Directory or file path to search inside. You can leave this out; then the tool searches in the current directory, written as '.'."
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
            "description": "Read numbered lines from one file. You can leave out start_line and end_line. When you leave out start_line, reading starts at line 1. When you leave out end_line, the tool reads 500 lines, and the start_line itself counts as the first of those 500 lines. One read gives you at most 500 lines.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path of the file to read.",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "The first line to read. You can leave this out; then reading starts at line 1. If you give a number below 1, the tool starts at line 1 anyway.",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "The last line to read. The end_line itself is also read. You can leave this out; then the tool reads 500 lines, and the start_line itself counts as the first of those 500 lines.",
                    },
                },
                "required": ["path"],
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
    {
        "type": "function",
        "function": {
            "name": "wait",
            "description": "Pause execution for a given number of seconds. Running background helper agents continue during the pause.",
            "parameters": {
                "type": "object",
                "properties": {
                    "seconds": {
                        "type": "number",
                        "description": "Number of seconds to wait. Must be greater than 0.",
                    }
                },
                "required": ["seconds"],
                "additionalProperties": False,
            },
        },
    },
    {
            "type" : "function", 
            "function"  : {
                "name" : "spawn_subagent", 
                "description" : "Start a separate helper agent in the background to work on one task while you continue. It returns immediately with the log file path. When the helper agent finishes, its final result is given back to you automatically.", 
                "parameters" : {
                        "type": "object", 
                        "properties" : {
                            "user_prompt" : {
                                "type" : "string", 
                                "description" : "The full, clear task description to give to the background helper agent."
                                }, 
                        "subagent_name" : {
                                "type" : "string", 
                                "description" : "A short plain name for the background helper agent, used for its log folder and status messages."
                            } 

                            },
                        "required" : ["user_prompt", "subagent_name"], 
                        "additionalProperties": False,
                    }
                }
        }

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
