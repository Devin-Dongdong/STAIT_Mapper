# unified_point_cloud.py
'''UnifiedPointCloud class definition with metadata and export methods.'''

import open3d as o3d
from typing import Optional, Dict, Any


class UnifiedPointCloud:
    """Unified point cloud with metadata"""
    
    def __init__(self, pcd: o3d.geometry.PointCloud, metadata: Optional[Dict[str, Any]] = None):
        self.pcd = pcd
        self.metadata = metadata or {}
        
    def add_metadata(self, key: str, value: Any):
        """Add metadata field"""
        self.metadata[key] = value
    
    def export_ply(self, output_path: str):
        """Export to PLY format"""
        o3d.io.write_point_cloud(output_path, self.pcd)
    
    def export_gltf(self, output_path: str):
        """Export to glTF format"""
        # TODO: Implement glTF export
        pass
    
    def export_glb(self, output_path: str):
        """Export to GLB format"""
        # TODO: Implement GLB export
        pass

    def __repr__(self):
        return f"UnifiedPointCloud(points={len(self.pcd.points)}, metadata={self.metadata})"