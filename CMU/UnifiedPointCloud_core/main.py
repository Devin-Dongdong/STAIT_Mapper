# main.py
'''Main pipeline to process various 3D data types and unify them into a point cloud.'''

import sys
import json
import numpy as np
import open3d as o3d
from pathlib import Path
from utils.file_finder import find_world_files
# from utils.exporter import export_ply, export_labeled_ply, export_gltf, export_glb
from utils.memory_check import validate_memory_requirements
from utils.config_loader import load_config
from core.dispatcher import ProcessorDispatcher
from core.world import World

def prompt_for_world_directory(default_path: Path) -> Path:
    """
    Prompt the user for the world directory path, with a default option.
    """
    print("\n" + "="*60)
    print("WORLD DIRECTORY SELECTION")
    print("="*60)
    print(f"Default: {default_path}")
    print("Press ENTER to use default, or enter a new path.")
    user_input = input("World directory path: ").strip()
    if user_input == "":
        chosen = default_path
    else:
        chosen = Path(user_input)
        if not chosen.is_absolute():
            chosen = (default_path.parent / chosen).resolve()
    if not chosen.exists() or not chosen.is_dir():
        print(f"Error: Directory '{chosen}' does not exist or is not a directory.")
        sys.exit(1)
    print(f"Using world directory: {chosen}")
    return chosen.resolve()

def main():
    """
    Run the UnifiedPointCloud pipeline from config and export outputs.
    """

    # Get script directory
    script_dir = Path(__file__).parent

    # Load and validate config
    try:
        config = load_config(str(script_dir / "config.json"))
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"Invalid configuration file: {e}")
        sys.exit(1)

    # Determine world directory
    world_path = config["world_directory"].get("path")
    if not world_path or not isinstance(world_path, str) or not world_path.strip():
        # Prompt user if not set or empty
        world_dir = prompt_for_world_directory(script_dir / "../World")
    else:
        world_dir = Path(world_path)
        if not world_dir.is_absolute():
            world_dir = (script_dir / world_dir).resolve()
        if not world_dir.exists() or not world_dir.is_dir():
            print(f"Error: Directory '{world_dir}' does not exist or is not a directory.")
            world_dir = prompt_for_world_directory(script_dir / "../World")

    # Memory check (now config exists)
    validate_memory_requirements(world_dir, config)

    data_types = config['data_type']['selected']
    # output_formats = config['desired_output']['selected']

    files_by_type = find_world_files(str(world_dir), data_types)

    # Process each data type
    world = World(name="unified_scene")

    for data_type in data_types:
        if data_type in files_by_type and files_by_type[data_type]:
            print(f"\nProcessing {data_type}...")
            config_copy = config.copy()
            config_copy['data_type'] = data_type

            upc = ProcessorDispatcher.dispatch(files_by_type[data_type], config_copy)
            world.add_point_cloud(data_type, upc)

    # Each data type is processed as separate scene
    print(f"\nProcessed {len(world.list_point_clouds())} scene(s):")
    for key in world.list_point_clouds():
        upc = world.get_point_cloud(key)
        print(f"  - {key}: {len(upc.pcd.points):,} points")

    # Setup output directory
    output_dir = script_dir / "output"
    output_dir.mkdir(exist_ok=True)

    # Export functions commented out until further development can be done.
    # Export based on config
    # for output_format in output_formats:
    #     if output_format == 'point_cloud':
    #         output_path = output_dir / 'unified_pointcloud.ply'
    #         export_ply(merged_upc, output_path)

    #     elif output_format == 'labeled_point_cloud':
    #         # TODO: Run ML inference to create LabeledPointCloud
    #         # For now, warn user
    #         print("Warning: labeled_point_cloud requires ML inference (not yet implemented)")
    #         # labeled_upc = run_ml_inference(merged_upc)
    #         # output_path = output_dir / 'labeled_pointcloud.ply'
    #         # export_labeled_ply(labeled_upc, output_path)

    #     elif output_format == 'glTF':
    #         output_path = output_dir / 'unified_mesh.gltf'
    #         export_gltf(merged_upc, output_path)

    #     elif output_format == 'glb':
    #         output_path = output_dir / 'unified_mesh.glb'
    #         export_glb(merged_upc, output_path)

    # print(f"\nDone! Merged scene: {merged_upc}")
    
    


    print(f"\n{'='*60}")
    print(f"{world}")
    print(f"{type(world)}")
    for key in world.list_point_clouds():
        upc = world.get_point_cloud(key)
        print(f"\nScene: {key}")
        print(f"  UPC type: {type(upc)}")
        print(f"  UPC PCD type: {type(upc.pcd)}")
        print(f"  Total points: {len(upc.pcd.points):,}")
        print(f"  Has colors: {upc.pcd.has_colors()}")
        print(f"  Has normals: {upc.pcd.has_normals()}")
        print(f"  Points array shape: {np.asarray(upc.pcd.points).shape}")
        print(f"{'='*60}")
        print(f"  Sample points [X Y Z] [R G B]:")
        print(f"{'='*60}")
        for i in range(5):
            print(f" {np.asarray(upc.pcd.points)[i]} "
                  f"{(np.asarray(upc.pcd.colors)[i] * 255).astype(int) if upc.pcd.has_colors() else ''}")
        print("  Metadata:")
        for meta_key, value in upc.metadata.items():
            print(f"    {meta_key}: {value}")
    print(f"{'='*60}")

    # o3d.visualization.draw_plotly([upc.pcd for upc in world.unified_point_clouds.values()], point_sample_factor=0.005)

    # geoms = [upc.pcd.cpu() for upc in world.unified_point_clouds.values()]  # <-- key change
    # if not geoms:
    #     print("Nothing to visualize.")
    # else:
    #     geoms = [g.voxel_down_sample(0.02) for g in geoms]  # optional but recommended
    #     o3d.visualization.draw(geoms)
        
    return world

if __name__ == "__main__":
    main()

