import pytest
import subprocess
from pathlib import Path

def test_main_pipeline_runs(tmp_path, config_file):
    # Copy or create a minimal dataset in tmp_path/World as needed
    # Run main.py as a subprocess, passing the config path if needed
    result = subprocess.run(
        ["python", "main.py"],
        cwd=Path(__file__).parent.parent,  # Adjust as needed
        capture_output=True,
        text=True
    )
    assert result.returncode == 0
    assert "Processed" in result.stdout