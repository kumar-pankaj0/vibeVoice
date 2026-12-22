import json
from pathlib import Path


REQUESTED_CONFIG_TYPES = {
    "max_token_count": int,
    "start_content_len": int,
    "end_content_len": int,
    "tool_output_dir": str,
    "keep_recent_step_groups": int,
    "max_steps": int,
    "compaction_threshold": int,
    "max_output_token": int,
    "max_read_line": int,
    "tool_timeout": int,
}


def load_config() -> dict:
    config_path = Path(__file__).with_name("config.json")
    try:
        raw_text = config_path.read_text(encoding = "utf-8")
        config = json.loads(raw_text)

    except FileNotFoundError as err:
        raise ValueError(f"Missing config file: {config_path}") from err
    except json.JSONDecodeError as err:
        raise ValueError(f"Invalid JSON in {config_path}: {err}") from err

    if not isinstance(config, dict):
        raise ValueError(f"Config must be a JSON object in {config_path}")

    for key , expected_type in REQUESTED_CONFIG_TYPES.items():
        if key not in config:
            raise ValueError(f"Missing config key: {key}")
        value = config[key]
        if not isinstance(value, expected_type):
            raise ValueError(f"Config key {key} must be {expected_type.__name__}")

    return config  

def write_in_file(path: str | Path, content: str) -> str:
    """Write content to path as UTF-8 text and return the saved path as a string.

    Steps:
    1. Turn path into a Path object.
    2. Create the parent folder when it does not exist.
    3. Write content into the file with UTF-8 encoding.
    4. Return the saved path as a string.
    """
    file_path = Path(path)
    # The folder for a tool call may not exist yet, so make every missing folder first.
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return str(file_path)
