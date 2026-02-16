# StandardizeExport-core

StandardizeExport-core converts a UnifiedPointCloud output into a mesh and exports in glTF/GLB. OBJ is available as a legacy option but does not preserve mesh labels.

## What it does

- Loads a unified point cloud (PLY/PCD/etc) from UnifiedPointCloud-core output
- Preprocesses point cloud (outlier removal, optional downsampling)
- Reconstructs a triangle mesh using Poisson or Ball Pivoting algorithms
- Writes glTF and/or GLB to StandardizeExport-core/output/ (OBJ is legacy and does not preserve mesh labels)

## Quick start

### Using the UI (Recommended)

1) Run the Streamlit UI:

```bash
cd /Users/david/Documents/Capstone/stait-core/CMU
poetry run streamlit run ui_menu.py
```

2) Navigate to "Standardize Export" in the sidebar
3) Select input point cloud from dropdown
4) Choose output format and reconstruction method
5) Click "Export glTF/GLB"

### Using the CLI

1) Run UnifiedPointCloud-core to generate the unified point cloud:

```bash
cd /Users/david/Documents/Capstone/stait-core/CMU/UnifiedPointCloud-core
poetry run python main.py
```

2) Export mesh from StandardizeExport-core:

```bash
cd /Users/david/Documents/Capstone/stait-core/CMU/StandardizeExport-core
poetry run python export_meshes.py --format glb --method poisson
```

## Inputs and outputs

### Default input

By default the exporter reads:

```
/Users/david/Documents/Capstone/stait-core/CMU/UnifiedPointCloud-core/output/unified_pointcloud.ply
```

You can override it with `--input` or use the dropdown in the UI.

### Output files

Outputs are written to:

```
/Users/david/Documents/Capstone/stait-core/CMU/StandardizeExport-core/output/
```

Default output names (based on `--format`):
- `unified_mesh.gltf`
- `unified_mesh.glb`
- `unified_mesh.obj` (legacy, no mesh labels)

You can customize the filename with `--output-name` or in the UI.

## CLI options

### Basic usage

```bash
poetry run python export_meshes.py --format glb
```

### Full options

```bash
poetry run python export_meshes.py \
  --input /path/to/point_cloud.ply \
  --output-dir /path/to/output \
  --output-name my_mesh \
  --format glb \
  --method poisson \
  --poisson-depth 8 \
  --downsample 0.5
```

### Available options

#### Input/Output
- `--input`: Path to input point cloud. Default: UnifiedPointCloud-core/output/unified_pointcloud.ply
- `--output-dir`: Output directory. Default: StandardizeExport-core/output/
- `--output-name`: Base filename (without extension). Default: unified_mesh
- `--format`: Output format. Options: `gltf`, `glb`, `both` (gltf+glb), `all` (gltf+glb+obj), `obj` (legacy, no mesh labels). Default: obj (legacy)

#### Reconstruction method
- `--method`: Meshing algorithm. Options: `poisson`, `ball_pivoting`. Default: poisson
- `--poisson-depth`: Poisson depth parameter (6-12). Higher = more detail, slower. Default: 9
- `--ball-radius`: Ball pivoting radius. If omitted, auto-calculates from point spacing.

#### Preprocessing
- `--downsample`: Voxel size for downsampling. If omitted, auto-downsamples point clouds >500k points.

## Reconstruction methods explained

### Poisson Surface Reconstruction (Default)

**Best for:** Dense scans, noisy data, environments

**How it works:**
- Fits a smooth implicit surface to the point cloud
- Creates watertight meshes
- Can fill small gaps automatically
- Removes low-density artifacts

**Settings:**
- `--poisson-depth`: Controls detail level
  - 6-7: Coarse, fast
  - 8-9: Medium detail (recommended)
  - 10-12: High detail, slow

**When to use:**
- You have a dense point cloud (>100k points)
- You want smooth, clean meshes
- You need holes filled automatically
- The data is from 3D scanning (LiDAR, RGB-D, photogrammetry)

