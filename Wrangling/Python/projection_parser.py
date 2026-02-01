import os
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

"""
ProjectionPsiParser: Currently extracts raw numerical values following a timestamp. 
It is designed to be "universal," but currently assumes a simple list of floats. 
For spatial alignment, it must be improved to specifically identify 16-value blocks as $4 \times 4$ transformation matrices.

RectanglesParser: Extracts "Ground Truth" planes (like floors and walls) from Rectangles.txt. 
It groups 12 floating-point values into four 3D points $(X, Y, Z)$ to define surface boundaries.

ColliderMeshParser: A file-system crawler that navigates the ColliderMeshes directory. 
It parses .obj files to extract vertex coordinates and face indices, converting them into NumPy arrays for efficient processing.

IntegratedAnalyzer: The "Sync Engine." It uses a Nearest-Neighbor approach to find the closest matching data points 
across different streams within a 10-second window.
"""


class ProjectionPsiParser:
    def __init__(self, psi_file_path):
        self.psi_file_path = psi_file_path
        self.data = {}

    def parse(self):
        """Parse the projection_psi file and extract metrics per timestamp."""
        with open(self.psi_file_path, "r") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 3:  # timestamp + at least 2 values
                    continue  # skip malformed lines
                timestamp = int(parts[0])
                # Extract all values after timestamp (appears to be 2 values: x, y coordinates)
                metrics = [float(x) for x in parts[1:]]
                self.data[timestamp] = metrics
        return self.data


class RectanglesParser:
    def __init__(self, rectangles_file_path):
        self.rectangles_file_path = rectangles_file_path
        self.rectangles = []

    def parse(self):
        """Parse rectangles.txt to extract rectangle definitions."""
        with open(self.rectangles_file_path, "r") as f:
            for line in f:
                parts = line.strip().split()
                if (
                    len(parts) < 13
                ):  # timestamp + at least 12 values (4 points × 3 coords)
                    continue  # skip malformed lines
                timestamp = int(parts[0])
                # Each rectangle appears to have 4 points (12 values: x,y,z for each point)
                # Sometimes there are NaN values separating sections
                coords = []
                for val in parts[1:]:
                    if val.lower() != "nan":
                        try:
                            coords.append(float(val))
                        except ValueError:
                            continue

                # Group into rectangles of 4 points (12 values each)
                if len(coords) >= 12:
                    rectangles = []
                    for i in range(0, len(coords) - 11, 12):  # step by 12 values
                        rect_points = []
                        for j in range(4):  # 4 points per rectangle
                            x = coords[i + j * 3]
                            y = coords[i + j * 3 + 1]
                            z = coords[i + j * 3 + 2]
                            rect_points.append([x, y, z])
                        rectangles.append(np.array(rect_points))

                    self.rectangles.append((timestamp, rectangles))
        return self.rectangles


