# world.py
'''World class definition to manage multiple point cloud instances.'''

from typing import Dict, List, Optional, Union

from core.unified_point_cloud import UnifiedPointCloud
from core.labeled_point_cloud import LabeledPointCloud


class World:
    """
    Registry for all point cloud data in a scene.
    
    Simple container that stores and retrieves UPCs and LPCs.
    Does NOT merge, process, or export - just storage.
    """

    def __init__(self, name: str = "default_world"):
        """
        Initialize World instance
        
        Args:
            name: Name identifier for this world
        """
        self.name = name
        self.unified_point_clouds: Dict[str, UnifiedPointCloud] = {}
        self.labeled_point_clouds: Dict[str, LabeledPointCloud] = {}
        self.metadata: Dict[str, any] = {'name': name}

    # ========== UPC Management ==========

    def add_point_cloud(self, key: str, upc: UnifiedPointCloud) -> None:
        """
        Add a UnifiedPointCloud to the world
        
        Args:
            key: Unique identifier for this point cloud
            upc: UnifiedPointCloud instance to add
        """
        if key in self.unified_point_clouds:
            print(f"Warning: Overwriting existing point cloud with key '{key}'")

        self.unified_point_clouds[key] = upc
        print(f"World: Added UPC '{key}' ({len(upc.pcd.points):,} points)")

    def get_point_cloud(self, key: str) -> Optional[UnifiedPointCloud]:
        """
        Retrieve a UnifiedPointCloud by key
        
        Args:
            key: Identifier of the point cloud to retrieve
            
        Returns:
            UnifiedPointCloud instance or None if not found
        """
        return self.unified_point_clouds.get(key)

    def list_point_clouds(self) -> List[str]:
        """Return list of all point cloud keys in world"""
        return list(self.unified_point_clouds.keys())

    def remove_point_cloud(self, key: str) -> bool:
        """
        Remove a point cloud from the world
        
        Args:
            key: Identifier of point cloud to remove
            
        Returns:
            True if removed, False if not found
        """
        if key in self.unified_point_clouds:
            del self.unified_point_clouds[key]
            print(f"World: Removed UPC '{key}'")
            return True
        print(f"World: UPC '{key}' not found")
        return False

    # ========== LPC Management ==========

    def add_labeled(self, key: str, lpc: LabeledPointCloud) -> None:
        """
        Add a LabeledPointCloud to the world
        
        Args:
            key: Unique identifier for this labeled point cloud
            lpc: LabeledPointCloud instance to add
        """
        if key in self.labeled_point_clouds:
            print(f"Warning: Overwriting existing labeled point cloud with key '{key}'")

        self.labeled_point_clouds[key] = lpc
        print(f"World: Added LPC '{key}' ({len(lpc.pcd.points):,} points)")

    def get_labeled(self, key: str) -> Optional[LabeledPointCloud]:
        """
        Retrieve a LabeledPointCloud by key
        
        Args:
            key: Identifier of the labeled point cloud to retrieve
            
        Returns:
            LabeledPointCloud instance or None if not found
        """
        return self.labeled_point_clouds.get(key)

    def list_labeled(self) -> List[str]:
        """Return list of all labeled point cloud keys in world"""
        return list(self.labeled_point_clouds.keys())

    def remove_labeled(self, key: str) -> bool:
        """
        Remove a labeled point cloud from the world
        
        Args:
            key: Identifier of labeled point cloud to remove
            
        Returns:
            True if removed, False if not found
        """
        if key in self.labeled_point_clouds:
            del self.labeled_point_clouds[key]
            print(f"World: Removed LPC '{key}'")
            return True
        print(f"World: LPC '{key}' not found")
        return False

    # ========== General Access ==========

    def get(self, key: str) -> Optional[Union[UnifiedPointCloud, LabeledPointCloud]]:
        """
        Get any point cloud (UPC or LPC) by key
        
        Args:
            key: Identifier to search for
            
        Returns:
            Point cloud instance or None if not found
        """
        return self.unified_point_clouds.get(key) or self.labeled_point_clouds.get(key)

    def list_all(self) -> Dict[str, List[str]]:
        """
        List all stored data
        
        Returns:
            Dict with 'upcs' and 'lpcs' keys containing respective key lists
        """
        return {
            'upcs': self.list_point_clouds(),
            'lpcs': self.list_labeled()
        }

    def get_total_points(self) -> int:
        """Get total number of points across all point clouds (UPCs + LPCs)"""
        total = 0
        for upc in self.unified_point_clouds.values():
            total += len(upc.pcd.points)
        for lpc in self.labeled_point_clouds.values():
            total += len(lpc.pcd.points)
        return total

    def get_metadata(self) -> Dict:
        """Get world metadata"""
        return self.metadata

    # ========== Python Magic Methods ==========

    def __repr__(self) -> str:
        """String representation of world"""
        return (f"World(name='{self.name}', "
                f"upcs={len(self.unified_point_clouds)}, "
                f"lpcs={len(self.labeled_point_clouds)}, "
                f"total_points={self.get_total_points():,})")

    def __len__(self) -> int:
        """Return total number of point clouds in world"""
        return len(self.unified_point_clouds) + len(self.labeled_point_clouds)

    def __getitem__(self, key: str) -> Union[UnifiedPointCloud, LabeledPointCloud]:
        """Access point cloud by key using bracket notation"""
        result = self.get(key)
        if result is None:
            raise KeyError(f"No point cloud with key '{key}'")
        return result
