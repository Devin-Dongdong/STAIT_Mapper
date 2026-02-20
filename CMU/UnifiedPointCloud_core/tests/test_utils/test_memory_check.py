import pytest
from utils.memory_check import validate_memory_requirements

def test_memory_check_passes(tmp_path, valid_config_dict):
    # Create empty world dir
    world_dir = tmp_path / "World"
    world_dir.mkdir()
    # Should not raise
    validate_memory_requirements(world_dir, valid_config_dict)