# UnifiedPointCloud-core

UnifiedPointCloud-core is a Python pipeline that ingests multiple 3D data formats (meshes, point clouds, RGB-D, LiDAR, ROS2 bags), converts them into Open3D point clouds, and merges them into a single unified point cloud with metadata. The pipeline is driven by a JSON config file and a World/ directory layout.

## Quick start

1) Install dependencies

```bash
pip install -r [requirements.txt](http://_vscodecontentref_/0)
```
2) Create the expected folder structure (see World/ layout below)
3) Configure config.json (data types, coordinate system, outputs)
4) Run the pipeline

```bash
python [main.py](http://_vscodecontentref_/1)
```
Outputs are written to UnifiedPointCloud-core/output/

# Project Layout
```bash
UnifiedPointCloud-core/
├── [config.json](http://_vscodecontentref_/2)
├── [main.py](http://_vscodecontentref_/3)
├── core/
│   ├── [unified_point_cloud.py](http://_vscodecontentref_/4)
│   ├── [world.py](http://_vscodecontentref_/5)
│   └── [dispatcher.py](http://_vscodecontentref_/6)
├── processors/
│   ├── [base_processor.py](http://_vscodecontentref_/7)
│   ├── [mesh_processor.py](http://_vscodecontentref_/8)
│   ├── [point_cloud_processor.py](http://_vscodecontentref_/9)
│   ├── [rgbd_processor.py](http://_vscodecontentref_/10)
│   ├── [lidar_processor.py](http://_vscodecontentref_/11)
│   └── [ros2bag_processor.py](http://_vscodecontentref_/12)
├── utils/
│   ├── [config_loader.py](http://_vscodecontentref_/13)
│   ├── [file_finder.py](http://_vscodecontentref_/14)
│   └── [mesh_merger.py](http://_vscodecontentref_/15)
├── [requirements.txt](http://_vscodecontentref_/16)
└── output/
World/
```
# Pipeline flow

1) main.py loads the config.json
2) utils.file_finder finds input files under World/ for each selected data type
3) core.dispatcher routes each data type to a processor
4) Each processor returns a UnifiedPointCloud instance with metadata
5) core.world stores per-type point clouds and merges them into one
6) UnifiedPointCloud exports outputs (PLY implemented; glTF/GLB placeholders)

# Configuration (config.json)

## Required fields and behavior:
```bash
{
  "data_type": {
    "_options": ["ros2bag", "mesh", "point_cloud", "rgbd", "lidar"],
    "selected": ["mesh"]
  },
  "coordinate_system": {
    "_options": ["+X", "-X", "+Y", "-Y", "+Z", "-Z"],
    "forward": "+X",
    "up": "+Y",
    "left": "+Z"
  },
  "units": {
    "_options": ["mm", "cm", "m", "km", "in", "ft"],
    "selected": "cm"
  },
  "desired_output": {
    "_options": ["point_cloud", "labeled_point_cloud", "glTF", "glb"],
    "selected": ["point_cloud"]
  }
}
```
### Notes:
1) data_type.selected must be a list of strings,
2) desired_output.selected must be a list of strings,
3) coordinate_system.forward must be a string matching one of the coordinate_system._options.
4) coordinate_system.up must be a string matching one of the coordinate_system._options.
5) coordinate_system.left must be a string matching one of the coordinate_system._options.
6) units.selected must be a string matching one of the units._options.
7) STAIT standard coordinate system is "forward": "+X", "up": "+Z", "left": "+Y".
8) STAIT standard unit of measurement is "cm". (subject to change as development continues)


# World/ directory inputs

The pipeline expects a sibling World/ directory to UnifiedPointCloud-core/.

## ROS2BAG input

Supported: ROS2 bag directory with sensor_msgs/PointCloud2 topics

### Subfolder layout:
```bash
    World/
  ├── ROS2/
  │   ├── session_01/   (directory with metadata.yaml + *.db3)
  │   └── session_02/
```
### Note:
1) Timestamps must be synchronized across topics
2) Must be already spatially registered if multi-sensor

## Mesh input

Supported: OBJ, STL, glTF, GLB

### Flat layout:
```bash
World/
└── mesh/
    ├── mesh00.obj
    ├── mesh01.stl
    └── mesh02.gltf
```

### Subfolder layout (auto-merged per subfolder):
```bash
World/
└── mesh/
    ├── walls/
    │   ├── mesh00.obj
    │   └── mesh01.obj
    └── floor/
        └── mesh00.obj
```
### Note:
1) When subfolders are present, utils.mesh_merger merges each subfolder into a single mesh file before conversion.

## Point cloud input

Supported: PLY, PCD, XYZ, LAS

### Flat layout:
```bash
World/
└── point_clouds/
    ├── scan1.ply
    ├── scan2.pcd
    ├── scan3.xyz
    └── scan4.las
```

## RGB-D input

Supported image formats: PNG, TIFF, JPG/JPEG (RGB); PNG, TIFF, EXR (depth)
Supported intrinsics formats: TXT

