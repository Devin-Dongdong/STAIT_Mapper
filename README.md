# STAIT Python Pipeline — 3D Semantic Segmentation + DBSCAN Instance Extraction - Overview

----------------------------------------------------------------------------------------------------------------------------------

## This repository focuses specifically on the Python 3D scene processing pipeline, which performs:

✔ Unified 3D point cloud construction

✔ Semantic segmentation using RandLA-Net (Open3D-ML)

✔ Per-point confidence estimation

✔ Per-class DBSCAN clustering

✔ Object-level bounding box extraction (AABB + OBB)

✔ Structured world-layer export for downstream systems (e.g., STAIT-Mapper)

The goal of this pipeline is to transform raw 3D scene data into structured, object-level representations suitable for spatial analytics and world-layer integration.

## Why This Pipeline Exists

**While many MR and robotics frameworks exist, none we identified fully support:**

Multi-agent integration (humans and robots)

Mixed-reality HMD pipelines

Eye-tracking integration

Heterogeneous sensor fusion (RGB-D, IMU, LiDAR, 3D gaze)

Structured world-layer export


## System Requirements:

Python 3.10 (recommended)

Linux (RandLA-Net ML) / macOS / Windows

16GB RAM recommended for large point clouds

Optional: CUDA-compatible GPU (for faster inference)

---------------------------------------------------------------------------------------------------------------------------------

## Installation

1. **Clone the Repository**
git clone <YOUR_REPO_URL>
cd <YOUR_REPO_FOLDER>

2. **Create a Virtual Environment (Strongly Recommended)**
Linux / macOS
python3 -m venv .venv_o3dml
source .venv_o3dml/bin/activate
Windows (PowerShell)
python -m venv .venv_o3dml
.\.venv_o3dml\Scripts\Activate.ps1

Upgrade pip:
python -m pip install --upgrade pip wheel setuptools

3. **Install Dependencies**

If a requirements.txt is provided:
pip install -r requirements.txt
Otherwise install core dependencies:
pip install numpy psutil trimesh opencv-python open3d

4. **Install Compatible PyTorch (Important)**

## Open3D-ML (Torch backend) requires a specific PyTorch version.

**If you encounter:**
Version mismatch: Open3D needs PyTorch X.Y.*, but version Z is installed
Reinstall the required version:
pip uninstall torch torchvision torchaudio -y
pip install torch==2.2.2 torchvision==0.17.2 torchaudio==2.2.2
Verify installation:

python -c "import torch; import open3d.ml.torch as ml3d; print(torch.__version__)"

If no error appears, your environment is correctly configured.

---------------------------------------------------------------------------------------------------------------------------------

## Project Structure
        repo_root/
        │
        ├── CMU/
        │   └── World/
        │       └── Area_3_PLY/        # Input PLY world data
        │
        ├── models/
        │   └── randlanet_s3dis_202201071330utc.pth
        │
        ├── output/                    # Generated trace and clustering outputs
        │
        ├── DBSCAN_clustering.py       # Full segmentation + clustering pipeline
        ├── SemanticSegmentation_S3DIS.py
        └── README.md

---------------------------------------------------------------------------------------------------------------------------------

## Pipeline Data Flow
        Raw .ply Files
                ↓
        Unified Point Cloud (XYZ + RGB)
                ↓
        RandLA-Net Semantic Segmentation
                ↓
        Per-Point Labels + Confidence
                ↓
        Per-Class DBSCAN Clustering
                ↓
        Object-Level Instances
                ↓
        Bounding Boxes + Object Confidence

----------------------------------------------------------------------------------------------------------------------------------

# Data Format Details

## Segmentation Input Format
**Open3D-ML expects a dictionary structured as:**

data = {
    "point": (N, 3) float32,   # XYZ coordinates
    "feat":  (N, 3) float32,   # RGB normalized to [0,1]
    "label": (N,) int32        # Dummy labels (required in some builds)
}

Note: Even during inference, some Open3D-ML builds require the label field.
Dummy labels are provided when necessary.

## Segmentation Output

**Typical inference returns:**

result["predict_labels"]   # (N,) int32
result["predict_probs"]    # (N, C) optional

Per-point confidence is computed as:

confidence = max softmax probability per point
Unified Output Matrix

**After segmentation, results are merged:**

after_mat = np.concatenate(
    [xyz, rgb255, pred[:, None], confidence[:, None]],
    axis=1
)

Each row contains:

x y z r g b pred_label confidence

All matrices in this pipeline are NumPy arrays.

DBSCAN Instance Extraction

Clustering is performed per semantic class.

For each class c:

candidate_points = xyz[pred == c]

DBSCAN is applied:

labels = pcd.cluster_dbscan(
    eps=DBSCAN_EPS,
    min_points=DBSCAN_MIN_POINTS
)

Noise points are labeled -1.

## Object-Level Extraction

**For each detected cluster:**

1️⃣ Axis-Aligned Bounding Box (AABB)

min XYZ

max XYZ

2️⃣ Oriented Bounding Box (OBB)

center

extent

rotation

3️⃣ Object-Level Confidence

If per-point confidence exists:

object_confidence = mean(cluster_point_confidence)

Otherwise, a fallback size-based heuristic is used.

**Running the Full Pipeline**
1️⃣ Verify Model Checkpoint
ls models/randlanet_s3dis_202201071330utc.pth
2️⃣ Run Segmentation + DBSCAN
python DBSCAN_clustering.py
3️⃣ Inspect Output
output/DBSCAN_PIPELINE_TRACE.txt

---------------------------------------------------------------------------------------------------------------------------------

## The trace file contains:

Raw input matrix

Segmentation output matrix

Class distribution statistics

DBSCAN clustering results per class

AABB and OBB parameters

Object-level confidence estimates

DBSCAN Configuration

**Inside DBSCAN_clustering.py:**

DBSCAN_EPS = 0.30
DBSCAN_MIN_POINTS = 20
MIN_CLUSTER_SIZE = 100
Parameter Tuning

## If all points become noise:

Increase DBSCAN_EPS
Lower DBSCAN_MIN_POINTS
If too many small clusters appear:
Increase MIN_CLUSTER_SIZE

⚠ Always verify coordinate scaling:

Data in meters → smaller eps
Data in centimeters → larger eps
Common Errors and Fixes
Open3D-ML Version Mismatch

Install the PyTorch version required by Open3D.

KeyError: 'label'

Some builds require labels during inference.

**Add dummy labels:**

data["label"] = np.zeros((N,), dtype=np.int32)
DBSCAN Returns 0 Clusters

This is usually a parameter scaling issue.

**Adjust:**

DBSCAN_EPS

DBSCAN_MIN_POINTS

MIN_CLUSTER_SIZE

Verify coordinate units.