#!/usr/bin/env python3
"""
Semantic segmentation on UnifiedPointCloud output (NO S3DIS dataset loader).

DATA TRACE (end-to-end):
========================

A) INPUT (before UnifiedPointCloud)
-----------------------------------
- Source files: .ply / .pcd / .xyz / .las (your find_world_files collects them)
- Each file typically contains:
  - XYZ: float (meters/mm/etc)
  - RGB: uint8 (0..255) OR float (0..1) depending on file
  - (optional) normals / extra attributes (ignored unless you load them)

B) OUTPUT of UnifiedPointCloud_core (before ML)
-----------------------------------------------
Object:
- world: core.world.World
- upc: core.unified_point_cloud.UnifiedPointCloud
- pcd: open3d.geometry.PointCloud OR open3d.cuda.pybind.geometry.PointCloud

PCD fields (Open3D):
- pcd.points : Vector3dVector (Nx3, float64 inside Open3D)
- pcd.colors : Vector3dVector (Nx3, float64, values in [0,1])
- pcd.normals: Vector3dVector (optional)

Metadata (example):
- upc.metadata["data_type"] = "point_cloud"
- upc.metadata["source_files"] = [...]
- upc.metadata["units"] = "cm"
- upc.metadata["coordinate_system"] = "STAIT"

C) ML INPUT (just before pipeline.run_inference)
------------------------------------------------
We convert Open3D to NumPy and sample:

- xyz  : np.ndarray, shape (N,3), dtype float32
- feat : np.ndarray, shape (N,3), dtype float32, values in [0,1]
- label: np.ndarray, shape (N,), dtype int32 (DUMMY)

The dict passed into Open3D-ML:
data = {
  "point": xyz,
  "feat": feat,
  "label": dummy_label
}

D) ML OUTPUT (after pipeline.run_inference)
-------------------------------------------
Common keys:
- result["predict_labels"] : (N,) predicted class id

Optional:
- result["predict_scores"] / ["logits"] / ["predict_probs"]

Confidence per point = max(softmax(class_scores))

E) FINAL OUTPUT ROWS
--------------------
[x y z r g b pred_label confidence]
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict

import numpy as np
import open3d.ml.torch as ml3d


# ------------------------------------------------------------
# CONFIG (relative paths)
# ------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent

# Your UnifiedPointCloud_core location
UPC_ROOT = PROJECT_ROOT / "CMU" / "UnifiedPointCloud_core"

# Cache model weights inside your repo (but auto-download if missing)
MODEL_DIR = PROJECT_ROOT / "Open3D-ML" / "model_zoo"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

CKPT_NAME = "randlanet_s3dis_202201071330utc.pth"
CKPT_PATH = MODEL_DIR / CKPT_NAME

MODEL_URL = f"https://storage.googleapis.com/open3d-releases/model-zoo/{CKPT_NAME}"

NUM_CLASSES = 13
MAX_POINTS = 200_000
RANDOM_SEED = 7

# ------------------------------------------------------------
# OUTPUTS (UPDATED: write everything into output/)
# ------------------------------------------------------------
OUT_DIR = PROJECT_ROOT / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_TXT = OUT_DIR / "unified_segmentation_trace_first20.txt"
OUT_NPZ = OUT_DIR / "segmentation_output.npz"


# ------------------------------------------------------------
# Import UPC
# ------------------------------------------------------------
sys.path.insert(0, str(UPC_ROOT))
import main as upc_main  # noqa: E402


# ------------------------------------------------------------
# Utilities
# ------------------------------------------------------------
def ensure_checkpoint() -> None:
    """Download checkpoint the first time if it's missing."""
    if CKPT_PATH.exists():
        print(f"✅ Checkpoint exists: {CKPT_PATH}")
        return

    print(f"⬇️  Downloading checkpoint:\n  {MODEL_URL}\n-> {CKPT_PATH}")
    urllib.request.urlretrieve(MODEL_URL, CKPT_PATH)
    print(f"✅ Download complete: {CKPT_PATH}")


def softmax_np(logits: np.ndarray) -> np.ndarray:
    logits = logits - np.max(logits, axis=-1, keepdims=True)
    exp = np.exp(logits)
    return exp / np.sum(exp, axis=-1, keepdims=True)


# ------------------------------------------------------------
# Build correct RandLA-Net (must match checkpoint)
# ------------------------------------------------------------
def build_pipeline() -> ml3d.pipelines.SemanticSegmentation:
    ensure_checkpoint()

    model = ml3d.models.RandLANet(
        num_classes=NUM_CLASSES,
        in_channels=6,
        num_layers=5,
        sub_sampling_ratio=[4, 4, 4, 4, 4],
        dim_output=[16, 64, 128, 256, 512],
        dim_features=8,
    )
    pipeline = ml3d.pipelines.SemanticSegmentation(model=model)
    pipeline.load_ckpt(str(CKPT_PATH))
    return pipeline


