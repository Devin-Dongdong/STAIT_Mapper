import os
import pymeshlab
import open3d as o3d


class Clean:
    """Simple mesh loader and visualizer."""

    def __init__(self):
        self.ms = pymeshlab.MeshSet()     

    def load(self, file_path):
        """Load OBJ/PLY file."""
        if not os.path.exists(file_path):
            print(f"File not found: {file_path}")
            return False
        self.ms.load_new_mesh(file_path)
        print(f"Loaded: {file_path}")
        return True

    def filter(self, filter_name, **params):
        """Apply a PyMeshLab filter. Example: world.filter('meshing_remove_duplicate_vertices')"""
        try:
            self.ms.apply_filter(filter_name, **params)
            print(f"Applied: {filter_name}")
            return True
        except Exception as e:
            print(f"Error: {e}")
            return False

    def save(self, output_path):
        """Save mesh."""
        if self.ms.number_meshes() == 0:
            print("No mesh loaded")
            return
        self.ms.save_current_mesh(output_path + '.glb')
        print(f"Saved: {output_path}")

    def view(self):
        """Visualize in Open3D."""
        if self.ms.number_meshes() == 0:
            print("No mesh loaded")
            return

        m = self.ms.current_mesh()
        mesh = o3d.geometry.TriangleMesh()
        mesh.vertices = o3d.utility.Vector3dVector(m.vertex_matrix())
        mesh.triangles = o3d.utility.Vector3iVector(m.face_matrix())
        mesh.compute_vertex_normals()
        mesh.paint_uniform_color([0.7, 0.7, 0.7])

        o3d.visualization.draw_geometries([mesh])


if __name__ == '__main__':
    clean_and_visualize = Clean()
'''
Pipeline Overview in steps
1. Ingestion - Open3D
2. Fusion - Open3D
3. Meshing
4. Semantic Segmentation (category labeling) - open3D-ML
5. Cleaning - PyMeshLab
    5.1 - Decimation
    5.2 - Hole Filling
6. Export to GLB
'''
    

    # Load your OBJ file
clean_and_visualize.load('/Users/david/Documents/Capstone/stait-core/Wrangling/Python/examples/1_28_2026.glb')

# Apply filters you want (uncomment to use)
clean_and_visualize.filter('meshing_remove_duplicate_vertices')
clean_and_visualize.filter('meshing_repair_non_manifold_edges')

# View
clean_and_visualize.view()

# Save
# world.save('output.ply')
