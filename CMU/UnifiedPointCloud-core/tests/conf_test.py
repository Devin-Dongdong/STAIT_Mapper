import pytest
import tempfile
import shutil
import json
from pathlib import Path

@pytest.fixture
def sample_config(tmp_path):
    """Return a valid sample config dictionary."""
    return {
        "world_directory": {"path": str(tmp_path)},
        "data_type": {"selected": ["mesh"]},
        "desired_output": {"selected": ["point_cloud"]},
        "coordinate_system": {"forward": "+X", "up": "+Y", "left": "+Z"},
        "units": {"selected": "cm"},
        "memory_check": {"strict_mode": True, "safety_buffer_gb": 2.0}
    }

@pytest.fixture
def config_file(tmp_path, sample_config):
    """Write sample config to a temporary file and return its path."""
    config_path = tmp_path / "config.json"
    with open(config_path, "w") as f:
        json.dump(sample_config, f)
    return config_path

@pytest.fixture
def temp_world_dir(tmp_path):
    """Create a temporary world directory for testing."""
    world_dir = tmp_path / "World"
    world_dir.mkdir()
    return world_dir