# config_loader.py
'''Config loader to read settings from config.json.'''

import json
from typing import Dict, Any

def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    """
    Load pipeline configuration and validate required fields and types.

    Args:
        config_path: Path to the JSON configuration file.

    Returns:
        Parsed configuration dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        json.JSONDecodeError: If the JSON is invalid.
        ValueError: If required fields are missing or not valid.
    """
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # Validate required top-level fields and types
    required_fields = {
        "world_directory": dict,
        "data_type": dict,
        "desired_output": dict,
        "coordinate_system": dict,
        "units": dict,
        "memory_check": dict
    }
    for field, expected_type in required_fields.items():
        if field not in config or not isinstance(config[field], expected_type):
            raise ValueError(
                f"Invalid configuration file: Missing or invalid '{field}' field."
                )

    # Validate world_directory.path
    world_path = config["world_directory"].get("path", None)
    if world_path is not None and not isinstance(world_path, str):
        raise ValueError(
            "Invalid configuration file: 'world_directory.path' must be a string or null."
            )

    # Validate data_type.selected and desired_output.selected
    if not isinstance(
        config["data_type"].get("selected"), list
        ) or not config["data_type"]["selected"]:
        raise ValueError(
            "Invalid configuration file: 'data_type.selected' must be a non-empty list."
        )
    if not isinstance(
            config["desired_output"].get("selected"), list
        ) or not config["desired_output"]["selected"]:
        raise ValueError(
            "Invalid configuration file: 'desired_output.selected' must be a non-empty list."
            )

    # Validate coordinate_system keys and types
    coord = config["coordinate_system"]
    for key in ["forward", "up", "left"]:
        if key not in coord or not isinstance(coord[key], str):
            raise ValueError(
                f"Invalid configuration file: 'coordinate_system.{key}' must be a string."
                )

    # Validate units.selected
    units_selected = config["units"].get("selected")
    if not isinstance(units_selected, str):
        raise ValueError(
            "Invalid configuration file: 'units.selected' must be a string."
            )

    # Validate memory_check fields
    mem = config["memory_check"]
    if "strict_mode" not in mem or not isinstance(mem["strict_mode"], bool):
        raise ValueError(
            "Invalid configuration file: 'memory_check.strict_mode' must be a boolean."
            )
    if "safety_buffer_gb" not in mem or not isinstance(
            mem["safety_buffer_gb"],
            (int, float)
        ) or mem["safety_buffer_gb"] <= 0:
        raise ValueError(
            "Invalid configuration file: 'memory_check.safety_buffer_gb' must be a positive number."
            )

    return config