### Subfolder layout:
```bash
World/
├── intrinsics.txt
├── rgb/
│   ├── 000000.png
│   └── 000001.png
└── depth/
    ├── 000000.png
    └── 000001.png
```
### Note:
intrinsics.txt supports:
1) Simple key-value pairs (fx, fy, cx, cy, optional width/height)
2) HoloLens 2 flattened matrix rows

## LiDAR input

Supported: LAS, LAZ

### Flat layout:
```bash
World/
└── ROS2/
    ├── session_01/
    └── session_02/
```

# Core modules

## core.unified_point_cloud

Represents a point cloud plus metadata

### Key methods:
1) add_metadata(key, value)
2) export_ply(output_path)
3) export_gltf(output_path) (placeholder)
4) export_glb(output_path) (placeholder)

## core.world

Container for multiple UnifiedPointCloud instances.

### Key methods:
1) add_point_cloud(key, upc)
2) merge_all() -> UnifiedPointCloud
3) export_all(output_dir, output_format)
4) get_total_points()

### Note:
merge_all adds metadata:
1) merged_from
2) num_sources
3) world_name
4) total_points

## core.dispatcher

Routes data types to their processors based on config["data_type"]["selected"].

# Processors

All processors inherit from BaseProcessor and return UnifiedPointCloud objects with metadata.

## processors.mesh_processor

### Input: list of mesh file paths

### Behavior:
1) Detects flat vs subfolder structure.
2) Uses utils.mesh_merger to merge meshes per subfolder when subfolders exist.
3) Reads each mesh and converts mesh vertices to point cloud points.

### Metadata:
1) data_type: mesh
2) source_files
3) mesh_structure: flat or subfolder
4) coordinate_system (from config)

## processors.point_cloud_processor

### Input: list of point cloud file paths

### Behavior:
1) Reads and merges all point clouds into one.

### Metadata:
1) data_type: point_cloud
2) source_files
3) coordinate_system (from config)

## processors.rgbd_processor

### Input: list of RGB and depth image paths

### Behavior:
1) Matches RGB and depth files by numeric suffix.
2) Converts each RGB-D pair to a point cloud using intrinsics.
3) Merges all pairs.

### Metadata:
1) data_type:rgbd
2) rgb_depth_pairs
3) num_pairs
4) camera_intrinsics
5) coordinate_system (from config)

## processor.lidar_processor

### Input: list of LAS/LAZ paths

### Behavior:
1) Loads scans, downsamples for ICP, registers to first scan (if multiple).
2) Merges registered scans.

### Metadata:
1) data_type: lidar
2) source_files
3) num_scans
4) registration_info
5) voxel_size
6) coordinate_system (from config)

## processors.ros2bag_processor

### Input: list of ROS2 bag paths or directories

### Behavior:
1) Samples PointCloud2 topics to estimate point density for triggering downsampling.
2) Reads PointCloud2 topics, downsamples if triggered, and aggregates point data.
3) Builds a point cloud with optional RGB colors.

### Metadata:
1) data_type: ros2bag
2) source_files
3) topics
4) num_messages
5) num_bags
6) coordinate_system (from config)

# Utils

## utils.file_finder

Finds input files under World/ for each data type. Returns a dict keyed by data type, with lists of file paths.

## utils.mesh_merger

Merges mesh files per subfolder using trimesh. When merge_output is true, writes a merged OBJ in each subfolder and returns those paths.

## utils.config_loader

Loads config.json, validates list fields, and returns the config dict.

# Inputs and outputs

## Inputs
1) World/ directory with one or more supported data types.
2) config.json specifying data types and outputs.

## Outputs
1) UnifiedPointCloud-core/output/unified_pointcloud.ply (point_cloud)
2) UnifiedPointCloud-core/output/labeled_pointcloud.ply (labeled_point_cloud) (placeholder)
3) UnifiedPointCloud-core/output/unified_mesh.gltf (placeholder)
4) UnifiedPointCloud-core/output/unified_mesh.glb (placeholder)

# Dependencies

See requirements.txt for pinned versions. Core dependencies:
1) open3d
2) trimesh
3) opencv-python
4) numpy

ROS2 packages are optional and only needed for ros2bag processing.

# Known limitations and TODOs
1) glTF and GLB export functions are placeholders.
2) preserve_timeseries development planned but not implemented.
3) RGB-D intrinsics only support text or HoloLens 2 formats.
4) [X] Split export functionality from UnifiedPointCloud class into a util.
5) [X] Develop Geometry Normalization module to convert coordinate systems and scale units.
6) Verify UnifiedPointCloud has an output that is directly compatible with open3d.ml input interface.
7) Thoroughly explain module expected outputs at each stage in documentation.
8) "Point Cloud Annotation Pipeline"
9) Add "User Story" to show how a user would interact with the pipeline and what they would expect to get out of it.
10) [/X/] Add LabeledPointCloud(UnifiedPointCloud) class with .split_by_label() method.