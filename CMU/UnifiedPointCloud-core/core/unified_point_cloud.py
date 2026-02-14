# unified_point_cloud.py
'''UnifiedPointCloud class definition with metadata.'''

from typing import Optional, Dict, Any
import open3d as o3d
from utils.normalize import transform_to_stait

class UnifiedPointCloud:
    """Unified point cloud with metadata"""

    def __init__(self, pcd: o3d.geometry.PointCloud, metadata: Optional[Dict[str, Any]] = None):
        self.pcd = pcd
        self.metadata = metadata or {}

    def add_metadata(self, key: str, value: Any):
        """Add metadata field"""
        self.metadata[key] = value

    def normalize(self, config: Dict):
        """Apply STAIT normalization using provided config."""
        self.pcd = transform_to_stait(
            self.pcd, config["coordinate_system"],
            config["units"]["selected"]
            )
        self.add_metadata("coordinate_system", "STAIT")
        self.add_metadata("units", "cm")
        return self

    def split_by_label(self, label_key: str) -> Dict[Any, 'UnifiedPointCloud']:
        """Split point cloud into multiple UnifiedPointClouds based on a label"""
        # TODO: Implement split functionality

    def __repr__(self):
        return f"UnifiedPointCloud(points={len(self.pcd.points)}, metadata={self.metadata})"
