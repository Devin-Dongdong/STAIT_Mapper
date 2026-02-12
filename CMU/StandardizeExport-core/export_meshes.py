import open3d as o3d
from pathlib import Path
import numpy as np

class PointCloudProcessor:
    def __init__(self, input_dir, output_dir="./") -> str:
        self.input_path = Path(input_dir)
        self.output_path = Path(output_dir)
        """
        check if input and output directories were selected
        chooses current folder for output for default
        from docs.python.org
        This function can raise OSError and subclasses such as FileNotFoundError, PermissionError, and NotADirectoryError.
        """
        if not self.input_path.exists():
            raise FileNotFoundError("Please specify a directory")

        if not self.input_path.is_dir():
            raise NotADirectoryError(f"This {input_dir} is a file, not a directory")
        
        #makes output path if it doesnt exsist 
        self.output_path.mkdir(parents=True, exist_ok=True)

        # initilizes if the above two checks pass
        print("Data Loaded...")

    def load_cloud(self,data) -> o3d.geometry.PointCloud:
        '''This loads data into open 3D chooses auto based on file extention
        from open3d.org
        assigns to varible pcd'''
        #TODO 1 Figure this out
        try:
            pcd = o3d.io.read_point_cloud(data)
            if pcd.is_empty():
                print(f"File {data} is empty or not a valid Point Cloud")
            
        except FileNotFoundError:
            print(f"{data} not found")

        print(".")
        return pcd
        
    # def calculate_optimal_voxel(pcd, k=1):
    #     '''
    #     from open3d.org
    #     Function to compute the distance from a point to its nearest neighbor in the point cloud
    #     the output from this will go into voxel_down_sample
    #     compute_nearest_neighbor_distance'''
    #     #o3d.compute_nearest_neighbor_distance(pcd)

    def export_to_gltf():
        pass  

    def export_to_glb():
        pass

if __name__ == "__main__":
    processor = PointCloudProcessor(input_dir="../Sample_Data/Area_3_PLY",
                                    output_dir="../Sample_Data/Output_Folder")
    for file in processor.input_dir():
        processor.load_cloud(file.name)
    