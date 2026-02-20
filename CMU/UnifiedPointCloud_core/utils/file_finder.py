# file_finder.py
'''Utility to find files for different data types in the World directory.'''

from pathlib import Path
from typing import List, Dict


def find_world_files(world_dir: str, data_types: List[str]) -> Dict[str, List[str]]:
    """
    Find all files for specified data types in World directory
    
    Args:
        world_dir: Path to World/ directory passed by main()
        data_types: List of data types to find files for
                   Options: ["ros2bag", "mesh", "point_cloud", "rgbd", "lidar"]
    
    Returns:
        Dict mapping data type to list of full file paths
        Example: {
            "mesh": ["/path/to/World/mesh/walls/mesh00.obj", "/path/to/World/mesh/floor/floor.obj"],
            "lidar": ["/path/to/World/lidar/scan1.las", "/path/to/World/lidar/scan2.las"]
        }
    """
    world_dir = Path(world_dir)

    if not world_dir.exists():
        raise FileNotFoundError(f"World directory not found at {world_dir}")

    files_by_type = {}

    for data_type in data_types:
        if data_type == "ros2bag":
            files = _find_rosbag_files(world_dir)

        elif data_type == "mesh":
            files = _find_mesh_files(world_dir)

        elif data_type == "point_cloud":
            files = _find_point_cloud_files(world_dir)

        elif data_type == "rgbd":
            files = _find_rgbd_files(world_dir)

        elif data_type == "lidar":
            files = _find_lidar_files(world_dir)

        else:
            print(f"Warning: Unknown data type '{data_type}' - skipping")
            files = []

        files_by_type[data_type] = files

        if files:
            print(f"Found {len(files)} {data_type} file(s)")
        else:
            print(f"No {data_type} files found")

    return files_by_type

def _find_ros2bag_files(world_dir: Path) -> List[str]:
    """
    Find ROS2 bag files
    
    Expected structure:
        World/ROS2/data.bag
    """
    ros_dir = world_dir / "ROS2"

    if not ros_dir.exists():
        return []

    files = sorted([str(f) for f in ros_dir.glob("*.bag")])
    return files

def _find_mesh_files(world_dir: Path) -> List[str]:
    """
    Find mesh files (OBJ, STL, GLTF, GLB)
    
    Expected structure:
        World/mesh/
        ├── walls/
        │   ├── mesh00.obj
        │   └── mesh01.obj
        ├── floor/
        │   └── mesh00.obj
        ├── ceiling/
        │   └── mesh00.obj
        └── platform/
            └── mesh00.obj
    
    Also supports flat structure:
        World/mesh/
        ├── mesh00.obj
        ├── mesh01.stl
        └── mesh02.gltf
    """
    mesh_dir = world_dir / "mesh"

    if not mesh_dir.exists():
        return []

    # Search recursively for mesh files in mesh/ directory
    extensions = ["*.obj", "*.stl", "*.gltf", "*.glb"]
    files = []

    for ext in extensions:
        files.extend(mesh_dir.glob(f"**/{ext}"))

    files = sorted([str(f) for f in files])
    return files

# def _find_point_cloud_files(world_dir: Path) -> List[str]:
#     """
#     Find point cloud files (PLY, PCD, XYZ, LAS)
    
#     Expected structure:
#         World/point_clouds/
#         ├── scan1.ply
#         ├── scan2.pcd
#         ├── scan3.xyz
#         └── scan4.las
#     """
#     point_clouds_dir = world_dir / "point_clouds"

#     if not point_clouds_dir.exists():
#         return []

#     # Search for point cloud files
#     extensions = ["*.ply", "*.pcd", "*.xyz", "*.las"]
#     files = []

#     for ext in extensions:
#         files.extend(point_clouds_dir.glob(ext))

#     files = sorted([str(f) for f in files])
#     return files

def _find_point_cloud_files(world_dir: Path) -> List[str]:
    """
    Find point cloud files (PLY, PCD, XYZ, LAS)

    Recursively searches entire World directory.
    Works for nested datasets like S3DIS.
    """

    extensions = ["*.ply", "*.pcd", "*.xyz", "*.las"]
    files = []

    for ext in extensions:
        files.extend(world_dir.rglob(ext))   # 🔥 recursive search

    # Optional: ignore S3DIS annotation pieces
    files = [f for f in files if "Annotations" not in f.parts]

    return sorted(str(f) for f in files)

def _find_rgbd_files(world_dir: Path) -> List[str]:
    """
    Find RGB-D image files
    
    Expected structure:
        World/
        ├── intrinsics.txt  (required for processing)
        ├── rgb/
        │   ├── 000000.png
        │   ├── 000001.png
        │   └── 000002.png
        └── depth/
            ├── 000000.png
            ├── 000001.png
            └── 000002.png
    
    Returns:
        List of all RGB and depth files (mixed, processor will separate)
    """
    rgb_dir = world_dir / "rgb"
    depth_dir = world_dir / "depth"

    files = []

    # Collect RGB files
    if rgb_dir.exists():
        extensions = ["*.png", "*.tiff", "*.tif", "*.jpg", "*.jpeg"]
        for ext in extensions:
            files.extend(rgb_dir.glob(ext))

    # Collect depth files
    if depth_dir.exists():
        extensions = ["*.png", "*.tiff", "*.tif", "*.exr"]
        for ext in extensions:
            files.extend(depth_dir.glob(ext))

    files = sorted([str(f) for f in files])
    return files

def _find_lidar_files(world_dir: Path) -> List[str]:
    """
    Find LiDAR files (LAS, LAZ)
    
    Expected structure:
        World/lidar/
        ├── scan1.las
        ├── scan2.las
        └── scan3.las
    """
    lidar_dir = world_dir / "lidar"

    if not lidar_dir.exists():
        return []

    # Search for LiDAR files
    extensions = ["*.las", "*.laz"]
    files = []

    for ext in extensions:
        files.extend(lidar_dir.glob(ext))

    files = sorted([str(f) for f in files])
    return files