class ColliderMeshParser:
    def __init__(self, collider_meshes_dir):
        self.collider_meshes_dir = collider_meshes_dir
        self.meshes = {}

    def parse(self):
        """Parse all collider mesh .obj files."""
        if not os.path.exists(self.collider_meshes_dir):
            return self.meshes

        for timestamp_dir in os.listdir(self.collider_meshes_dir):
            timestamp_path = os.path.join(self.collider_meshes_dir, timestamp_dir)
            if os.path.isdir(timestamp_path):
                try:
                    timestamp = int(timestamp_dir)
                    mesh_files = [
                        f for f in os.listdir(timestamp_path) if f.endswith(".obj")
                    ]

                    timestamp_meshes = []
                    for mesh_file in mesh_files:
                        mesh_path = os.path.join(timestamp_path, mesh_file)
                        vertices, faces = self._parse_obj_file(mesh_path)
                        if vertices:
                            timestamp_meshes.append(
                                {
                                    "vertices": np.array(vertices),
                                    "faces": np.array(faces) if faces else None,
                                    "filename": mesh_file,
                                }
                            )

                    if timestamp_meshes:
                        self.meshes[timestamp] = timestamp_meshes

                except ValueError:
                    continue  # skip non-timestamp directories

        return self.meshes

    def _parse_obj_file(self, obj_path):
        """Parse a single .obj file to extract vertices and faces."""
        vertices = []
        faces = []

        with open(obj_path, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith("v "):
                    # Vertex line: v x y z
                    parts = line.split()
                    if len(parts) >= 4:
                        vertices.append(
                            [float(parts[1]), float(parts[2]), float(parts[3])]
                        )
                elif line.startswith("f "):
                    # Face line: f v1 v2 v3 ...
                    parts = line.split()
                    if len(parts) >= 4:
                        # Convert to 0-based indexing and take first 3 vertices of face
                        face_indices = []
                        for part in parts[1:4]:  # Only take first 3 vertices
                            # Handle format like "1/1/1" or just "1"
                            idx = (
                                int(part.split("/")[0]) - 1
                            )  # OBJ uses 1-based indexing
                            face_indices.append(idx)
                        faces.append(face_indices)

        return vertices, faces


class IntegratedAnalyzer:
    '''
    you can use scipy.spatial.KDTree to find the closest point on a mesh to a given "Projection" coordinate
    '''
    def __init__(self, psi_parser, rectangles_parser, collider_parser):
        self.psi_data = psi_parser.data
        self.rectangles_data = rectangles_parser.rectangles
        self.collider_data = collider_parser.meshes
        self.integrated_data = {}

    def integrate_data(self):
        """Integrate all data sources by finding closest timestamps."""
        self.integrated_data = {}

        psi_timestamps = sorted(self.psi_data.keys())
        rect_timestamps = sorted([ts for ts, _ in self.rectangles_data])
        collider_timestamps = sorted(self.collider_data.keys())

        print(f"Projection timestamps: {len(psi_timestamps)} entries")
        print(f"Rectangle timestamps: {len(rect_timestamps)} entries")
        print(f"Collider mesh timestamps: {len(collider_timestamps)} entries")

        # Use rectangle timestamps as the base since they seem most complete
        for rect_ts, rects in self.rectangles_data:
            data_entry = {"rectangles": rects}

            # Find closest projection timestamp
            if psi_timestamps:
                closest_psi_ts = min(psi_timestamps, key=lambda x: abs(x - rect_ts))
                time_diff_psi = abs(closest_psi_ts - rect_ts)
                if time_diff_psi < 10000000:  # Within 10 seconds
                    data_entry["projection"] = self.psi_data[closest_psi_ts]
                    data_entry["projection_time_diff"] = time_diff_psi
                    data_entry["closest_psi_timestamp"] = closest_psi_ts

            # Find closest collider mesh timestamp
            if collider_timestamps:
                closest_collider_ts = min(
                    collider_timestamps, key=lambda x: abs(x - rect_ts)
                )
                time_diff_collider = abs(closest_collider_ts - rect_ts)
                if time_diff_collider < 10000000:  # Within 10 seconds will need to be more prescise 
                    data_entry["collider_meshes"] = self.collider_data[
                        closest_collider_ts
                    ]
                    data_entry["collider_time_diff"] = time_diff_collider
                    data_entry["closest_collider_timestamp"] = closest_collider_ts

            self.integrated_data[rect_ts] = data_entry

        return self.integrated_data

    def visualize_timestamp(self, timestamp, save_path=None):
        """Create a 3D visualization for a specific timestamp."""
        if timestamp not in self.integrated_data:
            print(f"No data found for timestamp {timestamp}")
            return

        data = self.integrated_data[timestamp]

        fig = plt.figure(figsize=(12, 8))
        ax = fig.add_subplot(111, projection="3d")

        # Plot rectangles as wireframes
        if "rectangles" in data:
            for i, rect in enumerate(data["rectangles"]):
                # Plot rectangle outline
                rect_closed = np.vstack([rect, rect[0]])  # Close the rectangle
                ax.plot(
                    rect_closed[:, 0],
                    rect_closed[:, 1],
                    rect_closed[:, 2],
                    "b-",
                    linewidth=2,
                    label=f"Floor Rectangle {i+1}" if i == 0 else "",
                )

        # Plot collider meshes as point clouds
        if "collider_meshes" in data:
            for i, mesh in enumerate(data["collider_meshes"]):
                vertices = mesh["vertices"]
                if len(vertices) > 0:
                    ax.scatter(
                        vertices[:, 0],
                        vertices[:, 1],
                        vertices[:, 2],
                        c="red",
                        s=1,
                        alpha=0.6,
                        label=f"Collider Mesh {i+1}" if i == 0 else "",
                    )

        # Add projection point info (though we can't plot it in 3D space)
        title = f"3D Scene at Timestamp {timestamp}"
        if "projection" in data:
            proj_x, proj_y = data["projection"]
            title += f"\nProjection: ({proj_x:.1f}, {proj_y:.1f})"

        ax.set_title(title)
        ax.set_xlabel("X (meters)")
        ax.set_ylabel("Y (meters)")
        ax.set_zlabel("Z (meters)")
        ax.legend()
        ax.grid(True)

        # Set equal aspect ratio
        max_range = 10  # Default range
        if "rectangles" in data and data["rectangles"]:
            all_points = np.vstack(data["rectangles"])
            ranges = np.ptp(all_points, axis=0)  # peak-to-peak range
            max_range = np.max(ranges) * 0.5
            mid_x = (np.min(all_points[:, 0]) + np.max(all_points[:, 0])) * 0.5
            mid_y = (np.min(all_points[:, 1]) + np.max(all_points[:, 1])) * 0.5
            mid_z = (np.min(all_points[:, 2]) + np.max(all_points[:, 2])) * 0.5
            ax.set_xlim(mid_x - max_range, mid_x + max_range)
            ax.set_ylim(mid_y - max_range, mid_y + max_range)
            ax.set_zlim(mid_z - max_range, mid_z + max_range)

        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches="tight")
            print(f"Visualization saved to {save_path}")

        plt.show()


