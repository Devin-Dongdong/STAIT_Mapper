# main.py
'''Main pipeline to process various 3D data types and unify them into a point cloud.'''

import json
from pathlib import Path
from utils.file_finder import find_world_files
from core.dispatcher import ProcessorDispatcher
from core.world import World
from utils import exporter

def main():
    """Run the UnifiedPointCloud pipeline from config and export outputs."""

    # Find World directory
    script_dir = Path(__file__).parent
    world_dir = script_dir.parent / "World"

    if not world_dir.exists():
        raise FileNotFoundError(
            f"World directory not found at {world_dir}.\n"
            f"Please create it and populate with data."
        )

    # Load config
    config_path = script_dir / "config.json"
    with open(config_path, 'r', encoding="utf-8") as f:
        config = json.load(f)

    data_types = config['data_type']['selected']
    output_formats = config['desired_output']['selected']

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

    # Merge all point clouds
    merged_upc = world.merge_all()

    # Setup output directory
    output_dir = script_dir / "output"
    output_dir.mkdir(exist_ok=True)

    # Export based on config
    for output_format in output_formats:
        if output_format == 'point_cloud':
            output_path = output_dir / 'unified_pointcloud.ply'
            exporter.export_ply(merged_upc, output_path)

        elif output_format == 'labeled_point_cloud':
            # TODO: Run ML inference to create LabeledPointCloud
            # For now, warn user
            print("Warning: labeled_point_cloud requires ML inference (not yet implemented)")
            # labeled_upc = run_ml_inference(merged_upc)
            # output_path = output_dir / 'labeled_pointcloud.ply'
            # exporter.export_labeled_ply(labeled_upc, output_path)

        elif output_format == 'glTF':
            output_path = output_dir / 'unified_mesh.gltf'
            exporter.export_gltf(merged_upc, output_path)

        elif output_format == 'glb':
            output_path = output_dir / 'unified_mesh.glb'
            exporter.export_glb(merged_upc, output_path)

    print(f"\nDone! Merged scene: {merged_upc}")

if __name__ == "__main__":
    main()
