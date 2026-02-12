# base_processor.py
'''Base processor class with common methods for all data types.'''

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from core.unified_point_cloud import UnifiedPointCloud


class BaseProcessor(ABC):
    """Abstract base class for all data processors"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    @abstractmethod
    def process(self, file_paths: List[str]) -> UnifiedPointCloud:
        """Process files and return UnifiedPointCloud"""
        pass
    
    def _add_coordinate_metadata(self, upc: UnifiedPointCloud):
        """Add coordinate system metadata"""
        upc.add_metadata('coordinate_system', self.config['coordinate_system'])