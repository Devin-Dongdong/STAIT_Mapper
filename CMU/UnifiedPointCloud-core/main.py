# main.py
'''Main pipeline to process various 3D data types and unify them into a point cloud.'''

from pathlib import Path
from utils.file_finder import find_world_files
# from utils.exporter import export_ply, export_labeled_ply, export_gltf, export_glb
from utils.memory_check import validate_memory_requirements
from utils.config_loader import load_config  # ADD THIS
from core.dispatcher import ProcessorDispatcher
from core.world import World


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
    config = load_config(str(config_path))  # REPLACED: now uses config_loader

    # Memory check (now config exists)
    validate_memory_requirements(world_dir, config)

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
    print(f"World: {world}")
    for key in world.list_point_clouds():
        upc = world.get_point_cloud(key)
        print(f"\nScene: {key}")
        print(f"  Total points: {len(upc.pcd.points):,}")
        print(f"  Has colors: {upc.pcd.has_colors()}")
        print(f"  Has normals: {upc.pcd.has_normals()}")
        print("  Metadata:")
        for meta_key, value in upc.metadata.items():
            print(f"    {meta_key}: {value}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
