"""
Tests for StandardizeExport-core export_meshes module
"""

import pytest
from pathlib import Path
import tempfile
import numpy as np
import open3d as o3d

# Add parent directory to path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from export_meshes import (
    ExportMeshes,
    _ball_pivoting_radii,
    _resolve_output_paths,
    default_unified_pointcloud_path,
)


class TestBallPivotingRadii:
    """Test ball pivoting radius calculation"""

    def test_auto_calculation(self):
        """Test automatic radius calculation from point cloud"""
        # Create a simple point cloud
        points = np.random.rand(100, 3)
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)

        radii = _ball_pivoting_radii(pcd, None)

        assert len(radii) == 3
        assert all(r > 0 for r in radii)
        # Check multipliers: 1.5x, 3x, 5x
        assert radii[1] == pytest.approx(radii[0] * 2.0, rel=0.1)
        assert radii[2] == pytest.approx(radii[0] * 3.33, rel=0.1)

    def test_manual_radius(self):
        """Test manual radius specification"""
        points = np.random.rand(100, 3)
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)

        base_radius = 0.05
        radii = _ball_pivoting_radii(pcd, base_radius)

        assert len(radii) == 3
        assert radii[0] == base_radius * 1.5
        assert radii[1] == base_radius * 3.0
        assert radii[2] == base_radius * 5.0


class TestResolveOutputPaths:
    """Test output path resolution"""

    def test_single_format(self):
        """Test single format output"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # Test each format
            for fmt in ["gltf", "glb", "obj"]:
                paths = _resolve_output_paths(output_dir, fmt, "test")
                assert len(paths) == 1
                assert paths[0].suffix == f".{fmt}"
                assert paths[0].stem == "test"

    def test_both_format(self):
        """Test 'both' format (gltf + glb)"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            paths = _resolve_output_paths(output_dir, "both", "test")

            assert len(paths) == 2
            assert any(p.suffix == ".gltf" for p in paths)
            assert any(p.suffix == ".glb" for p in paths)

    def test_all_format(self):
        """Test 'all' format (gltf + glb + obj)"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            paths = _resolve_output_paths(output_dir, "all", "test")

            assert len(paths) == 3
            assert any(p.suffix == ".gltf" for p in paths)
            assert any(p.suffix == ".glb" for p in paths)
            assert any(p.suffix == ".obj" for p in paths)

    def test_invalid_format(self):
        """Test invalid format raises error"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            with pytest.raises(ValueError, match="must be"):
                _resolve_output_paths(output_dir, "invalid", "test")


class TestExportMeshes:
    """Test ExportMeshes class"""

    def test_init_with_path(self):
        """Test initialization with explicit path"""
        test_path = Path("/tmp/test.ply")
        exporter = ExportMeshes(point_cloud_path=test_path)
        assert exporter.point_cloud_path == test_path

    def test_init_without_path(self):
        """Test initialization without path"""
        exporter = ExportMeshes()
        assert exporter.point_cloud_path is None

    def test_load_point_cloud_file_not_found(self):
        """Test loading non-existent point cloud raises error"""
        exporter = ExportMeshes(point_cloud_path=Path("/nonexistent/file.ply"))
        with pytest.raises(FileNotFoundError):
            exporter._load_point_cloud(Path("/nonexistent/file.ply"))

    def test_preprocess_removes_outliers(self):
        """Test preprocessing removes outliers"""
        # Create point cloud with outliers
        points = np.random.rand(100, 3) * 0.1
        outliers = np.array([[10, 10, 10], [-10, -10, -10]])  # Far outliers
        all_points = np.vstack([points, outliers])

        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(all_points)

        exporter = ExportMeshes()
        processed = exporter._preprocess_point_cloud(pcd, None)

        # Should have fewer points after outlier removal
        assert len(processed.points) < len(all_points)
        assert len(processed.points) >= len(points) * 0.9  # At least 90% kept


class TestDefaultUnifiedPointcloudPath:
    """Test default path resolution"""

    def test_returns_path(self):
        """Test that function returns a Path object"""
        result = default_unified_pointcloud_path()
        assert isinstance(result, Path)
        assert "unified_pointcloud.ply" in str(result)
