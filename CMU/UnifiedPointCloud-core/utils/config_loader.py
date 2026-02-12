# config_loader.py
'''Config loader to read settings from config.json.'''

import json
from typing import Dict, Any


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    with open(config_path, "r") as f:
        config = json.load(f)

    data_types = config.get("data_type", {}).get("selected")
    if not isinstance(data_types, list):
        raise ValueError("config['data_type']['selected'] must be a list")

    outputs = config.get("desired_output", {}).get("selected")
    if not isinstance(outputs, list):
        raise ValueError("config['desired_output']['selected'] must be a list")

    return config