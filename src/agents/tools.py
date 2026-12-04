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
            shell=True,
            cwd=cwd,
            text=True,
            errors="replace",
            check=False,
            encoding="uft-8",
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired as exe:
        parts = []
        for stream in (exe.stdout, exe.stderr):
            if isinstance(stream, bytes):
                parts.append(stream.decode("uft-8", errors="replace"))
            if stream:
                parts.append(stream)

        msg = "\n".join(parts).strip()
        return f"returncode : exe.returncode, errors = {_truncate(msg)}"

    output_parts = []
    for stream in process.stdout:
        output_parts.append(stream.decode("utf-8", errors="replace"))

    return _truncate("\n".join(output_parts).strip())
