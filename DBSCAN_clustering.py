#!/usr/bin/env python3
"""
DBSCAN_clustering.py
===================

Runs DBSCAN on the OUTPUT of UPC_to_RandLA_Net_points_labeling.py

Input NPZ (default):
  ./output/segmentation_output.npz
  containing:
    xyz (N,3) post-transform points
    pred (N,) predicted class id
    confidence (N,) per-point confidence

Key fix vs your crash:
- Oriented bounding box (OBB) can FAIL for degenerate (planar/linear/tiny) clusters.
- We now:
  - always compute AABB (safe)
  - try OBB; if Qhull/Open3D fails, we fall back and mark OBB_FAILED
  - optionally skip OBB if cluster is too small or nearly lower-dimensional

Outputs:
  ./output/DBSCAN_FROM_SEGMENTATION_TRACE.txt
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import open3d as o3d


# =============================================================================
# RELATIVE PATH CONFIG
# =============================================================================
ROOT = Path(__file__).resolve().parent
NPZ_IN = ROOT / "output" / "segmentation_output.npz"

OUT_DIR = ROOT / "output"
OUT_FILE = OUT_DIR / "DBSCAN_FROM_SEGMENTATION_TRACE.txt"

NUM_CLASSES = 13

# DBSCAN parameters (tune)
DBSCAN_EPS = 0.20
DBSCAN_MIN_POINTS = 20
MIN_CLUSTER_SIZE = 100

# OBB safety
MIN_POINTS_FOR_OBB = 30          # below this, OBB often unstable
MIN_AXIS_RANGE_FOR_OBB = 1e-4    # if a cluster is nearly flat/line, skip OBB

S3DIS_CLASSES_13 = [
    "ceiling", "floor", "wall", "beam", "column", "window", "door",
    "table", "chair", "sofa", "bookcase", "board", "clutter"
]


def write_section(f, title: str) -> None:
    f.write("\n" + "=" * 90 + "\n")
    f.write(title + "\n")
    f.write("=" * 90 + "\n")


def dbscan_cluster_points(pts: np.ndarray, eps: float, min_points: int) -> np.ndarray:
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64))
    labels = np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )
    return labels


def safe_obb_for_cluster(pts: np.ndarray) -> Tuple[Optional[List[float]], Optional[List[float]], str]:
    """
    Returns (obb_center, obb_extent, status)
      status:
        - OK
        - SKIP_TOO_FEW_POINTS
        - SKIP_DEGENERATE_RANGE
        - FAILED_EXCEPTION
    """
    if pts.shape[0] < MIN_POINTS_FOR_OBB:
        return None, None, "SKIP_TOO_FEW_POINTS"

    ranges = pts.max(axis=0) - pts.min(axis=0)
    if float(np.min(ranges)) < MIN_AXIS_RANGE_FOR_OBB:
        return None, None, "SKIP_DEGENERATE_RANGE"

    try:
        c_pcd = o3d.geometry.PointCloud()
        c_pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64))
        obb = c_pcd.get_oriented_bounding_box()
        center = np.asarray(obb.center, dtype=np.float64).tolist()
        extent = np.asarray(obb.extent, dtype=np.float64).tolist()
        return center, extent, "OK"
    except Exception:
        return None, None, "FAILED_EXCEPTION"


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

        # AABB (safe)
        aabb_min = c_pts.min(axis=0)
        aabb_max = c_pts.max(axis=0)

        # Cluster confidence = mean per-point confidence
        if np.any(np.isfinite(c_conf)):
            box_conf = float(np.nanmean(c_conf))
            conf_source = "mean(per-point confidence)"
        else:
            box_conf = float(min(1.0, idx.size / 2000.0))
            conf_source = "size heuristic"

        # OBB (safe / optional)
        obb_center, obb_extent, obb_status = safe_obb_for_cluster(c_pts)

        d = {
            "class_id": int(class_id),
            "class_name": S3DIS_CLASSES_13[class_id] if 0 <= class_id < len(S3DIS_CLASSES_13) else "unknown",
            "cluster_id": int(cid),
            "num_points": int(idx.size),
            "confidence": float(box_conf),
            "confidence_source": conf_source,
            "aabb_min": aabb_min.tolist(),
            "aabb_max": aabb_max.tolist(),
            "obb_center": obb_center,
            "obb_extent": obb_extent,
            "obb_status": obb_status,
        }
        raw_clusters.append(d)
        if idx.size >= min_cluster_size:
            kept_clusters.append(d)

    return raw_clusters, kept_clusters


def load_segmentation_npz(npz_path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not npz_path.exists():
        raise FileNotFoundError(
            f"Missing {npz_path}\n"
            f"Run UPC_to_RandLA_Net_points_labeling.py first to generate segmentation_output.npz"
        )

    z = np.load(npz_path, allow_pickle=True)

    if "after_mat" in z:
        after_mat = z["after_mat"]
        xyz = after_mat[:, 0:3].astype(np.float32)
        pred = after_mat[:, 6].astype(np.int32)
        conf = after_mat[:, 7].astype(np.float32)
        return xyz, pred, conf

    xyz = z["xyz"].astype(np.float32)
    pred = z["pred"].astype(np.int32)
    conf = z["confidence"].astype(np.float32)
    return xyz, pred, conf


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
        f.write("DBSCAN FROM SEGMENTATION OUTPUT\n")
        f.write(f"npz_in:     {NPZ_IN}\n")
        f.write(f"N points:   {n:,}\n")
        f.write(f"DBSCAN: eps={DBSCAN_EPS} min_points={DBSCAN_MIN_POINTS} min_cluster_size={MIN_CLUSTER_SIZE}\n")
        f.write(f"OBB: min_pts={MIN_POINTS_FOR_OBB} min_axis_range={MIN_AXIS_RANGE_FOR_OBB}\n\n")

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
            for d in raw_clusters[:80]:
                f.write(f"- cluster_id={d['cluster_id']} points={d['num_points']}\n")
                f.write(f"  confidence={d['confidence']:.4f} ({d['confidence_source']})\n")
                f.write(f"  AABB min={d['aabb_min']} max={d['aabb_max']}\n")
                f.write(f"  OBB  status={d['obb_status']} center={d['obb_center']} extent={d['obb_extent']}\n\n")

            f.write(f"\nKEPT detections (clusters >= {MIN_CLUSTER_SIZE} points): {len(kept_clusters)}\n")
            if len(kept_clusters) == 0:
                f.write("All clusters were smaller than MIN_CLUSTER_SIZE.\n")

    print("✅ Done. Wrote trace to:")
    print(f"  {OUT_FILE}")


if __name__ == "__main__":
    main()