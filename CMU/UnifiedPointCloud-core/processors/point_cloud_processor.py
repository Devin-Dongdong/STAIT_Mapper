# point_cloud_processor.py
'''Processing Point Cloud Data (PLY, PCD, XYZ, LAS).
   Expected File Structure:
    World/
  ├── point_clouds/
  │   ├── scan1.ply
  │   ├── scan2.pcd
  │   ├── scan3.xyz
  │   └── scan4.las
'''

from typing import List

import open3d as o3d

from processors.base_processor import BaseProcessor
from core.unified_point_cloud import UnifiedPointCloud


class PointCloudProcessor(BaseProcessor):
    """Process point cloud files (PLY, PCD, XYZ, LAS)"""

    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        """Merge point clouds"""
        print(f"Processing {len(file_paths)} point cloud files")

        unified_pcd = o3d.geometry.PointCloud()

        for file_path in file_paths:
            pcd = o3d.io.read_point_cloud(file_path)
            unified_pcd += pcd

        upc = UnifiedPointCloud(unified_pcd)
        upc.add_metadata('data_type', 'point_cloud')
        upc.add_metadata('source_files', file_paths)
        self._add_coordinate_metadata(upc)

        upc.normalize(self.config)
        return upc