**Known issues:**
- Can crash on very large (>1M points) or complex point clouds
- May produce artifacts on sparse data
- **Solution:** Use lower depth (7-8) or enable downsampling

### Ball Pivoting Algorithm

**Best for:** Sparse data, CAD models, structured scans

**How it works:**
- "Rolls" a virtual ball over the point cloud
- Connects nearby points into triangles
- Preserves sharp features and edges
- Only meshes where data exists (no gap filling)

**Settings:**
- `--ball-radius`: Base radius for the virtual ball
  - **0 (recommended)**: Auto-calculate from point spacing
  - **How it works**: Algorithm always tries 3 radii at **1.5×, 3×, and 5×** the base radius for optimal coverage
  - **Base radius calculation**: 
    - Auto (0): Uses average nearest-neighbor distance as base
    - Manual: Provide your own base value (e.g., 0.01)
  - **Suggested approach**: Use UI "Calculate Suggested Radius" button to get point cloud's average spacing
  - **Example**: If avg spacing is 0.01, algorithm tries radii [0.015, 0.03, 0.05]
  - **Too small base (e.g., 0.0001)**: All 3 radii are too small → empty mesh
  - **Too large base (e.g., 1.0)**: All 3 radii are too large → over-smoothed
  
**Typical base radius values:**
- **Dense LiDAR scans**: 0.005 - 0.02 (avg spacing ~1cm)
- **Sparse room scans**: 0.05 - 0.2 (avg spacing ~10cm)  
- **When unsure**: Use 0 for auto-calculate or click "Calculate Suggested Radius" in UI

**When to use:**
- You have uniformly sampled, clean point clouds
- You want to preserve exact geometry
- You need sharp edges and corners
- Poisson reconstruction is crashing or producing artifacts

**Known issues:**
- Produces meshes with holes if point cloud has gaps
- Sensitive to noise
- **Solution:** Ensure clean, uniformly sampled input data

## Preprocessing explained

### Automatic preprocessing

The exporter automatically applies:
1. **Outlier removal**: Removes statistical outliers using k-nearest neighbors (20 neighbors, 2.0 std ratio)
2. **Auto-downsampling**: For point clouds >500k points, automatically downsamples to ~300k points

### Manual downsampling

For very large or complex point clouds that crash Poisson reconstruction:

```bash
poetry run python export_meshes.py --downsample 0.5 --method poisson --poisson-depth 7
```

**Voxel size guidelines:**
- `0.1-0.3`: Minimal downsampling, preserves detail
- `0.5-1.0`: Moderate downsampling, good balance (recommended for large clouds)
- `1.0-2.0`: Aggressive downsampling, faster but less detail

## Format comparison

| Format | Pros | Cons | Best for |
|--------|------|------|----------|
| **glTF** | Web standard, PBR materials, animations | More complex, larger files | Web applications, game engines |
| **GLB** | Binary glTF, smaller files | Can have buffer corruption issues | Web deployment, compact distribution |
| **OBJ** | Simple, stable, widely supported | Does not preserve mesh labels | Debugging, maximum compatibility |

**Recommendation:** Use **glTF** or **GLB** to preserve mesh labels. Use **OBJ** only as a legacy fallback.

## Troubleshooting

### Poisson reconstruction crashes

**Error:** "Failed to close loop" or trace trap/segfault

**Solutions:**
1. Use Ball Pivoting method instead: `--method ball_pivoting`
2. Lower Poisson depth: `--poisson-depth 7`
3. Enable downsampling: `--downsample 1.0`
4. Reduce point cloud size in UnifiedPointCloud-core

### Empty or corrupted mesh

**Symptoms:** 0 vertices, file is empty, or mesh looks broken

**Solutions:**
1. Check input point cloud has normals: `o3d.io.read_point_cloud(path).has_normals()`
2. Use glTF instead of GLB: `--format gltf`
3. Verify point cloud isn't empty or corrupted
4. Try Ball Pivoting if Poisson fails

