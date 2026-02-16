import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import open3d as o3d  # type: ignore
import streamlit as st  # type: ignore


def _add_sys_paths() -> Dict[str, Path]:
    base_dir = Path(__file__).resolve().parent
    upc_dir = base_dir / "UnifiedPointCloud-core"
    export_dir = base_dir / "StandardizeExport-core"
    for path in (upc_dir, export_dir):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    return {"upc": upc_dir, "export": export_dir}


PATHS = _add_sys_paths()

from core.dispatcher import ProcessorDispatcher  # type: ignore
from core.world import World  # type: ignore
from utils.file_finder import find_world_files  # type: ignore
from export_meshes import ExportMeshes, _resolve_output_paths  # type: ignore


def _default_world_dir() -> Path:
    """Return default World directory. Checks Sample_Data first, then ../World."""
    sample_data = (PATHS["upc"] / ".." / "Sample_Data" / "Area_3_PLY").resolve()
    if sample_data.exists():
        return sample_data
    return (PATHS["upc"] / ".." / "World").resolve()


def _build_config(
    coordinate_system: Dict[str, str],
    units: str,
    data_type: str,
) -> Dict:
    return {
        "world_directory": {"path": None},
        "data_type": data_type,
        "coordinate_system": coordinate_system,
        "units": {"selected": units},
        "desired_output": {"selected": ["point_cloud"]},
        "memory_check": {"strict_mode": False, "safety_buffer_gb": 1.0},
    }


def _scan_world_files(world_dir: Path, data_types: List[str]) -> Dict[str, List[str]]:
    return find_world_files(str(world_dir), data_types)


def _run_processing(
    files_by_type: Dict[str, List[str]],
    coordinate_system: Dict[str, str],
    units: str,
) -> World:
    world = World(name="streamlit_scene")
    for data_type, file_paths in files_by_type.items():
        if not file_paths:
            continue
        try:
            dispatch_type = "rosbag" if data_type == "ros2bag" else data_type
            config = _build_config(coordinate_system, units, dispatch_type)
            upc = ProcessorDispatcher.dispatch(file_paths, config)
            world.add_point_cloud(data_type, upc)
        except Exception as exc:
            st.warning(f"⚠️ Failed to process {data_type}: {exc}")
            continue
    return world


def _export_upc_to_ply(world: World, key: str, output_path: Path) -> None:
    upc = world.get_point_cloud(key)
    if upc is None:
        raise ValueError(f"No point cloud with key '{key}'")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not o3d.io.write_point_cloud(str(output_path), upc.pcd):
        raise RuntimeError(f"Failed to write point cloud to {output_path}")


def _find_ply_files() -> List[Path]:
    """Find available PLY/PCD files in common output locations."""
    search_dirs = [
        PATHS["export"] / "output",
        PATHS["upc"] / "output",
        PATHS["upc"] / ".." / "Sample_Data" / "World" / "point_clouds",
    ]

    found_files: List[Path] = []
    for search_dir in search_dirs:
        if search_dir.exists():
            found_files.extend(search_dir.glob("*.ply"))
            found_files.extend(search_dir.glob("*.pcd"))

    # Remove duplicates and sort
    unique_files = list(set(f.resolve() for f in found_files))
    return sorted(unique_files)


