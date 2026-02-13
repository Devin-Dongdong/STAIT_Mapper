# utils/memory_check.py
'''Memory validation utility to prevent out-of-memory failures.'''

from pathlib import Path
from typing import Dict
import psutil

def validate_memory_requirements(world_dir: Path, config: Dict) -> None:
    """
    Validate system has enough available memory for processing.
    
    Compares dataset size against actual available system memory (not total).
    Warns or raises error if dataset is too large for available RAM.
    
    Args:
        world_dir: Path to World/ directory containing input data
        config: Pipeline configuration with memory_check settings
        
    Raises:
        MemoryError: If dataset exceeds available memory (when strict_mode=True)
        FileNotFoundError: If World directory doesn't exist
    """
    if not world_dir.exists():
        raise FileNotFoundError(f"World directory not found: {world_dir}")

    # Get configuration
    memory_config = config.get('memory_check', {})
    strict_mode = memory_config.get('strict_mode', True)
    safety_buffer_gb = memory_config.get('safety_buffer_gb', 2.0)

    # Calculate dataset size
    dataset_size_bytes = _get_directory_size(world_dir)
    dataset_gb = dataset_size_bytes / (1024**3)

    # Get available system memory
    mem_info = psutil.virtual_memory()
    available_gb = mem_info.available / (1024**3)
    total_gb = mem_info.total / (1024**3)

    # Calculate usable RAM (available minus safety buffer)
    usable_gb = available_gb - safety_buffer_gb

    # Print memory status
    print("\n" + "="*60)
    print("Memory Check")
    print("="*60)
    print(f"  Dataset size:        {dataset_gb:>8.2f} GB")
    print(f"  Total system RAM:    {total_gb:>8.2f} GB")
    print(f"  Available RAM:       {available_gb:>8.2f} GB")
    print(f"  Safety buffer:       {safety_buffer_gb:>8.2f} GB")
    print(f"  Usable RAM:          {usable_gb:>8.2f} GB")
    print("-"*60)

    # Check if dataset fits in usable memory
    if dataset_gb > usable_gb:
        # Memory insufficient
        msg = (
            f"Dataset ({dataset_gb:.2f} GB) exceeds usable RAM ({usable_gb:.2f} GB).\n"
            f"  Available RAM: {available_gb:.2f} GB\n"
            f"  Safety buffer: {safety_buffer_gb:.2f} GB\n"
            f"  Usable: {usable_gb:.2f} GB\n\n"
            f"Processing will likely fail due to insufficient memory."
        )

        if strict_mode:
            print("  ✗ FAILED - Dataset too large for available memory")
            print("="*60)
            raise MemoryError(msg)
        else:
            print("  ⚠ WARNING - Dataset too large for available memory")
            print("="*60)
            print(f"\n⚠️  WARNING: {msg}\n")
            print("Continuing anyway (strict_mode=false)...")
    else:
        # Memory sufficient
        margin_gb = usable_gb - dataset_gb
        margin_pct = (margin_gb / usable_gb) * 100
        print(f"  ✓ PASSED - {margin_gb:.2f} GB headroom ({margin_pct:.1f}%)")
        print("="*60)

def _get_directory_size(directory: Path) -> int:
    """
    Calculate total size of all files in directory recursively.
    
    Args:
        directory: Path to directory
        
    Returns:
        Total size in bytes
    """
    total_size = 0

    try:
        for path in directory.rglob('*'):
            if path.is_file():
                try:
                    total_size += path.stat().st_size
                except (OSError, PermissionError):
                    # Skip files we can't read
                    continue
    except (OSError, PermissionError) as e:
        print(f"Warning: Could not fully scan directory {directory}: {e}")

    return total_size
