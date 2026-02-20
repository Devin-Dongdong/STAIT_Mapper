import pytest
from utils.config_loader import load_config

def test_load_valid_config(config_file):
    config = load_config(str(config_file))
    assert "world_directory" in config
    assert config["data_type"]["selected"] == ["mesh"]

def test_missing_required_field(tmp_path, valid_config_dict):
    del valid_config_dict["units"]
    config_path = tmp_path / "bad_config.json"
    import json
    with open(config_path, "w") as f:
        json.dump(valid_config_dict, f)
    with pytest.raises(ValueError):
        load_config(str(config_path))