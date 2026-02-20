# utils/exporter.py
'''Export functions for UnifiedPointCloud to various formats.'''

from pathlib import Path
from typing import Union
import open3d as o3d
import numpy as np
from plyfile import PlyData, PlyElement

from core.unified_point_cloud import UnifiedPointCloud
from core.labeled_point_cloud import LabeledPointCloud

def export_ply(upc: UnifiedPointCloud, output_path: Union[str, Path]) -> None:
    """
    Export UnifiedPointCloud to PLY format.
    
    Args:
        upc: UnifiedPointCloud instance to export
        output_path: Path to save the PLY file
    """
    output_path = Path(output_path)
    o3d.io.write_point_cloud(str(output_path), upc.pcd)
    print(f"Exported point cloud to {output_path}")

def export_labeled_ply(lpc: LabeledPointCloud, output_path: Union[str, Path]) -> None:
    """Export LabeledPointCloud with labels and confidence as PLY properties."""
    output_path = Path(output_path)
    
    # Get data
    points = np.asarray(lpc.pcd.points)
    labels = lpc.labels
    scores = lpc.scores

    # Build vertex array with named fields
    vertex = np.zeros(len(points), dtype=[
        ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
        ('label', 'i4'),
        ('confidence', 'f4')
    ])

    vertex['x'] = points[:, 0]
    vertex['y'] = points[:, 1]
    vertex['z'] = points[:, 2]
    vertex['label'] = labels
    vertex['confidence'] = scores if scores.ndim == 1 else np.max(scores, axis=1)

    # Add colors if present
    if lpc.pcd.has_colors():
        colors = np.asarray(lpc.pcd.colors) * 255
        vertex = np.lib.recfunctions.append_fields(
            vertex, ['red', 'green', 'blue'],
            [colors[:, 0], colors[:, 1], colors[:, 2]],
            dtypes=['u1', 'u1', 'u1']
        )

    # Write PLY
    el = PlyElement.describe(vertex, 'vertex')
    PlyData([el]).write(str(output_path))
    print(f"Exported labeled point cloud to {output_path}")  # ADD confirmation

def export_gltf(lpc: LabeledPointCloud, output_path: Union[str, Path]) -> None:
    """
    Export LabeledPointCloud to glTF format.
    
    Args:
        lpc: LabeledPointCloud instance to export
        output_path: Path to save the glTF file
        
    Note:
        Placeholder - glTF export not yet implemented.
    """
    # TODO: Implement glTF export
    output_path = Path(output_path)
    print(f"glTF export not yet implemented (would save to {output_path})")

def export_glb(lpc: LabeledPointCloud, output_path: Union[str, Path]) -> None:
    """
    Export LabeledPointCloud to GLB format.
    
    Args:
        lpc: LabeledPointCloud instance to export
        output_path: Path to save the GLB file
        
    Note:
        Placeholder - GLB export not yet implemented.
    """
    # TODO: Implement GLB export
    output_path = Path(output_path)
    print(f"GLB export not yet implemented (would save to {output_path})")

def export(lpc: LabeledPointCloud, output_format: str, output_path: Union[str, Path]) -> None:
    """
    Export based on format string.
    
    Args:
        lpc: LabeledPointCloud instance to export
        output_format: Format string ('point_cloud', 'labeled_point_cloud', 'glTF', 'glb')
        output_path: Path to save the file
        
    Raises:
        ValueError: If output_format is not recognized
    """
    exporters = {
        'point_cloud': export_ply,
        'labeled_point_cloud': export_labeled_ply,
        'glTF': export_gltf,
        'glb': export_glb
    }

    if output_format not in exporters:
        raise ValueError(f"Unknown output format: {output_format}. Valid: {list(exporters.keys())}")

    exporters[output_format](lpc, output_path)
