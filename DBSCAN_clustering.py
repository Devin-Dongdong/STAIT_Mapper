#!/usr/bin/env python3
"""
DBSCAN_from_segmentation_output.py

Takes the OUTPUT of your semantic segmentation step and runs DBSCAN clustering.

Input (recommended):
  segmentation_output.npz saved by the segmentation script, containing:
    after_mat (N,8): [x y z r g b pred_label confidence]
    xyz (N,3)
    pred (N,)
    confidence (N,)

DBSCAN runs per predicted class_id, producing instance clusters + bounding boxes.

Outputs:
  output/DBSCAN_FROM_SEGMENTATION_TRACE.txt
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import open3d as o3d


# =============================================================================
# RELATIVE PATH CONFIG
# =============================================================================
ROOT = Path(__file__).resolve().parent

# This is produced by your successful segmentation script
NPZ_IN = ROOT / "segmentation_output.npz"

OUT_DIR = ROOT / "output"
OUT_FILE = OUT_DIR / "DBSCAN_FROM_SEGMENTATION_TRACE.txt"

NUM_CLASSES = 13

# DBSCAN parameters (tune)
DBSCAN_EPS = 0.20
DBSCAN_MIN_POINTS = 20
MIN_CLUSTER_SIZE = 100

S3DIS_CLASSES_13 = [
    "ceiling", "floor", "wall", "beam", "column", "window", "door",
    "table", "chair", "sofa", "bookcase", "board", "clutter"
]


# =============================================================================
# Pretty logging helpers
# =============================================================================
def write_section(f, title: str) -> None:
    f.write("\n" + "=" * 90 + "\n")
    f.write(title + "\n")
    f.write("=" * 90 + "\n")


# =============================================================================
# DBSCAN + cluster summaries
# =============================================================================
def dbscan_cluster_points(pts: np.ndarray, eps: float, min_points: int) -> np.ndarray:
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64))
    labels = np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )
    return labels


def summarize_clusters(
    pts: np.ndarray,
    conf: np.ndarray,
    cluster_labels: np.ndarray,
    class_id: int,
    min_cluster_size: int,
) -> Tuple[List[Dict], List[Dict]]:
    raw_clusters: List[Dict] = []
    kept_clusters: List[Dict] = []

    if cluster_labels.size == 0 or cluster_labels.max() < 0:
        return raw_clusters, kept_clusters

    n_clusters = int(cluster_labels.max() + 1)

    for cid in range(n_clusters):
        idx = np.where(cluster_labels == cid)[0]
        if idx.size == 0:
            continue

        c_pts = pts[idx]
        c_conf = conf[idx]

        # AABB
        aabb_min = c_pts.min(axis=0)
        aabb_max = c_pts.max(axis=0)

        # OBB
        c_pcd = o3d.geometry.PointCloud()
        c_pcd.points = o3d.utility.Vector3dVector(c_pts.astype(np.float64))
        obb = c_pcd.get_oriented_bounding_box()
        obb_center = np.asarray(obb.center)
        obb_extent = np.asarray(obb.extent)

        # Cluster confidence = mean of per-point confidence if available
        if np.any(np.isfinite(c_conf)):
            box_conf = float(np.nanmean(c_conf))
            conf_source = "mean(per-point confidence)"
        else:
            box_conf = float(min(1.0, idx.size / 2000.0))
            conf_source = "size heuristic"

        d = {
            "class_id": int(class_id),
            "class_name": S3DIS_CLASSES_13[class_id] if 0 <= class_id < len(S3DIS_CLASSES_13) else "unknown",
            "cluster_id": int(cid),
            "num_points": int(idx.size),
            "confidence": box_conf,
            "confidence_source": conf_source,
            "aabb_min": aabb_min.tolist(),
            "aabb_max": aabb_max.tolist(),
            "obb_center": obb_center.tolist(),
            "obb_extent": obb_extent.tolist(),
        }
        raw_clusters.append(d)
        if idx.size >= min_cluster_size:
            kept_clusters.append(d)

    return raw_clusters, kept_clusters


# =============================================================================
# Load segmentation output
# =============================================================================
def load_segmentation_npz(npz_path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Returns:
      xyz: (N,3) float32
      pred: (N,) int32
      conf: (N,) float32
    """
    if not npz_path.exists():
        raise FileNotFoundError(
            f"Missing {npz_path}\n"
            f"Run your segmentation script first to generate segmentation_output.npz"
        )

    z = np.load(npz_path, allow_pickle=False)

    if "after_mat" in z:
        after_mat = z["after_mat"]
        xyz = after_mat[:, 0:3].astype(np.float32)
        pred = after_mat[:, 6].astype(np.int32)
        conf = after_mat[:, 7].astype(np.float32)
        return xyz, pred, conf

    # fallback if you saved separate arrays only
    xyz = z["xyz"].astype(np.float32)
    pred = z["pred"].astype(np.int32)
    conf = z["confidence"].astype(np.float32)
    return xyz, pred, conf


