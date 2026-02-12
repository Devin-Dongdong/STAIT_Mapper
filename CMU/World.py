import open3d as o3d
import os
import sys

class World:
    def __init__(self):
        print("World class initialized.")

    def show_menu(self):
        print("\n Menu. ")
        print("\n 1. Ingest Data ")
        print("\n 2. Semantically Label ")
        print("\n 3. Standardize")
        print("\n 4. Push to Actor")

        choice = input("\n Selection: ")

        match choice:
            case "1":
                print("\n 1. Ingest Data Class ")
            case "2":
                print("\n Label Class")
            case "3":
                print("\n Standardize")
            case "4":
                print("\n Exporting...")

if __name__ == "__main__":
    main_instance = World()
    main_instance.show_menu()