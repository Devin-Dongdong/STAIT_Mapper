import pytest
from utils.file_finder import find_world_files

def test_find_world_files_empty(tmp_path):
    world_dir = tmp_path / "World"
    world_dir.mkdir()
    result = find_world_files(str(world_dir), ["mesh"])
    assert "mesh" in result
    assert result["mesh"] == []