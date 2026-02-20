# lidar_processor.py
'''Processing LiDAR Data (LAS/LAZ).
   Expected File Structure:
    World/
  ├── lidar/
  │   ├── scan1.las
  │   ├── scan2.las
  │   └── scan3.las
'''
from typing import List, Dict, Tuple
from pathlib import Path

import open3d as o3d
import numpy as np

from processors.base_processor import BaseProcessor
from core.unified_point_cloud import UnifiedPointCloud


class LidarProcessor(BaseProcessor):
    """Process LiDAR files (LAS/LAZ) with multi-scan registration"""

    def __init__(self, config: Dict, icp_threshold: float = 0.02, max_icp_iterations: int = 50):
        """
        Initialize LiDAR processor
        
        Args:
            config: Configuration dictionary
            icp_threshold: Distance threshold for ICP in meters
            max_icp_iterations: Maximum ICP iterations
        """
        super().__init__(config)
        self.icp_threshold = icp_threshold
        self.max_icp_iterations = max_icp_iterations

    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        """
        Process LiDAR scans with multi-scan registration if needed
        
        Args:
            file_paths: List of LAS/LAZ file paths
            
        Returns:
            UnifiedPointCloud instance
        """
        print(f"Processing {len(file_paths)} LiDAR scan(s)")

        if not file_paths:
            raise ValueError("No LiDAR files provided")

        # Load all scans
        scans = [self._load_scan(str(path)) for path in file_paths]
        print(f"Loaded {len(scans)} scans successfully")

        # Preprocess scans (downsample, estimate normals)
        scans = [self._preprocess_scan(scan) for scan in scans]

        # Register multiple scans if needed
        if len(scans) > 1:
            print(f"Registering {len(scans)} scans using ICP...")
            scans, registration_info = self._register_scans(scans, file_paths)
        else:
            registration_info = [
                {
                    "source": str(file_paths[0]), "target": None, "fitness": 1.0, "rmse": 0.0
                    }
                    ]

        # Merge all registered scans
        unified_pcd = o3d.geometry.PointCloud()
        for scan in scans:
            unified_pcd += scan

        # Create UnifiedPointCloud with metadata
        upc = UnifiedPointCloud(unified_pcd)
        upc.add_metadata('data_type', 'lidar')
        upc.add_metadata('source_files', [str(p) for p in file_paths])
        upc.add_metadata('num_scans', len(scans))
        upc.add_metadata('registration_info', registration_info)
        upc.add_metadata('voxel_size', 0.01)  # Downsampling voxel size used
        self._add_coordinate_metadata(upc)

        upc.normalize(self.config)
        print(f"Processed {len(scans)} LiDAR scans -> {len(unified_pcd.points)} total points")
        return upc

    def _load_scan(self, file_path: str) -> o3d.geometry.PointCloud:
        """
        Load LAS/LAZ file into Open3D PointCloud
        
        Args:
            file_path: Path to LAS/LAZ file
            
        Returns:
            Open3D PointCloud
        """
        pcd = o3d.io.read_point_cloud(file_path)
        print(f"  Loaded {file_path}: {len(pcd.points)} points")
        return pcd

    def _preprocess_scan(
            self,
            pcd: o3d.geometry.PointCloud,
            voxel_size: float = 0.01
            ) -> o3d.geometry.PointCloud:
        """
        Preprocess scan: downsample and estimate normals
        
        Args:
            pcd: Input point cloud
            voxel_size: Voxel size for downsampling in meters
            
        Returns:
            Preprocessed point cloud
        """
        # Downsample
        pcd_down = pcd.voxel_down_sample(voxel_size=voxel_size)

        # Estimate normals for ICP
        pcd_down.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 2, max_nn=30)
        )

        return pcd_down

    def _register_scans(
            self,
            scans: List[o3d.geometry.PointCloud],
            file_paths: List[str]
            ) -> Tuple[List[o3d.geometry.PointCloud], List[Dict]]:
        """
        Register multiple scans using ICP
        All scans registered to first scan (reference frame)
        
        Args:
            scans: List of preprocessed point clouds
            file_paths: Original file paths for metadata
            
        Returns:
            Tuple of (registered_scans, registration_info)
        """
        reference_scan = scans[0]
        registered_scans = [reference_scan]
        registration_info = [
            {
                "source": str(file_paths[0]),
                "target": None,
                "fitness": 1.0,
                "rmse": 0.0,
                "is_reference": True
            }
        ]

        for i in range(1, len(scans)):
            source_scan = scans[i]

            # Perform ICP registration
            result = o3d.pipelines.registration.registration_icp(
                source=source_scan,
                target=reference_scan,
                max_correspondence_distance=self.icp_threshold,
                init=np.eye(4),
                criteria=o3d.pipelines.registration.ICPConvergenceCriteria(
                    max_iteration=self.max_icp_iterations
                )
            )

            # Transform source to target frame
            source_aligned = source_scan.transform(result.transformation)
            registered_scans.append(source_aligned)

            # Log registration info
            info = {
                "source": str(file_paths[i]),
                "target": str(file_paths[0]),
                "fitness": result.fitness,
                "rmse": result.inlier_rmse,
                "transformation": result.transformation.tolist(),
                "is_reference": False
            }
            registration_info.append(info)

            print(f"  Registered {Path(file_paths[i]).name} to reference:")
            print(f"    Fitness: {result.fitness:.6f}, RMSE: {result.inlier_rmse:.6f}")

        return registered_scans, registration_info

    def _validate_registration(
            self,
            result: o3d.pipelines.registration.RegistrationResult,
            threshold: float = 0.5
            ) -> bool:
        """
        Validate ICP registration result
        
        Args:
            result: ICP result
            threshold: Fitness threshold (0-1, where 1 is perfect)
            
        Returns:
            True if registration is good enough
        """
        return result.fitness > threshold
