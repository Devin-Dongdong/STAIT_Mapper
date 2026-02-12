# rgbd_processor.py
'''Processing RGB-D Data (PNG/TIFF + depth).
-------------------------------
EXPECTED FILE STRUCTURE:
-------------------------------
World/
├── intrinsics.txt
├── rgb/
│   ├── 000000.png
│   ├── 000001.png
│   └── 000002.png
└── depth/
    ├── 000000.png
    ├── 000001.png
    └── 000002.png
-------------------------------
END OF EXPECTED FILE STRUCTURE
-------------------------------
'''

import open3d as o3d
import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional
from pathlib import Path
from processors.base_processor import BaseProcessor
from core.unified_point_cloud import UnifiedPointCloud


class RGBDProcessor(BaseProcessor):
    """Process RGB-D data (color + depth images)"""
    
    def __init__(self, config: Dict, intrinsics_path: str = "World/intrinsics.txt", rgb_dir: str = "rgb", depth_dir: str = "depth"):
        """
        Initialize RGBD processor
        
        Args:
            config: Configuration dictionary
            intrinsics_path: Path to intrinsics.txt file
            rgb_dir: Name of RGB subdirectory
            depth_dir: Name of depth subdirectory
        """
        super().__init__(config)
        self.rgb_dir = rgb_dir
        self.depth_dir = depth_dir
        
        # Load camera intrinsics from file
        self.intrinsics = self._load_intrinsics(intrinsics_path)
    
    def _load_intrinsics(self, intrinsics_path: str) -> Dict[str, float]:
        """Load camera intrinsics from JSON, YAML, or HoloLens 2 format"""
        intrinsics_file = Path(intrinsics_path)
        
        if not intrinsics_file.exists():
            raise FileNotFoundError(f"Intrinsics file not found: {intrinsics_path}")
        
        # Try JSON first
        if intrinsics_file.suffix.lower() == '.json':
            return self._parse_json_intrinsics(intrinsics_file)
        
        # Try YAML
        elif intrinsics_file.suffix.lower() in ['.yaml', '.yml']:
            return self._parse_yaml_intrinsics(intrinsics_file)
        
        # Fall back to text format (handles simple text, matrix, and HoloLens)
        else:
            return self._parse_text_intrinsics(intrinsics_file)

    def _parse_text_intrinsics(self, intrinsics_file: Path) -> Dict[str, float]:
        """Parse from simple text, matrix, or HoloLens 2 format"""
        with open(intrinsics_file, 'r') as f:
            lines = f.readlines()
        
        intrinsics = {}
        
        # Try simple key-value format first
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            if ':' in line:
                key, value = line.split(':')
                key = key.strip().lower()
                try:
                    value = float(value.strip())
                    if key in ['fx', 'fy', 'cx', 'cy', 'width', 'height']:
                        intrinsics[key] = value
                except ValueError:
                    continue
        
        # If found key-value pairs, return
        if intrinsics:
            return self._validate_intrinsics(intrinsics)
        
        # Try 3x3 matrix format
        intrinsics = self._parse_intrinsics_matrix(lines)
        if intrinsics:
            return self._validate_intrinsics(intrinsics)
        
        # Try HoloLens 2 format (tab-separated, flattened matrix per frame)
        intrinsics = self._parse_hololens_intrinsics(lines)
        if intrinsics:
            return self._validate_intrinsics(intrinsics)
        
        raise ValueError(f"Could not parse intrinsics from {intrinsics_file}")

    def _parse_hololens_intrinsics(self, lines: List[str]) -> Dict[str, float]:
        """
        Parse HoloLens 2 format (tab/space-separated per-frame)
        Format: timestamp fx 0 cx 0 fy cy 0 0 1 [...] width height
        Uses first frame's intrinsics
        """
        intrinsics = {}
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            values = line.split()
            if len(values) >= 11:  # At minimum: timestamp + 3x3 matrix + width + height
                try:
                    # Extract from flattened 3x3 matrix (indices 1-9)
                    # Matrix: fx  0  cx
                    #         0  fy  cy
                    #         0   0   1
                    intrinsics['fx'] = float(values[1])
                    intrinsics['cx'] = float(values[3])
                    intrinsics['fy'] = float(values[5])
                    intrinsics['cy'] = float(values[6])
                    intrinsics['width'] = int(float(values[-2]))
                    intrinsics['height'] = int(float(values[-1]))
                    
                    print(f"Parsed HoloLens 2 format intrinsics from first frame")
                    return intrinsics
                except (ValueError, IndexError):
                    continue
        
        return {}

    def _validate_intrinsics(self, intrinsics: Dict[str, float]) -> Dict[str, float]:
        """Validate intrinsics have required keys"""
        required_keys = ['fx', 'fy', 'cx', 'cy']
        if not all(key in intrinsics for key in required_keys):
            missing = [k for k in required_keys if k not in intrinsics]
            raise ValueError(f"Missing intrinsics: {missing}")
        
        print(f"Loaded camera intrinsics")
        print(f"  fx={intrinsics['fx']}, fy={intrinsics['fy']}, cx={intrinsics['cx']}, cy={intrinsics['cy']}")
        if 'width' in intrinsics and 'height' in intrinsics:
            print(f"  resolution: {int(intrinsics['width'])}x{int(intrinsics['height'])}")
        
        return intrinsics
    
    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        """
        Convert RGB-D image pairs to unified point cloud
        
        Args:
            file_paths: List of file paths to process
            
        Returns:
            UnifiedPointCloud instance
        """
        print(f"Processing RGB-D data from {len(file_paths)} files")
        
        # Separate RGB and depth files
        rgb_files, depth_files = self._separate_rgb_depth_files(file_paths)
        
        # Match RGB and depth files by name
        matched_pairs = self._match_rgb_depth_pairs(rgb_files, depth_files)
        print(f"Matched {len(matched_pairs)} RGB-D pairs")
        
        if not matched_pairs:
            raise ValueError("No RGB-D pairs found. Check file names and structure.")
        
        # Convert to point cloud
        unified_pcd = o3d.geometry.PointCloud()
        pair_info = []
        
        for rgb_path, depth_path in matched_pairs:
            try:
                pcd = self._convert_rgbd_to_pointcloud(rgb_path, depth_path)
                unified_pcd += pcd
                pair_info.append({
                    'rgb': str(rgb_path),
                    'depth': str(depth_path),
                    'points': len(pcd.points)
                })
            except Exception as e:
                print(f"Error processing {rgb_path} and {depth_path}: {e}")
                continue
        
        # Create UnifiedPointCloud with metadata
        upc = UnifiedPointCloud(unified_pcd)
        upc.add_metadata('data_type', 'rgbd')
        upc.add_metadata('rgb_depth_pairs', pair_info)
        upc.add_metadata('num_pairs', len(pair_info))
        upc.add_metadata('camera_intrinsics', self.intrinsics)
        self._add_coordinate_metadata(upc)
        
        print(f"Processed {len(pair_info)} RGB-D pairs -> {len(unified_pcd.points)} total points")
        return upc
    
    def _separate_rgb_depth_files(self, file_paths: List[str]) -> Tuple[List[Path], List[Path]]:
        """Separate RGB and depth files from mixed path list"""
        rgb_files = []
        depth_files = []
        
        for path in file_paths:
            path_obj = Path(path)
            parent_dir = path_obj.parent.name.lower()
            
            if parent_dir == self.rgb_dir.lower() or 'rgb' in parent_dir:
                rgb_files.append(path_obj)
            elif parent_dir == self.depth_dir.lower() or 'depth' in parent_dir:
                depth_files.append(path_obj)
        
        return sorted(rgb_files), sorted(depth_files)
    
    def _match_rgb_depth_pairs(self, rgb_files: List[Path], depth_files: List[Path]) -> List[Tuple[Path, Path]]:
        """Match RGB and depth files by name"""
        pairs = []
        
        for rgb_file in rgb_files:
            rgb_stem = rgb_file.stem
            
            for depth_file in depth_files:
                depth_stem = depth_file.stem
                
                rgb_id = self._extract_id(rgb_stem)
                depth_id = self._extract_id(depth_stem)
                
                if rgb_id and depth_id and rgb_id == depth_id:
                    pairs.append((rgb_file, depth_file))
                    break
        
        return pairs
    
    def _extract_id(self, filename: str) -> Optional[str]:
        """Extract numeric ID from filename"""
        import re
        match = re.search(r'(\d+)$', filename)
        return match.group(1) if match else None
    
    def _convert_rgbd_to_pointcloud(self, rgb_path: Path, depth_path: Path) -> o3d.geometry.PointCloud:
        """Convert RGB-D image pair to point cloud"""
        # Read RGB image
        rgb_image = cv2.imread(str(rgb_path))
        rgb_image = cv2.cvtColor(rgb_image, cv2.COLOR_BGR2RGB)
        
        # Read depth image
        depth_image = cv2.imread(str(depth_path), cv2.IMREAD_ANYDEPTH)
        
        # Create Open3D RGB-D image
        o3d_rgb = o3d.geometry.Image(rgb_image)
        o3d_depth = o3d.geometry.Image(depth_image.astype(np.uint16))
        
        rgbd_image = o3d.geometry.RGBDImage.create_from_color_and_depth(
            o3d_rgb, 
            o3d_depth,
            depth_scale=1000.0,
            depth_trunc=5.0
        )
        
        # Create camera intrinsics
        intrinsics = o3d.camera.PinholeCameraIntrinsic(
            width=rgb_image.shape[1],
            height=rgb_image.shape[0],
            fx=self.intrinsics['fx'],
            fy=self.intrinsics['fy'],
            cx=self.intrinsics['cx'],
            cy=self.intrinsics['cy']
        )
        
        # Create point cloud
        pcd = o3d.geometry.PointCloud.create_from_rgbd_image(rgbd_image, intrinsics)
        
        # Add color to point cloud
        pcd.colors = o3d.utility.Vector3dDouble(np.asarray(o3d_rgb) / 255.0)
        
        return pcd