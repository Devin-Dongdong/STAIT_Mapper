# UnifiedPointCloud-core

UnifiedPointCloud-core is a Python pipeline that ingests multiple 3D data formats (meshes, point clouds, RGB-D, LiDAR, ROS2 bags), converts them into Open3D point clouds, and merges them into a single unified point cloud with metadata. The pipeline is driven by a JSON config file and a specific data directory layout.

## Quick start

1) Install dependencies

```bash
pip install -r [requirements.txt](http://_vscodecontentref_/0)
```
2) Create the expected folder structure for the dataset (see world_directory.path expected directory inputs below)
3) Configure config.json (Minimum: path to dataset, data types, coordinate system, units, desired outputs. Advanced: Memory check strict mode and safety buffer size.)
4) Run the main.py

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
```
# Pipeline flow

1) main.py calls utils.config_loader to load the config.json
  a) If world_directory.path is empty or None, main.py prompts the user for an absolute path to the dataset.
  b) If world_directory.path (or any part of config.json) is invalid, main.py exits the program.
2) main.py calls utils.memory_checker to verify the system has enough memory to process the dataset.
  a) If the system has insufficient memory and config.json memory_check.strict_mode is True, main.py exits the program.
  b) If the system has insufficient memory and config.json memory_check.strict_mode is False, main.py warns and continues.
3) main.py passes the world_directory path to utils.file_finder to find the dataset files based on required folder layout(s) per data type.
  a) If the folder layout is not as expected, utls.file_finder will not find any files and main.py will exit the program.
  b) If the folder layout is as expected but the data type of the files within does not match config.json data_type.selected, main.py will exit the program.
4) main.py creates an empty World class object and calls core.dispatcher to route each data type to its processor.
5) Each processor returns a UnifiedPointCloud(UPC) object containing an open3d.geometry.PointCloud object and metadata in key:value pairs.
6) main.py adds each returned UPC to the World class object.

# Configuration (config.json)

## Required fields and behavior:
```bash
{
  "world_directory": {
    "_description": "Path to the directory containing the world data files (dataset).",
    "_default": "../World/",
    "path": 
  },
  "data_type": {
    "_description": "Types of data to process from the world directory. Selected must be a list of one or more strings matching _options.",
    "_options": ["ros2bag", "mesh", "point_cloud", "rgbd", "lidar"],
    "selected": ["point_cloud"]
  },
  "coordinate_system": {
      "_description": "Source coordinate system used to generate the world data files (dataset). Forward, up, and left must each be a string matching one of the _options.",
    "_options": ["+X", "-X", "+Y", "-Y", "+Z", "-Z"],
    "forward": "+X",
    "up": "+Z",
    "left": "+Y"
  },
  "units": {
    "_description": "Source units of measurement used in the world data files (dataset). Selected must be a string matching one of the _options.",
    "_options": ["mm", "cm", "m", "km", "in", "ft"],
    "selected": "cm"
  },
  "desired_output": {
    "_description": "Desired output formats to export. Selected must be a list of one or more strings matching _options.",
    "_options": ["point_cloud", "labeled_point_cloud", "gltf", "glb"],
    "selected": ["gltf"]
  },
  "memory_check": {
    "_description": "Settings for memory checks before processing. Strict_mode:true force quits if memory is insufficient.",
    "strict_mode": true,
    "safety_buffer_gb": 2.0
  }
}
```
### Notes:
1) world_directory.path must be a string or empty.
2) data_type.selected must be a list of strings.
3) coordinate_system.forward must be a string matching one of the coordinate_system._options.
4) coordinate_system.up must be a string matching one of the coordinate_system._options.
5) coordinate_system.left must be a string matching one of the coordinate_system._options.
6) units.selected must be a string matching one of the units._options.
7) desired_output.selected must be a list of strings.
8) memory_check.strict_mode must be a bool.
9) memory_check.safety_buffer_gb must be a float.

# world_directory.path/ expected directory inputs

If world_directory.path is empty in config.json, the pipeline will prompt the user for an absolute path to the dataset.
If the user enters nothing, the program will attempt to use ../World/ as a default.

## ROS2BAG input

Supported: ROS2 bag directory with sensor_msgs/PointCloud2 topics

### Subfolder layout:
```bash
world_directory/
└── ROS2/
    ├── session_01/   (directory with metadata.yaml + *.db3)
    └── session_02/
