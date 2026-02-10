import open3d as o3d
import os
from export_meshes import Export

class World:
    def __init__(self):
        print("World class initialized.")
        self.export = Export()

    def show_menu(self):
        print("\n Menu. ")
        print("\n 1. Ingest Data ")
        print("\n 2. Semantically Label ")
        print("\n 3. Exporting Meshes ")
        print("\n 4. Push to Actor")

        choice = input("\n Selection: ")

        match choice:
            case "1":
                print("\n 1. Ingest Data Class ")
            case "2":
                print("\n Label Class")
            case "3":
                self.export.display()
            case "4":
                print("\n Exporting...")

if __name__ == "__main__":
    main_instance = World()
    main_instance.show_menu()