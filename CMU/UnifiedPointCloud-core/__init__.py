"""
UnifiedPointCloud-core

Point cloud processing and unification module for STAIT.
Processes multiple data formats (PLY, mesh, ROS2, RGB-D, LiDAR) into unified point clouds.
"""

from .core.dispatcher import ProcessorDispatcher
from .core.world import World
from .core.unified_point_cloud import UnifiedPointCloud

__version__ = "0.1.0"
__all__ = [
    "ProcessorDispatcher",
    "World",
    "UnifiedPointCloud",
]
