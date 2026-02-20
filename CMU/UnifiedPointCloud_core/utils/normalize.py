# utils/normalize.py
'''Functions to normalize point clouds to STAIT coordinate system and scale.'''
from typing import Dict

import numpy as np
import open3d as o3d

def get_rotation_matrix(source_coords: Dict[str, str]) -> np.ndarray:
    """Get rotation matrix to transform from source coordinates to STAIT."""
    stait_coords = {
        "forward": "+X",
        "up": "+Z",
        "left": "+Y"
    }

    axes_map = {
        '+X': np.array([1, 0, 0]),
        '-X': np.array([-1, 0, 0]),
        '+Y': np.array([0, 1, 0]),
        '-Y': np.array([0, -1, 0]),
        '+Z': np.array([0, 0, 1]),
        '-Z': np.array([0, 0, -1]),
    }

    # Create basis matrices where columns are the axis directions
    source_basis = np.column_stack([
        axes_map[source_coords['forward']],
        axes_map[source_coords['left']],
        axes_map[source_coords['up']]
    ])

    stait_basis = np.column_stack([
        axes_map[stait_coords['forward']],
        axes_map[stait_coords['left']],
        axes_map[stait_coords['up']]
    ])

    # Rotation: R = stait_basis * source_basis^-1
    rotation = stait_basis @ np.linalg.inv(source_basis)

    return rotation

def get_scale_factor(selected_unit: str) -> float:
    """Get scale factor from selected unit to cm."""
    unit_factors = {
        "mm": 0.1,
        "cm": 1.0,
        "m": 100.0,
        "km": 100000.0,
        "in": 2.54,
        "ft": 30.48
    }
    return unit_factors.get(selected_unit, 1.0)

def transform_to_stait(pcd: o3d.geometry.PointCloud, 
                       source_coords: Dict[str, str],
                       selected_unit: str) -> o3d.geometry.PointCloud:
    """Transform point cloud to STAIT coordinates and scale to cm.
    
    Only applies transformations if source differs from STAIT standard:
    - STAIT coordinates: forward=+X, up=+Z, left=+Y
    - STAIT units: cm
    """
    stait_coords = {
        "forward": "+X",
        "up": "+Z",
        "left": "+Y"
    }
    stait_unit = "cm"

    # Check if scaling is needed
    scale_factor = get_scale_factor(selected_unit)
    if selected_unit != stait_unit:
        pcd.scale(scale_factor, center=(0, 0, 0))
        print(f"  Scaled from {selected_unit} to {stait_unit} (factor: {scale_factor})")

    # Check if rotation is needed
    if source_coords != stait_coords:
        rotation = get_rotation_matrix(source_coords)

        # Check if rotation matrix is identity (no actual rotation needed)
        if not np.allclose(rotation, np.eye(3)):
            pcd.rotate(rotation, center=(0, 0, 0))
            print(
                "  Rotated from {"
                f"'forward': {source_coords['forward']}, "
                f"'up': {source_coords['up']}, "
                f"'left': {source_coords['left']}"
                f" to STAIT standard."
                )

    return pcd