def compute_confidence(result: Dict[str, Any], n: int) -> np.ndarray:
    """
    Confidence per point = max softmax prob.
    Uses result keys if present, else returns all-ones.
    """
    confidence = np.ones((n,), dtype=np.float32)

    for key in ("predict_scores", "logits", "predict_probs", "predict_logits"):
        if key not in result:
            continue

        scores = np.asarray(result[key])
        if scores.ndim != 2:
            continue

        # If not already probabilities, softmax them
        if np.min(scores) < 0.0 or np.max(scores) > 1.0:
            probs = softmax_np(scores)
        else:
            probs = scores

        confidence = np.max(probs, axis=1).astype(np.float32)
        return confidence

    return confidence


def main() -> None:
    # ----------------------------
    # 1) Run UnifiedPointCloud
    # ----------------------------
    world = upc_main.main()
    upc = world.get_point_cloud("point_cloud")
    pcd = upc.pcd

    xyz = np.asarray(pcd.points, dtype=np.float32)
    rgb01 = np.asarray(pcd.colors, dtype=np.float32)

    n_total = xyz.shape[0]

    # Random sampling for speed/memory
    if n_total > MAX_POINTS:
        rng = np.random.default_rng(RANDOM_SEED)
        idx = rng.choice(n_total, size=MAX_POINTS, replace=False)
        xyz = xyz[idx]
        rgb01 = rgb01[idx]

    n = xyz.shape[0]
    dummy_label = np.zeros((n,), dtype=np.int32)

    data = {
        "point": xyz,
        "feat": rgb01,        # (N,3) in [0,1]
        "label": dummy_label, # dummy only
    }

    # ----------------------------
    # 2) Run ML inference
    # ----------------------------
    pipeline = build_pipeline()
    result = pipeline.run_inference(data)

    pred = np.asarray(result["predict_labels"], dtype=np.int32)
    confidence = compute_confidence(result, n)

    # Build final row format:
    # [x y z r g b pred_label confidence]
    rgb255 = (rgb01 * 255.0).clip(0, 255).astype(np.float32)

    after_mat = np.concatenate(
        [xyz.astype(np.float32), rgb255, pred[:, None].astype(np.float32), confidence[:, None]],
        axis=1,
    ).astype(np.float32)

    # ----------------------------
    # 3) Save machine-readable output for clustering (NOW IN output/)
    # ----------------------------
    np.savez_compressed(
        OUT_NPZ,
        after_mat=after_mat,
        xyz=xyz.astype(np.float32),
        rgb01=rgb01.astype(np.float32),
        pred=pred.astype(np.int32),
        confidence=confidence.astype(np.float32),
    )

    # ----------------------------
    # 4) WRITE TRACE FILE (NOW IN output/)
    # ----------------------------
    with open(OUT_TXT, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("DATA TRACE DESCRIPTION\n")
        f.write("=" * 60 + "\n\n")
        f.write(__doc__)
        f.write("\n\n")

        f.write("=" * 60 + "\n")
        f.write("RUNTIME TRACE\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Checkpoint path: {CKPT_PATH}\n")
        f.write(f"Checkpoint exists: {CKPT_PATH.exists()}\n\n")
        f.write(f"Total original points: {n_total:,}\n")
        f.write(f"Sampled points: {n:,}\n\n")

        f.write(f"xyz: shape={xyz.shape}, dtype={xyz.dtype}\n")
        f.write(f"rgb01: shape={rgb01.shape}, dtype={rgb01.dtype}, range=[{rgb01.min():.3f}, {rgb01.max():.3f}]\n")
        f.write(f"pred: shape={pred.shape}, dtype={pred.dtype}\n")
        f.write(
            f"confidence: shape={confidence.shape}, dtype={confidence.dtype}, "
            f"range=[{float(np.min(confidence)):.3f}, {float(np.max(confidence)):.3f}]\n\n"
        )

        f.write("=" * 60 + "\n")
        f.write("FIRST 20 ROWS (AFTER ML)\n")
        f.write("columns: x y z r g b pred_label confidence\n")
        f.write("=" * 60 + "\n")

        np.savetxt(
            f,
            after_mat[:20],
            fmt="%.5f %.5f %.5f %.0f %.0f %.0f %.0f %.6f",
        )

    print("✅ Inference complete.")
    print("TXT trace written to:", OUT_TXT)
    print("NPZ saved to:", OUT_NPZ)


if __name__ == "__main__":
    main()