# Usage example
if __name__ == "__main__":
    # Paths based on your data structure
    base_path = "/Users/david/Documents/Capstone/DoD SAFE-CRlaaaA0btNpKDxs/Subject84SceneUnderstanding"
    psi_file = os.path.join(base_path, "projection_psi_638759925384.txt")
    floor_rectangles = os.path.join(
        base_path, "SceneUnderstanding", "Floor", "Rectangles.txt"
    )
    floor_colliders = os.path.join(
        base_path, "SceneUnderstanding", "Floor", "ColliderMeshes"
    )

    # Parse all data sources
    psi_parser = ProjectionPsiParser(psi_file)
    psi_data = psi_parser.parse()
    print(f"Parsed {len(psi_data)} projection timestamps")

    rect_parser = RectanglesParser(floor_rectangles)
    rects = rect_parser.parse()
    print(f"Parsed {len(rects)} floor rectangle entries")

    collider_parser = ColliderMeshParser(floor_colliders)
    colliders = collider_parser.parse()
    print(f"Parsed {len(colliders)} collider mesh timestamps")

    # Integrate and analyze
    analyzer = IntegratedAnalyzer(psi_parser, rect_parser, collider_parser)
    integrated = analyzer.integrate_data()

    print(f"\nIntegrated {len(integrated)} timestamps with multiple data sources")

    # Show summary for first integrated timestamp
    if integrated:
        first_ts = list(integrated.keys())[0]
        data = integrated[first_ts]
        print(f"\nFirst integrated timestamp {first_ts}:")
        print(f"  Rectangles: {len(data['rectangles'])}")
        if "projection" in data:
            print(
                f"  Projection: {data['projection']} (diff: {data['projection_time_diff']} μs)"
            )
        if "collider_meshes" in data:
            total_vertices = sum(
                len(mesh["vertices"]) for mesh in data["collider_meshes"]
            )
            print(
                f"  Collider meshes: {len(data['collider_meshes'])} files, {total_vertices} total vertices"
            )

        # Create visualization for first timestamp
        print("\nGenerating 3D visualization...")
        analyzer.visualize_timestamp(first_ts)
