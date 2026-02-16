import argparse
from pathlib import Path
from typing import Iterable, Optional, Tuple
import tempfile

import numpy as np
import open3d as o3d  # type: ignore

try:
    from pygltflib import GLTF2  # type: ignore

    HAS_PYGLTFLIB = True
except ImportError:
    HAS_PYGLTFLIB = False


class ExportMeshes:
    def __init__(self, point_cloud_path: Optional[Path] = None):
        self.point_cloud_path = Path(point_cloud_path) if point_cloud_path else None

    def export_as_gltf_or_glb(
        self,
        output_path: Path,
        method: str = "poisson",
        poisson_depth: int = 9,
        ball_radius: Optional[float] = None,
        downsample_voxel_size: Optional[float] = None,
    ) -> Path:
        pcd_path = self._resolve_point_cloud_path()
        pcd = self._load_point_cloud(pcd_path)

        # Preprocess point cloud
        pcd = self._preprocess_point_cloud(pcd, downsample_voxel_size)

        mesh = self._point_cloud_to_mesh(
            pcd,
            method=method,
            poisson_depth=poisson_depth,
            ball_radius=ball_radius,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Validate mesh before export
        if len(mesh.vertices) == 0:
            raise ValueError("Mesh has no vertices")
        if len(mesh.triangles) == 0:
            raise ValueError("Mesh has no triangles")

        # Use pygltflib for GLB export (more reliable than Open3D)
        if output_path.suffix.lower() == ".glb":
            if not HAS_PYGLTFLIB:
                raise ImportError(
                    "pygltflib is required for GLB export. Install it with:\n"
                    "  poetry add pygltflib\n"
                    "Or use GLTF or OBJ format instead."
                )

            print("✅ Using pygltflib for GLB export (more reliable than Open3D's ASSIMP backend)")

            # Export as GLTF first, then convert to GLB
            with tempfile.NamedTemporaryFile(suffix=".gltf", delete=False) as tmp_gltf:
                tmp_gltf_path = Path(tmp_gltf.name)

            try:
                # Export to GLTF using Open3D
                success = o3d.io.write_triangle_mesh(str(tmp_gltf_path), mesh, write_ascii=False)
                if not success:
                    raise RuntimeError("Failed to write temporary GLTF file")

                # Convert GLTF to GLB using pygltflib
                gltf_obj = GLTF2().load(str(tmp_gltf_path))
                gltf_obj.save_binary(str(output_path))
                print(f"💾 GLB export successful: {output_path.name}")

            finally:
                # Clean up temporary GLTF file
                if tmp_gltf_path.exists():
                    tmp_gltf_path.unlink()
                # Also clean up the .bin file that Open3D creates
                tmp_bin_path = tmp_gltf_path.with_suffix(".bin")
                if tmp_bin_path.exists():
                    tmp_bin_path.unlink()
        else:
            # For GLTF, OBJ, etc., use Open3D directly
            try:
                success = o3d.io.write_triangle_mesh(str(output_path), mesh, write_ascii=False)
                if not success:
                    raise RuntimeError(f"Failed to write mesh to {output_path}")
            except Exception as e:
                raise RuntimeError(f"Mesh export failed: {e}") from e

        # Verify file was written and has size
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RuntimeError(f"Mesh file is empty or not written: {output_path}")

        return output_path

    def _resolve_point_cloud_path(self) -> Path:
        if self.point_cloud_path:
            return self.point_cloud_path
        default_path = default_unified_pointcloud_path()
        if default_path.exists():
            return default_path
        raise FileNotFoundError(
            "No point cloud path provided and default UnifiedPointCloud output was not found."
        )

    @staticmethod
    def _load_point_cloud(path: Path) -> o3d.geometry.PointCloud:
        if not path.exists():
            raise FileNotFoundError(f"Point cloud not found: {path}")
        pcd = o3d.io.read_point_cloud(str(path))
        if len(pcd.points) == 0:
            raise ValueError(f"Point cloud is empty: {path}")
        return pcd

    @staticmethod
    def _preprocess_point_cloud(
        pcd: o3d.geometry.PointCloud,
        downsample_voxel_size: Optional[float] = None,
    ) -> o3d.geometry.PointCloud:
        """Preprocess point cloud to improve mesh reconstruction reliability."""
        print(f"Original point cloud: {len(pcd.points):,} points")

        # Remove statistical outliers to clean noise
        pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
        print(f"After outlier removal: {len(pcd.points):,} points")

        # Downsample if requested or if point cloud is very large
        if downsample_voxel_size is None:
            # Auto-calculate voxel size for large point clouds
            if len(pcd.points) > 500000:
                # Estimate point cloud bounds
                bbox = pcd.get_axis_aligned_bounding_box()
                bbox_size = bbox.get_max_bound() - bbox.get_min_bound()
                avg_dimension = float(np.mean(bbox_size))
                # Target ~300k points
                downsample_voxel_size = avg_dimension / 100
                print(f"Auto-downsampling with voxel size: {downsample_voxel_size:.4f}")

        if downsample_voxel_size and downsample_voxel_size > 0:
            pcd = pcd.voxel_down_sample(voxel_size=downsample_voxel_size)
            print(f"After downsampling: {len(pcd.points):,} points")

        return pcd

    @staticmethod
    def _point_cloud_to_mesh(
        pcd: o3d.geometry.PointCloud,
        method: str,
        poisson_depth: int,
        ball_radius: Optional[float],
    ) -> o3d.geometry.TriangleMesh:
        # Estimate normals with adaptive radius
        bbox = pcd.get_axis_aligned_bounding_box()
        size = np.linalg.norm(bbox.get_extent())
        radius = size * 0.01

        pcd.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=30)
        )
        pcd.orient_normals_consistent_tangent_plane(30)

        if method == "poisson":
            try:
                print(f"Running Poisson reconstruction (depth={poisson_depth})...")
                mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
                    pcd, depth=poisson_depth, width=0, scale=1.1, linear_fit=False
                )

                # Remove low-density vertices (often artifacts)
                if len(densities) > 0:
                    densities = np.asarray(densities)
                    density_threshold = np.quantile(densities, 0.01)
                    vertices_to_remove = densities < density_threshold
                    mesh.remove_vertices_by_mask(vertices_to_remove)
                    print(f"Removed {vertices_to_remove.sum()} low-density vertices")

                # Crop to original point cloud bounds
                mesh = mesh.crop(pcd.get_axis_aligned_bounding_box())
                print(
                    f"Poisson mesh: {len(mesh.vertices):,} vertices, "
                    f"{len(mesh.triangles):,} triangles"
                )

            except RuntimeError as e:
                raise RuntimeError(
                    f"Poisson reconstruction failed: {e}\n\n"
                    "Suggestions:\n"
                    "1. Try 'ball_pivoting' method instead\n"
                    "2. Use a lower Poisson depth (7-8)\n"
                    "3. Enable downsampling to reduce point count\n"
                    "4. The point cloud may have complex geometry that Poisson can't handle"
                ) from e
        elif method == "ball_pivoting":
            if not pcd.has_normals():
                print("Point cloud has no normals, estimating...")
                pcd.estimate_normals()
                pcd.orient_normals_consistent_tangent_plane(30)

            radii = _ball_pivoting_radii(pcd, ball_radius)
            print(f"Ball pivoting with radii: {[f'{r:.6f}' for r in radii]}")

            mesh = o3d.geometry.TriangleMesh.create_from_point_cloud_ball_pivoting(
                pcd, o3d.utility.DoubleVector(radii)
            )

            print(
                f"Ball pivoting mesh: {len(mesh.vertices):,} vertices, "
                f"{len(mesh.triangles):,} triangles"
            )

            if len(mesh.vertices) == 0 or len(mesh.triangles) == 0:
                raise RuntimeError(
                    f"Ball pivoting produced empty mesh with radii "
                    f"{[f'{r:.6f}' for r in radii]}\n\n"
                    "Suggestions:\n"
                    "1. Try a LARGER radius (current radius may be too small)\n"
                    "2. Use Poisson reconstruction instead\n"
                    "3. Check that point cloud has sufficient density\n"
                    "4. Try radius = 0 for auto-calculation\n"
                    f"   Typical values: 0.01-0.05 for dense scans, 0.1-0.5 for sparse data"
                )
        else:
            raise ValueError("method must be 'poisson' or 'ball_pivoting'")

        mesh.remove_degenerate_triangles()
        mesh.remove_duplicated_triangles()
        mesh.remove_duplicated_vertices()
        mesh.remove_non_manifold_edges()
        mesh.compute_vertex_normals()
        return mesh