### Mesh has holes

**Poisson method:**
- Lower the depth: `--poisson-depth 7` fills holes better
- Check that input has sufficient point density

**Ball Pivoting method:**
- This is expected behavior - Ball Pivoting doesn't fill gaps
- Increase ball radius: `--ball-radius 0.5`
- Switch to Poisson if you need gap filling

### Mesh is too detailed/slow

**Solutions:**
1. Enable downsampling: `--downsample 1.0`
2. Lower Poisson depth: `--poisson-depth 7`
3. Use coarser voxel size: `--downsample 2.0`

### GLB file won't load

**Error:** "Buffer view with offset/length ... is out of range"

**Solution:** GLB format can have corruption issues. Use glTF instead: `--format gltf`

## Programmatic usage

### Python API

```python
from pathlib import Path
from export_meshes import ExportMeshes

# Basic usage
exporter = ExportMeshes(point_cloud_path=Path("input.ply"))
exporter.export_as_gltf_or_glb(
  output_path=Path("output/my_mesh.gltf"),
    method="poisson",
    poisson_depth=8
)

# With preprocessing
exporter.export_as_gltf_or_glb(
  output_path=Path("output/my_mesh.gltf"),
    method="poisson",
    poisson_depth=8,
    downsample_voxel_size=0.5  # Manual downsampling
)

# Ball Pivoting
exporter.export_as_gltf_or_glb(
  output_path=Path("output/my_mesh.gltf"),
    method="ball_pivoting",
    ball_radius=0.0  # Auto-calculate
)
```

### Streamlit integration

The UI in `ui_menu.py` provides a complete example of integrating StandardizeExport-core:
- File selection with dropdown
- Method selection with explanations
- Progress indicators
- Error handling

See `ui_menu.py` lines 256-474 for the full implementation.

## Architecture

### Class structure

```
ExportMeshes
├── __init__(point_cloud_path)
├── export_as_gltf_or_glb()  # Main entry point
├── _resolve_point_cloud_path()
├── _load_point_cloud()
├── _preprocess_point_cloud()  # Outlier removal + downsampling
└── _point_cloud_to_mesh()  # Poisson or Ball Pivoting
```

### Helper functions

- `default_unified_pointcloud_path()`: Returns default input path
- `_ball_pivoting_radii()`: Calculates ball radius from point spacing
- `_resolve_output_paths()`: Generates output file paths from format

### Extending the exporter

To add a new export format:

1. Update `_resolve_output_paths()` to handle new format
2. Ensure Open3D supports the format in `write_triangle_mesh()`
3. Add format to CLI choices and UI dropdown

To add a new meshing algorithm:

1. Add method to `_point_cloud_to_mesh()`
2. Add parameter handling in CLI and UI
3. Add documentation in README

## Performance tips

- **Large point clouds (>1M points):** Enable downsampling or use Ball Pivoting
- **Complex geometry:** Use lower Poisson depth (7-8) or Ball Pivoting
- **Clean data:** Use higher Poisson depth (10-11) for maximum detail
- **Sparse data:** Use Ball Pivoting to avoid artifacts

## Dependencies

- **open3d**: Mesh reconstruction and I/O
- **numpy**: Array operations
- **pathlib**: File path handling

See `CMU/pyproject.toml` for version requirements.

## Related tools

- **UnifiedPointCloud-core**: Generates the input point clouds
- **ui_menu.py**: Streamlit interface for the full pipeline
- **External viewers**: MeshLab, Blender, CloudCompare for visualization

## Challenges/ Concerns
- There is a known limitation/bug in Open3D’s GLB export. Open3D relies on ASSIMP under the hood for GLTF/GLB, and its GLB writer can produce corrupted binary buffers, especially for Large meshes (hundreds of thousands of vertices), Meshes with degenerate triangles or unclean normals, Binary GLB output (write_ascii=False)