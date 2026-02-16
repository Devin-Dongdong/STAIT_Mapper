# UI-Menu.py - Streamlit Interface Guide

## What is the World Directory?

The **World directory** is where you store your input 3D data files. UnifiedPointCloud-core expects data organized in specific subfolders by type:

```
World/
├── point_clouds/    # Point cloud files (.ply, .pcd, .xyz, .las)
├── mesh/            # Mesh files (.obj, .stl, .gltf, .glb)
│   ├── walls/       # Optional subfolders auto-merge
│   ├── floor/
│   └── ceiling/
├── ROS2/            # ROS2 bag directories
│   ├── session_01/
│   └── session_02/
├── rgb/             # RGB images for RGB-D (.png, .jpg)
├── depth/           # Depth images for RGB-D (.png, .tif, .exr)
└── intrinsics.txt   # Camera intrinsics for RGB-D
```

## Your Current Data

Your `Sample_Data/Area_3_PLY/` contains PLY files but they're not in the expected `point_clouds/` subfolder. You have two options:

### Option 1: Reorganize Sample_Data (Recommended)

Create the expected structure:

```bash
mkdir -p Sample_Data/World/point_clouds
cp Sample_Data/Area_3_PLY/*/*.ply Sample_Data/World/point_clouds/
```

Then in the UI, set World directory to: `/Users/david/Documents/Capstone/stait-core/CMU/Sample_Data/World`

### Option 2: Use Area_3_PLY Directly

If your PLY files are actually meshes (not point clouds), create:

```bash
mkdir -p Sample_Data/World/mesh
cp Sample_Data/Area_3_PLY/*/*.ply Sample_Data/World/mesh/
```

Then select **mesh** as the data type instead of **point_cloud**.

## Running the UI

```bash
cd /Users/david/Documents/Capstone/stait-core/CMU
poetry run streamlit run UI-Menu.py
```

## Workflow

### Tab 1: UnifiedPointCloud

1. **Set World Directory**: Point to your organized World folder
2. **Select Data Types**: Choose what types of data to process (mesh, point_cloud, etc)
3. **Configure Coordinate System**: Set forward/up/left axes (default: +X, +Z, +Y)
4. **Select Units**: Choose source data units (default: cm)
5. **Scan for Files**: Discovers all files matching your data types
6. **Select Files**: Choose which files to process (all selected by default)
7. **Run UnifiedPointCloud**: Processes and unifies the point clouds
8. **Export to PLY**: Save unified point cloud for StandardizeExport

### Tab 2: Standardize Export

1. **Input Point Cloud**: Path to the unified PLY from Tab 1
2. **Output Directory**: Where to save glTF/GLB files
3. **Format**: Choose glTF, GLB, or both
4. **Method**: Poisson (dense clouds) or Ball Pivoting (sparse/clean scans)
5. **Poisson Depth**: Higher = more detail, slower (6-12, default 9)
6. **Export glTF/GLB**: Converts point cloud to mesh and exports

## Why Import Errors Disappeared

The imports work at runtime because the code adds `UnifiedPointCloud-core/` and `StandardizeExport-core/` to `sys.path` before importing. VS Code doesn't understand this, so I added `# type: ignore` comments to suppress the warnings.

## Troubleshooting

**"No [data_type] files found"**: Make sure your files are in the correct subfolder (e.g., `World/point_clouds/*.ply`)

**"World directory not found"**: Verify the path exists and is spelled correctly

**Import errors persist**: Reload VS Code window after Poetry installs packages
