# config_loader.py
'''Config loader to read settings from config.json.'''

import json
from typing import Dict, Any


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    """Load pipeline configuration and validate required list fields.

    Args:
        config_path: Path to the JSON configuration file.

    Returns:
        Parsed configuration dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        json.JSONDecodeError: If the JSON is invalid.
        ValueError: If required list fields are missing or not lists.
    """
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    data_types = config.get("data_type", {}).get("selected")
    if not isinstance(data_types, list):
        raise ValueError("config['data_type']['selected'] must be a list")

    outputs = config.get("desired_output", {}).get("selected")
    if not isinstance(outputs, list):
        raise ValueError("config['desired_output']['selected'] must be a list")

    return config
