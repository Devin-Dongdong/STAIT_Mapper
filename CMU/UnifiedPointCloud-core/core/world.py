# world.py
'''World class definition to manage multiple UnifiedPointCloud instances.'''

from typing import Dict, List, Optional
from core.unified_point_cloud import UnifiedPointCloud


class World:
    """Manages multiple UnifiedPointCloud instances representing a scene"""
    
    def __init__(self, name: str = "default_world"):
        """
        Initialize World instance
        
        Args:
            name: Name identifier for this world
        """
        self.name = name
        self.unified_point_clouds: Dict[str, UnifiedPointCloud] = {}
        self.metadata: Dict[str, any] = {
            'name': name,
            'num_point_clouds': 0,
            'total_points': 0
        }
    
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
        self._update_metadata()
        print(f"Added point cloud '{key}' with {len(upc.pcd.points)} points")
    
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
            self._update_metadata()
            print(f"Removed point cloud '{key}'")
            return True
        print(f"Point cloud '{key}' not found")
        return False
    
    def merge_all(self) -> UnifiedPointCloud:
        """
        Merge all point clouds in world into single UnifiedPointCloud
        
        Returns:
            Merged UnifiedPointCloud instance
        """
        import open3d as o3d
        
        if not self.unified_point_clouds:
            print("Warning: No point clouds to merge")
            return UnifiedPointCloud(o3d.geometry.PointCloud())
        
        merged_pcd = o3d.geometry.PointCloud()
        source_info = []
        
        for key, upc in self.unified_point_clouds.items():
            merged_pcd += upc.pcd
            source_info.append(key)
        
        # Create merged UnifiedPointCloud with metadata
        merged_upc = UnifiedPointCloud(merged_pcd)
        merged_upc.add_metadata('merged_from', source_info)
        merged_upc.add_metadata('num_sources', len(source_info))
        merged_upc.add_metadata('world_name', self.name)
        merged_upc.add_metadata('total_points', len(merged_pcd.points))
        print(f"Merged {len(source_info)} point clouds into {len(merged_pcd.points)} total points")
        return merged_upc
    
    def export_all(self, output_dir: str, format: str = 'ply') -> None:
        """
        Export all point clouds to files
        
        Args:
            output_dir: Directory to save exported files
            format: Export format ('ply', 'gltf', 'glb')
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        for key, upc in self.unified_point_clouds.items():
            sanitized_key = key.replace('/', '_').replace(' ', '_')
            
            if format == 'ply':
                output_path = os.path.join(output_dir, f"{sanitized_key}.ply")
                upc.export_ply(output_path)
            elif format == 'gltf':
                output_path = os.path.join(output_dir, f"{sanitized_key}.gltf")
                upc.export_gltf(output_path)
            elif format == 'glb':
                output_path = os.path.join(output_dir, f"{sanitized_key}.glb")
                upc.export_glb(output_path)
            
            print(f"Exported '{key}' to {output_path}")
    
    def get_total_points(self) -> int:
        """Get total number of points across all point clouds"""
        total = 0
        for upc in self.unified_point_clouds.values():
            total += len(upc.pcd.points)
        return total
    
    def _update_metadata(self) -> None:
        """Update world metadata"""
        self.metadata['num_point_clouds'] = len(self.unified_point_clouds)
        self.metadata['total_points'] = self.get_total_points()
    
    def get_metadata(self) -> Dict:
        """Get world metadata"""
        return self.metadata
    
    def __repr__(self) -> str:
        """String representation of world"""
        return (f"World(name='{self.name}', "
                f"point_clouds={len(self.unified_point_clouds)}, "
                f"total_points={self.get_total_points()})")
    
    def __len__(self) -> int:
        """Return number of point clouds in world"""
        return len(self.unified_point_clouds)
    
    def __getitem__(self, key: str) -> UnifiedPointCloud:
        """Access point cloud by key using bracket notation"""
        return self.unified_point_clouds[key]