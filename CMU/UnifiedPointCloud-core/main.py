# main.py
'''Main pipeline to process various 3D data types and unify them into a point cloud.'''

import json
from pathlib import Path
from utils.file_finder import find_world_files
from core.dispatcher import ProcessorDispatcher
from core.world import World

def main():
    """Run the UnifiedPointCloud pipeline from config and export outputs.

    Loads config.json, discovers inputs under World/, dispatches processors by
    data type, merges all point clouds into one, and writes outputs specified
    in desired_output.
    """
    # Find World directory (sibling to this script's directory)
    script_dir = Path(__file__).parent  # UnifiedPointCloud-core/
    world_dir = script_dir.parent / "World"

    if not world_dir.exists():
        raise FileNotFoundError(
            f"World directory not found at {world_dir}.\n"
            f"Please create it and populate with data according to preprocessing requirements."
        )

    # Load config
    config_path = script_dir / "config.json"
    with open(config_path, 'r', encoding="utf-8") as f:
        config = json.load(f)

    # Always expect data_type.selected as a list
    data_types = config['data_type']['selected']
    files_by_type = find_world_files(str(world_dir), data_types)

    # Process each data type and aggregate in World
    world = World(name="unified_scene")

    for data_type in data_types:
        if data_type in files_by_type and files_by_type[data_type]:
            print(f"\nProcessing {data_type}...")
            config_copy = config.copy()
            config_copy['data_type'] = data_type  # String for dispatcher

            upc = ProcessorDispatcher.dispatch(files_by_type[data_type], config_copy)
            world.add_point_cloud(data_type, upc)

    # Merge all point clouds
    merged_upc = world.merge_all()

    # Always expect desired_output.selected as a list
    output_formats = config['desired_output']['selected']

    # Export in all requested formats
    output_dir = script_dir / "output"
    output_dir.mkdir(exist_ok=True)

    # TODO: Modify with actual export methods and metadata handling for segmentation/labels, etc.
    # Need to be able to export unified or separate files depending on the desired output format.
    for output_format in output_formats:
        if output_format == 'point_cloud':
            output_path = output_dir / 'unified_pointcloud.ply'
            merged_upc.export_ply(str(output_path))
            print(f"Exported point cloud to {output_path}")

        elif output_format == 'labeled_point_cloud':
            output_path = output_dir / 'labeled_pointcloud.ply'
            # TODO: Apply labels from metadata and export
            merged_upc.export_ply(str(output_path))
            print(f"Exported labeled point cloud to {output_path}")

        elif output_format == 'glTF':
            output_path = output_dir / 'unified_mesh.gltf'
            merged_upc.export_gltf(str(output_path))
            print(f"Exported glTF to {output_path}")

        elif output_format == 'glb':
            output_path = output_dir / 'unified_mesh.glb'
            merged_upc.export_glb(str(output_path))
            print(f"Exported GLB to {output_path}")

    print(f"\nDone! Merged scene: {merged_upc}")

if __name__ == "__main__":
    main()