def main() -> None:
    try:
        st.set_page_config(page_title="STAIT Menu", layout="wide")
    except Exception:
        # Page config already set, ignore
        pass

    st.title("STAIT Pipeline Menu")
    st.caption("Run with: poetry run streamlit run ui_menu.py")

    # Sidebar menu
    with st.sidebar:
        st.header("Navigation")
        page = st.radio(
            "Select Module", ["UnifiedPointCloud", "Standardize Export"], key="nav_menu"
        )
        st.markdown("---")
        st.caption("STAIT Pipeline v0.1")

    if page == "UnifiedPointCloud":
        st.subheader("UnifiedPointCloud")
        with st.expander("ℹ️ World Directory Structure"):
            st.markdown(
                """
The **World directory** contains your input data organized by type:
```
World/
├── point_clouds/  (.ply, .pcd, .xyz, .las files)
├── mesh/          (.obj, .stl, .gltf, .glb files)
├── ROS2/          (ROS2 bag directories)
├── rgb/           (RGB images for RGB-D)
└── depth/         (Depth images for RGB-D)
```
If your data is in a different structure (like `Sample_Data/Area_3_PLY`),
you may need to reorganize it or select the appropriate parent folder.
            """
            )

        # Find available World directories
        base_dir = Path(__file__).resolve().parent
        available_dirs = []

        # Check common locations
        candidates = [
            base_dir / "Sample_Data" / "World",
            base_dir / "World",
            base_dir / ".." / "World",
        ]

        for candidate in candidates:
            if candidate.exists() and candidate.is_dir():
                resolved = candidate.resolve()
                if resolved not in available_dirs:
                    available_dirs.append(resolved)

        if available_dirs:
            # Create display names with subdirectory info
            display_options = []
            for d in available_dirs:
                subdirs = [p.name for p in d.iterdir() if p.is_dir()]
                subdir_info = f" ({', '.join(subdirs)})" if subdirs else " (empty)"
                display_options.append(f"{d}{subdir_info}")

            world_dir_options = ["Custom path..."] + display_options
            selected_option = st.selectbox(
                "World directory",
                world_dir_options,
                index=1 if len(available_dirs) > 0 else 0,
                key="world_dir_selector",
                help="Shows discovered World directories with their subdirectories",
            )

            if selected_option == "Custom path...":
                world_dir = Path(
                    st.text_input(
                        "Enter custom path",
                        value=str(available_dirs[0] if available_dirs else base_dir),
                    )
                )
            else:
                # Extract path from display string (before the parentheses)
                path_str = selected_option.split(" (")[0]
                world_dir = Path(path_str)
        else:
            st.warning("⚠️ No World directory found. Create one with the expected structure.")
            world_dir = Path(
                st.text_input("World directory", value=str(base_dir / "Sample_Data" / "World"))
            )
        data_types = st.multiselect(
            "Data types",
            ["ros2bag", "mesh", "point_cloud", "rgbd", "lidar"],
            default=["point_cloud"],
        )

        coord_options = ["+X", "-X", "+Y", "-Y", "+Z", "-Z"]
        coord_cols = st.columns(3)
        with coord_cols[0]:
            forward = st.selectbox("Forward", coord_options, index=0)
        with coord_cols[1]:
            up = st.selectbox("Up", coord_options, index=4)
        with coord_cols[2]:
            left = st.selectbox("Left", coord_options, index=2)

        units = st.selectbox("Units", ["mm", "cm", "m", "km", "in", "ft"], index=1)

        if "files_by_type" not in st.session_state:
            st.session_state.files_by_type = {}

        if st.button("Scan for files"):
            try:
                st.session_state.files_by_type = _scan_world_files(world_dir, data_types)
                st.success("✓ File scan complete")
            except Exception as exc:
                st.error(f"❌ Scan failed: {exc}")
                st.session_state.files_by_type = {}

        files_by_type = st.session_state.files_by_type or {}
        selected_files_by_type: Dict[str, List[str]] = {}

        for data_type in data_types:
            files = files_by_type.get(data_type, [])
            selected: List[str] = st.multiselect(
                f"Select {data_type} files",
                files,
                default=files,
                key=f"select_{data_type}",
            )
            selected_files_by_type[data_type] = selected

        if st.button("Run UnifiedPointCloud"):
            coordinate_system = {"forward": forward, "up": up, "left": left}

            with st.status("🔄 Processing point clouds...", expanded=True) as status:
                try:
                    st.write("🔍 Initializing processor...")

                    st.write("📂 Loading files...")

                    st.write("⚙️ Processing point clouds...")
                    world = _run_processing(selected_files_by_type, coordinate_system, units)

                    st.write("💾 Finalizing...")
                    st.session_state.world = world

                    status.update(label="✅ Processing complete!", state="complete", expanded=False)
                except Exception as exc:
                    status.update(label="❌ Processing failed", state="error", expanded=True)
                    st.error(f"Error: {exc}")
                    import traceback

                    with st.expander("Error details"):
                        st.code(traceback.format_exc())

        world = st.session_state.get("world")
        if world is not None and len(world) > 0:
            st.write(world)
            for key in world.list_point_clouds():
                upc = world.get_point_cloud(key)
                if upc:
                    st.markdown(f"**{key}**")
                    st.write(
                        {
                            "points": len(upc.pcd.points),
                            "has_colors": upc.pcd.has_colors(),
                            "has_normals": upc.pcd.has_normals(),
                        }
                    )

            st.markdown("### Export to PLY")
            if world and world.list_point_clouds():
                export_key = st.selectbox(
                    "Point cloud", world.list_point_clouds(), key="export_key"
                )
                default_ply = PATHS["export"] / "output" / "unified_pointcloud.ply"
                export_path = Path(st.text_input("Output PLY path", value=str(default_ply)))
                if st.button("Write PLY"):
                    with st.status("💾 Exporting PLY...", expanded=True) as status:
                        try:
                            st.write("📝 Preparing export...")

                            st.write("💾 Writing PLY file...")
                            _export_upc_to_ply(world, export_key, export_path)

                            status.update(
                                label=f"✅ Wrote {export_path.name}",
                                state="complete",
                                expanded=False,
                            )
                        except Exception as exc:
                            status.update(label="❌ Export failed", state="error", expanded=True)
                            st.error(f"Error: {exc}")
                            import traceback

                            with st.expander("Error details"):
                                st.code(traceback.format_exc())
            else:
                st.info("No point clouds available to export. Run processing first.")

    elif page == "Standardize Export":
        st.subheader("Standardize Export")
        st.info(
            "💡 **Export formats**: OBJ (most compatible), "
            "GLTF (text-based), GLB (binary, uses pygltflib)"
        )

        # Find available point cloud files
        available_plys = _find_ply_files()

        if available_plys:
            ply_options = ["Custom path..."] + [str(f) for f in available_plys]
            selected_ply = st.selectbox(
                "Input point cloud",
                ply_options,
                index=1 if len(available_plys) > 0 else 0,
                key="input_ply_selector",
                help=(
                    "Select a point cloud file or choose 'Custom path...' "
                    "to enter a different location"
                ),
            )

            if selected_ply == "Custom path...":
                default_input = PATHS["export"] / "output" / "unified_pointcloud.ply"
                input_path = Path(
                    st.text_input(
                        "Enter custom path", value=str(default_input), key="custom_ply_path"
                    )
                )
            else:
                input_path = Path(selected_ply)
                file_size_mb = input_path.stat().st_size / 1024 / 1024 if input_path.exists() else 0
                st.caption(
                    f"📁 {input_path.name} ({file_size_mb:.2f} MB)"
                    if input_path.exists()
                    else "File not found"
                )

                # Warn if file is very large
                if file_size_mb > 50:
                    st.warning(
                        f"⚠️ Large point cloud detected ({file_size_mb:.0f} MB). "
                        "Consider enabling downsampling to prevent crashes during mesh reconstruction."
                    )
        else:
            st.warning(
                "⚠️ No point cloud files found in output directories. "
                "Run UnifiedPointCloud first or enter a custom path."
            )
            default_input = PATHS["export"] / "output" / "unified_pointcloud.ply"
            input_path = Path(st.text_input("Input point cloud", value=str(default_input)))
        output_dir = Path(
            st.text_input(
                "Output directory",
                value=str(PATHS["export"] / "output"),
            )
        )

        output_filename = st.text_input(
            "Output filename (without extension)",
            value="unified_mesh",
            help="The base filename for exported mesh(es). Extensions will be added automatically.",
        )

        output_format = st.selectbox(
            "Format",
            ["obj", "glb", "gltf", "both", "all"],
            index=0,
            help="OBJ: Most compatible. GLTF: Text-based. GLB: Binary (via pygltflib).",
        )

        # Show preview of output files
        if output_filename:
            preview_files = []
            if output_format == "obj":
                preview_files = [f"{output_filename}.obj"]
            elif output_format == "glb":
                preview_files = [f"{output_filename}.glb"]
            elif output_format == "gltf":
                preview_files = [f"{output_filename}.gltf"]
            elif output_format == "both":
                preview_files = [f"{output_filename}.gltf", f"{output_filename}.glb"]
            elif output_format == "all":
                preview_files = [
                    f"{output_filename}.gltf",
                    f"{output_filename}.glb",
                    f"{output_filename}.obj",
                ]

            if preview_files:
                st.caption(f"📄 Will create: {', '.join(preview_files)}")

        st.markdown("### Mesh Reconstruction Method")
        with st.expander("ℹ️ What's the difference between methods?"):
            st.markdown(
                """
**Poisson Surface Reconstruction** (Default - Best for most cases)
- Creates smooth, watertight meshes by fitting an implicit surface
- Works best with **dense point clouds** that have normals
- Produces cleaner results with fewer holes
- Can fill small gaps automatically
- ⚠️ **May crash** on very large (>1M points) or complex geometries
- Settings:
  - **Poisson depth**: Controls detail level (6=coarse, 12=fine)
  - Higher depth = more triangles, slower processing
  - Recommended: 8-10 for most datasets
  - **If it crashes**: Try depth 7-8, enable downsampling, or use Ball Pivoting

**Ball Pivoting Algorithm** (For sparse/structured data)
- "Rolls" a virtual ball over the point cloud to connect points
- Works best with **uniformly sampled**, clean point clouds
- Preserves sharp features and edges better
- Does not fill holes - only connects nearby points
- More stable, less likely to crash
- Settings:
  - **Base ball radius**: Foundation value for radius calculation (same units as point cloud)
  - **0 (auto)**: Uses average point spacing as base
  - **Algorithm**: Always tries 3 radii at **1.5×, 3×, 5×** the base radius
  - **Example**: If base=0.01, tries [0.015, 0.03, 0.05]
  - **Typical base values**: 0.005-0.02 for dense scans, 0.05-0.2 for sparse data
  - **Too small base (e.g., 0.0001)**: All radii too small → empty mesh
  - **Too large base (e.g., 1.0)**: All radii too large → over-smoothed
  - **Tip**: Use "Calculate Suggested Radius" button to get your point \
cloud's average spacing

**When to use which:**
- 🔵 **Poisson**: Scanned environments, noisy data, need hole-filling (90% of cases)
- 🟢 **Ball Pivoting**: CAD models, structured scans, want to preserve exact \
geometry, Poisson crashes

**Preprocessing:**
- Large point clouds (>500k points) are automatically downsampled for stability
- Enable manual downsampling if you still experience crashes
- Outlier removal is always applied to clean noise
            """
            )

        method = st.selectbox(
            "Method",
            ["poisson", "ball_pivoting"],
            index=0,
            help="Poisson: smooth watertight meshes. Ball Pivoting: preserves sharp features.",
        )

        # Method-specific parameters
        if method == "poisson":
            poisson_depth = st.slider(
                "Poisson depth",
                min_value=6,
                max_value=12,
                value=9,
                help="Higher = more detail but slower. 8-10 recommended for most cases.",
            )
            ball_radius = 0.0
        else:  # ball_pivoting
            poisson_depth = 9

            # Initialize session state for ball radius if not exists
            if "ball_radius_value" not in st.session_state:
                st.session_state.ball_radius_value = 0.0

            # Calculate suggested radius button
            if st.button(
                "💡 Calculate Suggested Radius",
                help="Calculate base radius from point cloud spacing",
            ):
                if input_path.exists():
                    with st.spinner("Analyzing point cloud..."):
                        try:
                            pcd = o3d.io.read_point_cloud(str(input_path))
                            distances = pcd.compute_nearest_neighbor_distance()
                            avg_dist = float(np.mean(distances)) if len(distances) else 0.01
                            # Suggest the base average distance (not multiplied)
                            # The algorithm will apply 1.5×, 3×, 5× multipliers automatically
                            calculated_radius = avg_dist
                            st.session_state.ball_radius_value = calculated_radius
                            st.success(
                                f"✓ Base radius: {calculated_radius:.6f}\n\n(Average point spacing)"
                            )
                            st.info(
                                f"📊 Will try radii: {avg_dist*1.5:.6f}, "
                                f"{avg_dist*3.0:.6f}, {avg_dist*5.0:.6f}"
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to calculate: {e}")
                else:
                    st.warning("Select a valid point cloud first")

            ball_radius = st.number_input(
                "Base ball radius (0 = auto-calculate)",
                min_value=0.0,
                value=st.session_state.ball_radius_value,
                step=0.0001,
                format="%.6f",
                help=(
                    "Base radius value. Algorithm will use 1.5×, 3×, and 5× "
                    "this value. Set to 0 for auto-calc from point spacing."
                ),
            )

            st.caption(
                "💡 **Tip**: Use suggested radius button or set to 0 for auto. "
                "Algorithm always tries 3 radii (1.5×, 3×, 5×) for best mesh coverage."
            )

        # Preprocessing options
        st.markdown("### Preprocessing Options")
        st.caption(
            "⚙️ **Automatic preprocessing**: Outlier removal always runs. "
            "Point clouds >500k points are auto-downsampled to ~300k for stability."
        )

        enable_downsample = st.checkbox(
            "Override automatic downsampling",
            value=False,
            help=(
                "Check this to manually control the downsampling voxel size "
                "instead of using automatic calculation."
            ),
        )

        if enable_downsample:
            downsample_voxel = st.number_input(
                "Voxel size for downsampling",
                min_value=0.01,
                max_value=10.0,
                value=0.5,
                step=0.1,
                help=(
                    "Larger voxel = fewer points = faster but less detail. "
                    "Leave unchecked to use automatic downsampling."
                ),
            )
        else:
            downsample_voxel = None

        if st.button("Export glTF/GLB"):
            with st.status("🔨 Reconstructing and exporting mesh...", expanded=True) as status:
                try:
                    st.write("📂 Loading point cloud...")
                    exporter = ExportMeshes(point_cloud_path=input_path)

                    st.write("🧹 Preprocessing (outlier removal, downsampling)...")

                    output_paths = _resolve_output_paths(output_dir, output_format, output_filename)
                    num_files = len(output_paths)

                    for idx, output_path in enumerate(output_paths):
                        st.write(f"🔨 Reconstructing mesh using {method}...")

                        exporter.export_as_gltf_or_glb(
                            output_path=output_path,
                            method=method,
                            poisson_depth=poisson_depth,
                            ball_radius=ball_radius if ball_radius > 0 else None,
                            downsample_voxel_size=downsample_voxel,
                        )

                        st.write(f"💾 Writing {output_path.name}...")

                    status.update(label="✅ Export complete!", state="complete", expanded=False)

                    st.write("**Output files:**")
                    for p in output_paths:
                        st.write(f"📁 {p}")
                except Exception as exc:
                    status.update(label="❌ Export failed", state="error", expanded=True)
                    st.error(f"Error: {exc}")
                    import traceback

                    with st.expander("Error details"):
                        st.code(traceback.format_exc())

            # Display mesh statistics outside the status container
            if "output_paths" in locals():
                st.markdown("### 📊 Mesh Statistics")
                for output_path in output_paths:
                    if output_path.exists():
                        try:
                            st.write(f"**{output_path.name}**")
                            mesh = o3d.io.read_triangle_mesh(str(output_path))

                            vertices = np.asarray(mesh.vertices)

                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Vertices", f"{len(mesh.vertices):,}")
                                st.metric("Triangles", f"{len(mesh.triangles):,}")
                                st.metric("Watertight", "✓ Yes" if mesh.is_watertight() else "✗ No")

                            with col2:
                                st.metric(
                                    "Has Vertex Normals",
                                    "✓ Yes" if mesh.has_vertex_normals() else "✗ No",
                                )
                                st.metric(
                                    "Has Colors", "✓ Yes" if mesh.has_vertex_colors() else "✗ No"
                                )
                                file_size_mb = output_path.stat().st_size / 1024 / 1024
                                st.metric("File Size", f"{file_size_mb:.2f} MB")

                            with col3:
                                bbox = mesh.get_axis_aligned_bounding_box()
                                bbox_size = bbox.get_max_bound() - bbox.get_min_bound()
                                st.write("**Bounding Box:**")
                                st.write(f"  X: {bbox_size[0]:.2f}")
                                st.write(f"  Y: {bbox_size[1]:.2f}")
                                st.write(f"  Z: {bbox_size[2]:.2f}")

                            st.write(
                                f"**Center**: ({vertices.mean(axis=0)[0]:.2f}, "
                                f"{vertices.mean(axis=0)[1]:.2f}, "
                                f"{vertices.mean(axis=0)[2]:.2f})"
                            )
                        except Exception as e:
                            st.warning(f"Could not load statistics for {output_path.name}: {e}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        st.error(f"❌ Application error: {exc}")
        import traceback

        with st.expander("🐛 Error details"):
            st.code(traceback.format_exc())
        st.warning("🔄 Try refreshing the page or restarting the app.")