# =============================================================================
# Main
# =============================================================================
def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    xyz, pred, conf = load_segmentation_npz(NPZ_IN)
    n = xyz.shape[0]

    uniq, cnt = np.unique(pred, return_counts=True)
    dist = {int(u): int(c) for u, c in zip(uniq, cnt)}

    per_class_raw: Dict[int, List[Dict]] = {}
    per_class_kept: Dict[int, List[Dict]] = {}

    # DBSCAN per class
    for class_id in range(NUM_CLASSES):
        mask = (pred == class_id)
        pts_c = xyz[mask]
        conf_c = conf[mask]

        if pts_c.shape[0] < DBSCAN_MIN_POINTS:
            per_class_raw[class_id] = []
            per_class_kept[class_id] = []
            continue

        labels = dbscan_cluster_points(pts_c, eps=DBSCAN_EPS, min_points=DBSCAN_MIN_POINTS)
        raw_clusters, kept_clusters = summarize_clusters(
            pts=pts_c,
            conf=conf_c,
            cluster_labels=labels,
            class_id=class_id,
            min_cluster_size=MIN_CLUSTER_SIZE,
        )
        per_class_raw[class_id] = raw_clusters
        per_class_kept[class_id] = kept_clusters

    # Write trace
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write("DBSCAN FROM SEGMENTATION OUTPUT (NO ML)\n")
        f.write(f"npz_in:     {NPZ_IN}\n")
        f.write(f"N points:   {n:,}\n")
        f.write(f"DBSCAN: eps={DBSCAN_EPS} min_points={DBSCAN_MIN_POINTS} min_cluster_size={MIN_CLUSTER_SIZE}\n\n")

        write_section(f, "0) CLASS IDs (0..12)")
        for i, name in enumerate(S3DIS_CLASSES_13):
            f.write(f"{i:02d} -> {name}\n")

        write_section(f, "1) Pred distribution (counts)")
        for i in range(NUM_CLASSES):
            f.write(f"  class {i:02d} ({S3DIS_CLASSES_13[i]}): {dist.get(i, 0):,}\n")

        write_section(f, "2) DBSCAN RESULTS (clusters -> object instances)")
        for class_id in range(NUM_CLASSES):
            name = S3DIS_CLASSES_13[class_id]
            write_section(f, f"Class {class_id} ({name})")

            m = int(dist.get(class_id, 0))
            f.write(f"candidate points (pred_label == {class_id}): {m:,}\n")

            raw_clusters = per_class_raw.get(class_id, [])
            kept_clusters = per_class_kept.get(class_id, [])

            if m == 0:
                f.write("No candidate points.\n")
                continue

            if len(raw_clusters) == 0:
                f.write("DBSCAN produced 0 clusters (all points may be noise or too sparse).\n")
                f.write("Try increasing eps or lowering min_points.\n")
                continue

            f.write(f"\nRAW clusters found: {len(raw_clusters)}\n")
            for d in raw_clusters[:50]:
                f.write(f"- cluster_id={d['cluster_id']} points={d['num_points']}\n")
                f.write(f"  confidence={d['confidence']:.4f} ({d['confidence_source']})\n")
                f.write(f"  AABB min={d['aabb_min']} max={d['aabb_max']}\n")
                f.write(f"  OBB  center={d['obb_center']} extent={d['obb_extent']}\n\n")

            f.write(f"\nKEPT detections (clusters >= {MIN_CLUSTER_SIZE} points): {len(kept_clusters)}\n")
            if len(kept_clusters) == 0:
                f.write("All clusters were smaller than MIN_CLUSTER_SIZE.\n")

    print("✅ Done. Wrote trace to:")
    print(f"  {OUT_FILE}")


if __name__ == "__main__":
    main()