```
### Note:
1) Timestamps must be synchronized across topics
2) Must be already spatially registered if multi-sensor

## Mesh input

Supported: OBJ, STL, glTF, GLB

### Flat layout:
```bash
world_directory.path/
└── mesh/
    ├── mesh00.obj
    ├── mesh01.stl
    └── mesh02.gltf
```

### Subfolder layout (auto-merged per subfolder):
```bash
world_directory.path/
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
world_directory.path/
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
world_directory.path/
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
world_directory.path/
└── ROS2/
    ├── session_01/
    └── session_02/
```

# Core modules

## core.unified_point_cloud

A UnifiedPointCLoud (UPC) class object Contains a single open3d.geometry.PointCloud and metadata.

### Key attributes/properties:
1) self.pcd
2) self.metadata

### Key methods:
1) add_metadata(self, key: str, value: Any)
2) normalize(elf, config: Dict) [This is a wrapper method that calls utils.normalize.transform_to_stait which rotates and scales the point cloud, as necessary.]

## core.labeled_point_cloud

Once a UPC instance is passed to and processed by the pre-trained model for labeling, a LabeledPointCloud (LPC) instance is created.
The LPC instance contains a single open3d.geometry.PointCloud and metadata inherited from its past UPC instance.
The LPC also contains per-point labels as a NumPy array and per-point confidence scores as either a 1D (N,) or 2D (N, num_classes) NumPy array.

### Key attributes/properties:
1) self.upc
2) self.labels
3) self.scores
4) self.label_names
5) self.upc.pcd
6) self.upc.metadata

### Key methods:
1) from_ml_inference(cls, upc: UnifiedPointCloud, inference_results: Dict, label_names: Optional[Dict[int, str]] = None) [Creates a LPC from the input UPC and output from ML.]
2) extract_label(self, label: int) -> 'LabeledPointCloud' [Allows using a single label to extract a LPC instance representing a labeled object.]
3) split_by_label(self) -> list [Splits the LPC into an LPC instance for each label in the per-point labels NumPy array.]
4) get_label_statistics(self) -> Dict[str, int] [Returns label statistics in the form of "name": count]
5) filter_by_confidence(self, threshold: float) -> 'LabeledPointCloud' [Allows removal of low-confidence predictions]
6) get_confidence_per_point(self) -> np.ndarray [Returns a NumPy ndarray of per-point confidence scores.]
7) colorize_by_labels(self, colormap: Optional[Dict[int, np.ndarray]] = None) [Applies colors based on labels.]

## core.world

Container for multiple UPC and/or LPC instances. Can be given metadata.

### Key attributes/properties
1) self.name
2) self.unified_point_clouds
3) self.labeled_point_clouds
4) self.metadata

### Key methods:
1) add_point_cloud(self, key: str, upc: UnifiedPointCloud) -> None
2) get_point_cloud(self, key: str) -> Optional[UnifiedPointCloud]
3) list_point_clouds(self) -> List[str]
4) remove_point_cloud(self, key: str) -> bool
5) add_labeled(self, key: str, lpc: LabeledPointCloud) -> None
6) get_labeled(self, key: str) -> Optional[LabeledPointCloud]
7) get(self, key: str) -> Optional[Union[UnifiedPointCloud, LabeledPointCloud]]
8) list_all(self) -> Dict[str, List[str]]
9) get_total_points(self) -> int
10) get_metadata(self) -> Dict

### Note:
1) Plan to add merge_labeled_point_clouds method to allow split LPCs to be merged back into a single LPC (recreate the LPC output from ML).
2) Plan to add merge_all method to allow merging all UPC or all LPC into a single point cloud.
3) TODO: implement strict memory use by preventing having multiple copies of point clouds in memory at any given time. Such as:
  a) Delete UPC after ML processing and LPC creation.
  b) Delete LPC after splitting.
  c) Delete split LPCs after re-merging.
  d) Delete UPCs or LPCs after merging.

## core.dispatcher

Routes data types to their processors based on config["data_type"]["selected"].

### Key attributes/properties:
None

### Key methods:
1) dispatch(cls, file_paths: List[str], config: Dict[str, Any]) -> UnifiedPointCloud

# Processors

All processors inherit from BaseProcessor and return UnifiedPointCloud objects with metadata.

## processors.base_processor

### Key attributes/properties:
1) self.config

### Key methods:
1) abstract: process(self, file_paths: List[str]) -> UnifiedPointCloud

## processors.mesh_processor

### Input: list of mesh file paths

### Key methods:
1) process(self, file_paths: List[str]) -> UnifiedPointCloud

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

### Key methods:
1) process(self, file_paths: List[str]) -> UnifiedPointCloud

### Behavior:
1) Reads and merges all point clouds into one.

### Metadata:
1) data_type: point_cloud
2) source_files
3) coordinate_system (from config)

## processors.rgbd_processor

### Input: list of RGB and depth image paths

### Key methods:
1) process(self, file_paths: List[str]) -> UnifiedPointCloud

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

### Key methods:
1) process(self, file_paths: List[str]) -> UnifiedPointCloud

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

### Key methods:
1) process(self, file_paths: List[str]) -> UnifiedPointCloud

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

### Key functions:
1) find_world_files(world_dir: str, data_types: List[str]) -> Dict[str, List[str]]

## utils.mesh_merger

Merges mesh files per subfolder using trimesh. When merge_output is true, writes a merged OBJ in each subfolder and returns those paths.

### Key functions:
1) merge_meshes_per_subfolder(world_dir: Path, merge_output: bool = False) -> Dict[str, List[str]]

## utils.config_loader

Loads config.json, validates fields, and returns the config dict.

### Key functions:
1) load_config(config_path: str = "config.json") -> Dict[str, Any]

## utils.normalize

Rotates coordinate systems and/or scales units of measurement, as needed, to match STAIT standard.

### Key functions:
1) get_rotation_matrix(source_coords: Dict[str, str]) -> np.ndarray
2) get_scale_factor(selected_unit: str) -> float
3) transform_to_stait(pcd: o3d.geometry.PointCloud, source_coords: Dict[str, str], selected_unit: str) -> o3d.geometry.PointCloud

### Notes:
#### STAIT Standards
1) STAIT standard coordinate system is "forward": "+X", "up": "+Z", "left": "+Y".
2) STAIT standard unit of measurement is "cm". (subject to change as development continues)

## utils.memory_check

### Key functions:
1) validate_memory_requirements(world_dir: Path, config: Dict) -> None

# Inputs and outputs

## Inputs
1) world_directory with one or more supported data types inside expected folder structure.
2) config.json specifying data types, coordinate system, units, and desired outputs.

## Outputs
1) UnifiedPointCloud-core/output/unified_pointcloud.ply (point_cloud) (placeholder)
2) UnifiedPointCloud-core/output/labeled_pointcloud.ply (labeled_point_cloud) (placeholder)
3) UnifiedPointCloud-core/output/unified_mesh.gltf (placeholder)
4) UnifiedPointCloud-core/output/labeled_mesh.gltf (placeholder)
5) UnifiedPointCloud-core/output/unified_mesh.glb (placeholder)
6) UnifiedPointCloud-core/output/labeled_mesh.glb (placeholder)

# Dependencies

See requirements.txt for pinned versions. Core dependencies:

1) open3d==0.19.0
2) trimesh>=3.15.0
3) plyfile>=0.8.1
4) opencv-python>=4.8.0
5) numpy>=1.24.0
6) psutil>=5.9.0
7) rosbag2-py>=0.15.0
8) sensor-msgs-py>=4.0.0
9) rclpy>=4.0.0
10) scikit-learn>=1.3.0
11) torch>=2.0.0
12) open3d-ml>=0.19.0
13) more to follow as development continues.

# Known limitations and TODOs
1) All export functions are placeholders.
2) preserve_timeseries development planned but not implemented.
3) RGB-D intrinsics only support text or HoloLens 2 formats.
4) Still need mesh generators in conjunction with export functions.
5) Still need ML module and pre-trained model(s) for processing UPCs into LPCs.
6) Still need to work on efficient memory usage within limits of local system.