# Four Pipelines
## Each pipeline depends on the type of data we are ingesting 
1. Geometric (OBJ/PLY) Pipeline: Fuses fragmented 3D files using world anchors or ICP alignment into a single, clean, and normalized master mesh.

2. Sensor (RGB-D) Pipeline: Integrates raw color and depth frames into a TSDF volume to reconstruct measurement-accurate surfaces before they are simplified.

3. Visual (Photo/Video) Pipeline: Uses AI-driven NeRF or Photogrammetry (SfM) to estimate camera poses and extract 3D geometry from standard 2D imagery.

4. Real-Time (OpenXR) Pipeline: Streams live spatial data, anchors, and gaze rays directly from a physical headset to build and analyze the world as it's being scanned.