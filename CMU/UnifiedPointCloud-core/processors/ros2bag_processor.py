# ros2bag_processor.py
'''Processing ROS2 bags.
   Expected File Structure:
    World/
  ├── ROS2/
  │   ├── session_01/   (directory with metadata.yaml + *.db3)
  │   └── session_02/
'''

from typing import List, Any, Tuple, Optional
from pathlib import Path

import numpy as np
import open3d as o3d

from processors.base_processor import BaseProcessor
from core.unified_point_cloud import UnifiedPointCloud


class Ros2bagProcessor(BaseProcessor):
    """Process ROS2 bags with sensor_msgs/msg/PointCloud2 topics."""

    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        if not file_paths:
            raise ValueError("No ros2bag files provided")

        bag_paths = [Path(p) for p in file_paths]
        bag_paths = sorted(bag_paths)

        # PRE-SCAN: Check if downsampling needed
        should_downsample = self._check_downsampling_needed(bag_paths)
        voxel_size = 0.01 if should_downsample else None  # 1cm fixed voxel

        points_all = []
        colors_all = []
        topics_used = []
        msg_count = 0
        bag_count = 0
        original_point_count = 0

        for bag_path in bag_paths:
            pts, cols, topics, count, orig_count = self._read_ros2_bag(
                bag_path,
                downsample=should_downsample,
                voxel_size=voxel_size
            )
            if pts.size > 0:
                points_all.append(pts)
                if cols is not None:
                    colors_all.append(cols)

            topics_used.extend(topics)
            msg_count += count
            original_point_count += orig_count
            bag_count += 1

        if not points_all:
            raise ValueError("No point data extracted from rosbags")

        points = np.vstack(points_all)
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)

        if colors_all:
            colors = np.vstack(colors_all)
            if colors.shape[0] == points.shape[0]:
                pcd.colors = o3d.utility.Vector3dDouble(colors)

        upc = UnifiedPointCloud(pcd)
        upc.add_metadata("data_type", "rosbag")
        upc.add_metadata("source_files", [str(p) for p in bag_paths])
        upc.add_metadata("topics", sorted(set(topics_used)))
        upc.add_metadata("num_messages", msg_count)
        upc.add_metadata("num_bags", bag_count)
        upc.add_metadata("downsampled", should_downsample)
        if should_downsample:
            upc.add_metadata("original_point_count", original_point_count)
            upc.add_metadata("voxel_size", voxel_size)
            reduction = (1 - len(pcd.points) / original_point_count) * 100
            print(
                f"Total reduction: {original_point_count:,} → "
                f"{len(pcd.points):,} points ({reduction:.1f}%)"
            )
        self._add_coordinate_metadata(upc)

        upc.normalize(self.config)
        return upc

    def _check_downsampling_needed(
            self,
            bag_paths: List[Path],
            threshold: int = 1_000_000
            ) -> bool:
        """
        Sample first, middle, and last PointCloud2 messages to estimate total points.
        
        Args:
            bag_paths: List of ROS2 bag paths
            threshold: Point count threshold to trigger downsampling
            
        Returns:
            True if estimated total points exceed threshold
        """
        try:
            from rosbag2_py import SequentialReader, StorageOptions, ConverterOptions
            from rclpy.serialization import deserialize_message
            from sensor_msgs.msg import PointCloud2
        except ImportError:
            # If ROS2 deps not available, skip check
            return False

        # Sample from first bag only (representative)
        bag_path = bag_paths[0]
        bag_dir = bag_path if bag_path.is_dir() else bag_path.parent

        storage_options = StorageOptions(uri=str(bag_dir), storage_id="sqlite3")
        converter_options = ConverterOptions("", "")

        reader = SequentialReader()
        reader.open(storage_options, converter_options)

        topics_info = reader.get_all_topics_and_types()
        pc_topics = [t.name for t in topics_info if t.type == "sensor_msgs/msg/PointCloud2"]

        if not pc_topics:
            return False

        # Collect all PointCloud2 messages metadata
        pc_messages = []
        while reader.has_next():
            topic, data, _ = reader.read_next()
            if topic in pc_topics:
                msg = deserialize_message(data, PointCloud2)
                point_count = msg.width * msg.height if msg.height > 0 else msg.width
                pc_messages.append(point_count)

        if len(pc_messages) < 3:
            # Too few messages, just use actual count
            total_estimated = sum(pc_messages)
        else:
            # Sample first, middle, last
            first = pc_messages[0]
            middle = pc_messages[len(pc_messages) // 2]
            last = pc_messages[-1]

            # Use median of 3 samples
            median_points = int(np.median([first, middle, last]))
            total_estimated = median_points * len(pc_messages)

        if total_estimated > threshold:
            print(f"\nEstimated {total_estimated:,} total points (>{threshold:,} threshold)")
            print("Enabling downsampling with 0.01m voxel size")
            return True
        else:
            print(f"\nEstimated {total_estimated:,} total points - no downsampling needed")
            return False

    def _read_ros2_bag(
            self,
            bag_path: Path,
            downsample: bool = False,
            voxel_size: Optional[float] = None
    ) -> Tuple[np.ndarray, Optional[np.ndarray], List[str], int, int]:
        """
        Read ROS2 bag and optionally downsample each message during loading.
        
        Returns:
            Tuple of (points, colors, topics, msg_count, original_point_count)
        """
        try:
            from rosbag2_py import SequentialReader, StorageOptions, ConverterOptions
            from sensor_msgs_py import point_cloud2 as pc2
            from rclpy.serialization import deserialize_message
            from sensor_msgs.msg import PointCloud2
        except Exception as e:
            raise ImportError(
                "ROS2 dependencies not found. Install rosbag2_py, sensor_msgs_py, and rclpy."
            ) from e

        if bag_path.is_dir():
            bag_dir = bag_path
        else:
            bag_dir = bag_path.parent

        storage_options = StorageOptions(uri=str(bag_dir), storage_id="sqlite3")
        converter_options = ConverterOptions("", "")

        reader = SequentialReader()
        reader.open(storage_options, converter_options)

        topics_info = reader.get_all_topics_and_types()
        pc_topics = [t.name for t in topics_info if t.type == "sensor_msgs/msg/PointCloud2"]

        if not pc_topics:
            return np.array([]), None, [], 0, 0

        points_all = []
        colors_all = []
        topics_used = []
        msg_count = 0
        original_point_count = 0

        while reader.has_next():
            topic, data, _ = reader.read_next()
            if topic not in pc_topics:
                continue

            msg = deserialize_message(data, PointCloud2)
            msg_count += 1
            pts, cols = self._pointcloud2_to_numpy(msg, pc2)

            if pts.size > 0:
                original_point_count += pts.shape[0]

                # Downsample per-message if enabled
                if downsample and voxel_size is not None:
                    pts, cols = self._downsample_points(pts, cols, voxel_size)

                points_all.append(pts)
                if cols is not None:
                    colors_all.append(cols)
            topics_used.append(topic)

        pts = np.vstack(points_all) if points_all else np.array([])
        cols = np.vstack(colors_all) if colors_all else None
        return pts, cols, topics_used, msg_count, original_point_count

    def _downsample_points(
            self,
            points: np.ndarray,
            colors: Optional[np.ndarray],
            voxel_size: float
    ) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Downsample numpy point array using voxel grid.
        
        Args:
            points: Nx3 numpy array of XYZ coordinates
            colors: Optional Nx3 numpy array of RGB colors
            voxel_size: Voxel size in meters
            
        Returns:
            Tuple of (downsampled_points, downsampled_colors)
        """
        # Create temporary point cloud for downsampling
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)

        if colors is not None:
            pcd.colors = o3d.utility.Vector3dVector(colors)

        # Downsample
        pcd_down = pcd.voxel_down_sample(voxel_size=voxel_size)

        # Extract back to numpy
        pts_down = np.asarray(pcd_down.points, dtype=np.float32)
        cols_down = np.asarray(pcd_down.colors, dtype=np.float32) if colors is not None else None

        return pts_down, cols_down

    def _pointcloud2_to_numpy(self, msg, pc2_module) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        field_names = [f.name for f in msg.fields]
        has_rgb = "rgb" in field_names

        points = []
        colors = []

        for p in pc2_module.read_points(msg, skip_nans=True, field_names=field_names):
            x, y, z = p[0], p[1], p[2]
            points.append([x, y, z])

            if has_rgb:
                rgb = p[field_names.index("rgb")]
                colors.append(self._unpack_rgb(rgb))

        pts = np.array(points, dtype=np.float32)
        cols = np.array(colors, dtype=np.float32) if colors else None
        return pts, cols

    def _unpack_rgb(self, rgb_value: Any) -> List[float]:
        rgb_int = np.frombuffer(np.float32(rgb_value).tobytes(), dtype=np.uint32)[0]
        r = (rgb_int >> 16) & 0xFF
        g = (rgb_int >> 8) & 0xFF
        b = rgb_int & 0xFF
        return [r / 255.0, g / 255.0, b / 255.0]
