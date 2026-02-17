# mesh_merger.py
'''Utility to merge mesh files per subfolder before point cloud conversion.'''

from pathlib import Path
from typing import List, Dict

import trimesh

def merge_meshes_per_subfolder(world_dir: Path, merge_output: bool = False) -> Dict[str, List[str]]:
    """
    Merge all mesh files within each subfolder of World/mesh/
    Works with any subfolder names (not hardcoded to walls, floor, ceiling, etc.)
    
    Args:
        world_dir: Path to World directory
        merge_output: If True, write merged meshes to disk; if False, just analyze
    
    Returns:
        Dict mapping subfolder name to list of merged mesh file paths
    """
    mesh_dir = world_dir / "mesh"

    if not mesh_dir.exists():
        return {}

    merged_files = {}

    # Find all subdirectories in mesh/
    subfolders = [d for d in mesh_dir.iterdir() if d.is_dir()]

    if not subfolders:
        return {}

    for sub_path in sorted(subfolders):
        subfolder_name = sub_path.name

        # Find all mesh files in this subfolder
        mesh_files = list(sub_path.glob("*.obj")) + \
                     list(sub_path.glob("*.stl")) + \
                     list(sub_path.glob("*.gltf")) + \
                     list(sub_path.glob("*.glb"))

        if not mesh_files:
            continue

        if len(mesh_files) == 1:
            # Already single file
            merged_files[subfolder_name] = [str(mesh_files[0])]
            print(f"  {subfolder_name}: 1 file (no merge needed)")
            continue

        # Load and merge meshes
        print(f"Merging {len(mesh_files)} mesh(es) from {subfolder_name}/")
        merged_mesh = trimesh.Trimesh()

        for mesh_file in sorted(mesh_files):
            mesh = trimesh.load(str(mesh_file))
            merged_mesh = trimesh.util.concatenate([merged_mesh, mesh])
        
        #added cleanup of merged mesh to prevent duplicate vertices/faces, overlapping geometry, etc.
        merged_mesh.merge_vertices()
        merged_mesh.process(validate=True)
        merged_mesh.remove_unreferenced_vertices()

        if merge_output:
            # Write merged mesh
            output_file = sub_path / f"{subfolder_name}.obj"
            merged_mesh.export(str(output_file))
            print(f"  Wrote merged mesh: {output_file}")
            merged_files[subfolder_name] = [str(output_file)]
        else:
            merged_files[subfolder_name] = [str(f) for f in sorted(mesh_files)]

    return merged_files