def default_unified_pointcloud_path() -> Path:
    cmu_dir = Path(__file__).resolve().parents[1]
    return cmu_dir / "UnifiedPointCloud-core" / "output" / "unified_pointcloud.ply"


def _ball_pivoting_radii(
    pcd: o3d.geometry.PointCloud, ball_radius: Optional[float]
) -> Iterable[float]:
    # Calculate base distance from point cloud
    distances = pcd.compute_nearest_neighbor_distance()
    avg_dist = float(np.mean(distances)) if len(distances) else 0.01

    # Use provided radius as base if given, otherwise use avg_dist
    base_radius = ball_radius if (ball_radius and ball_radius > 0) else avg_dist

    # Always use same multipliers for consistency: 1.5x, 3x, 5x
    # This provides good coverage from tight to loose connections
    return (base_radius * 1.5, base_radius * 3.0, base_radius * 5.0)


def _resolve_output_paths(
    output_dir: Path, output_format: str, base_name: str = "unified_mesh"
) -> Tuple[Path, ...]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if output_format == "gltf":
        return (output_dir / f"{base_name}.gltf",)
    if output_format == "glb":
        return (output_dir / f"{base_name}.glb",)
    if output_format == "obj":
        return (output_dir / f"{base_name}.obj",)
    if output_format == "both":
        return (output_dir / f"{base_name}.gltf", output_dir / f"{base_name}.glb")
    if output_format == "all":
        return (
            output_dir / f"{base_name}.gltf",
            output_dir / f"{base_name}.glb",
            output_dir / f"{base_name}.obj",
        )
    raise ValueError("output_format must be 'gltf', 'glb', 'obj', 'both', or 'all'")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export a unified point cloud to glTF/GLB via mesh reconstruction."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help=(
            "Path to unified point cloud (PLY/PCD/etc). Defaults to "
            "UnifiedPointCloud output at CMU/UnifiedPointCloud-core/output/unified_pointcloud.ply"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "output",
        help="Directory to write glTF/GLB outputs.",
    )
    parser.add_argument(
        "--output-name",
        type=str,
        default="unified_mesh",
        help="Base filename for output (without extension). Default: unified_mesh",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=["gltf", "glb", "obj", "both", "all"],
        default="obj",
        help="Output format to export. 'both' = gltf+glb, 'all' = gltf+glb+obj",
    )
    parser.add_argument(
        "--method",
        choices=["poisson", "ball_pivoting"],
        default="poisson",
        help="Mesh reconstruction method.",
    )
    parser.add_argument(
        "--poisson-depth",
        type=int,
        default=9,
        help="Poisson depth parameter (higher = more detail, slower).",
    )
    parser.add_argument(
        "--ball-radius",
        type=float,
        default=None,
        help="Ball pivoting radius override. If omitted, uses average neighbor distance.",
    )
    parser.add_argument(
        "--downsample",
        type=float,
        default=None,
        help="Voxel size for downsampling. If omitted, auto-downsamples large point clouds (>500k points).",
    )
    args = parser.parse_args()

    exporter = ExportMeshes(point_cloud_path=args.input)
    output_paths = _resolve_output_paths(args.output_dir, args.output_format, args.output_name)

    for output_path in output_paths:
        exporter.export_as_gltf_or_glb(
            output_path=output_path,
            method=args.method,
            poisson_depth=args.poisson_depth,
            ball_radius=args.ball_radius,
            downsample_voxel_size=args.downsample,
        )
        print(f"Wrote: {output_path}")


if __name__ == "__main__":
    main()
