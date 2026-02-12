# dispatcher.py
'''Dispatcher to route processing based on config settings.'''

from typing import List, Dict, Any
from core.unified_point_cloud import UnifiedPointCloud
from processors.ros2bag_processor import Ros2bagProcessor
from processors.mesh_processor import MeshProcessor
from processors.point_cloud_processor import PointCloudProcessor
from processors.rgbd_processor import RGBDProcessor
from processors.lidar_processor import LidarProcessor


class ProcessorDispatcher:
    """Route to appropriate processor based on config"""
    
    PROCESSORS = {
        'rosbag': Ros2bagProcessor,
        'mesh': MeshProcessor,
        'point_cloud': PointCloudProcessor,
        'rgbd': RGBDProcessor,
        'lidar': LidarProcessor
    }
    
    @classmethod
    def dispatch(cls, file_paths: List[str], config: Dict[str, Any]) -> UnifiedPointCloud:
        """Get processor and process files"""
        data_type = config['data_type']
        
        if data_type not in cls.PROCESSORS:
            raise ValueError(f"Unknown data type: {data_type}")
        
        processor_class = cls.PROCESSORS[data_type]
        processor = processor_class(config)
        
        return processor.process(file_paths)