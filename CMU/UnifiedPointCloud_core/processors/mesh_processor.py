# mesh_processor.py
'''Processing Mesh Data (OBJ, STL, GLTF).
   Expected File Structure:
    World/
  ├── mesh/
  │   ├── walls/
  |   |   ├── mesh00.obj
  |   |   ├── mesh01.obj
  |   |   └── mesh02.obj
  │   ├── floor/
  |   |   ├── mesh00.obj
  │   ├── ceiling/
  |   |   ├── mesh00.obj
  │   └── platform/
  |       ├── mesh00.obj
  
  OR flat structure:
  
    World/
  ├── mesh/
  |   ├── mesh00.obj
  |   ├── mesh01.stl
  |   └── mesh02.gltf
'''


from pathlib import Path
from typing import List

import open3d as o3d

from processors.base_processor import BaseProcessor
from core.unified_point_cloud import UnifiedPointCloud
from utils.mesh_merger import merge_meshes_per_subfolder


class MeshProcessor(BaseProcessor):
    """Process mesh files (OBJ, STL, GLTF) with auto-detection of subfolder structure"""

    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        """Convert meshes to unified point cloud"""
        print(f"Processing {len(file_paths)} mesh files")

        # Detect if using subfolder or flat structure
        has_subfolders = self._detect_subfolder_structure(file_paths)

        if has_subfolders:
            print("Detected subfolder structure - auto-merging mesh files per subfolder...")
            # Get world directory from first file path
            first_file = Path(file_paths[0])
            world_dir = first_file.parents[2]  # Go up from mesh/subfolder/file.obj to World/

            # Use merger to combine files per subfolder before conversion
            merged_files_dict = merge_meshes_per_subfolder(world_dir, merge_output=True)

            # Flatten dict values to single list
            merged_file_paths = []
            for subfolder_name in sorted(merged_files_dict.keys()):
                merged_file_paths.extend(merged_files_dict[subfolder_name])

            file_paths = merged_file_paths
            print(f"Using {len(file_paths)} merged mesh file(s)")

        # Convert meshes to point clouds
        unified_pcd = o3d.geometry.PointCloud()

        for file_path in file_paths:
            try:
                mesh = o3d.io.read_triangle_mesh(file_path)
                pcd = o3d.geometry.PointCloud() # Changed this line to preserve point resolution.
                pcd.points = o3d.utility.Vector3dVector(mesh.vertices) # Changed with above line.
                unified_pcd += pcd
                print(f"  Processed {Path(file_path).name}: {len(pcd.points)} points")
            except FileNotFoundError:
                print(f"  Error: File not found - {file_path}")
                continue
            except ValueError as e:
                print(f"  Error: Invalid mesh file format - {Path(file_path).name}: {e}")
                continue
            except (AttributeError, RuntimeError) as e:
                print(f"  Error: Failed to read mesh vertices - {Path(file_path).name}: {e}")
                continue

        # Create UnifiedPointCloud with metadata
        upc = UnifiedPointCloud(unified_pcd)
        upc.add_metadata('data_type', 'mesh')
        upc.add_metadata('source_files', file_paths)
        upc.add_metadata('mesh_structure', 'subfolder' if has_subfolders else 'flat')
        self._add_coordinate_metadata(upc)

        upc.normalize(self.config)
        return upc

    def _detect_subfolder_structure(self, file_paths: List[str]) -> bool:
        """
        Detect if mesh files are organized in subfolders
        (vs. all files directly in World/mesh/)
        
        Args:
            file_paths: List of mesh file paths
            
        Returns:
            True if any files are in subfolders, False if all are in flat structure
        """
        if not file_paths:
            return False

        # Get depth of first file relative to mesh/ directory
        first_file = Path(file_paths[0])

        # Check if file is at least 2 levels deep: mesh/subfolder/file.obj
        relative_parts = first_file.parts
        mesh_index = None

        for i, part in enumerate(relative_parts):
            if part == "mesh":
                mesh_index = i
                break

        if mesh_index is None:
            return False

        # If there are parts after mesh/, check if any file is 2+ levels deep
        for file_path in file_paths:
            path_obj = Path(file_path)
            parts = path_obj.parts

            try:
                idx = list(parts).index("mesh")
                # Check if there's at least one subfolder between mesh/ and the file
                if len(parts) > idx + 2:  # mesh/subfolder/file.obj
                    return True
            except ValueError:
                continue

        return False
