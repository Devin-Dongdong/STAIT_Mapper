#!/usr/bin/env python3
"""
DBSCAN_clustering.py
===================

Runs DBSCAN clustering on the output of ``UPC_to_RandLA_Net_points_labeling.py`` and
(optionally) returns grouped points per cluster in addition to writing a trace report.

Overview
--------
This script takes a semantically labeled point cloud (``xyz`` + ``pred`` + ``confidence``)
and runs DBSCAN **per semantic class** to produce "instance-like" clusters.

For each cluster, it computes:
- AABB (axis-aligned bounding box) — always safe.
- OBB (oriented bounding box) — attempted safely; may be skipped or fail without crashing.
- Cluster confidence — mean of the per-point confidences in that cluster.

Inputs
------
Default NPZ input:
    ./output/segmentation_output.npz

Expected arrays (standard layout):
    xyz : (N, 3) float32
        Point coordinates (post-transform).
    pred : (N,) int32
        Predicted semantic class id per point (0..12).
    confidence : (N,) float32
        Per-point confidence.

Compatibility layout:
    after_mat : (N, >=8)
        If present, the script reads:
        - xyz  = after_mat[:, 0:3]
        - pred = after_mat[:, 6]
        - conf = after_mat[:, 7]

Outputs
-------
1) Trace report (human readable):
    ./output/DBSCAN_FROM_SEGMENTATION_TRACE.txt

2) Optional in-memory return values (when importing and calling
   ``main(return_clusters=True)``):
    per_class_raw : Dict[int, List[Dict]]
        All DBSCAN clusters, grouped by semantic class id.
    per_class_kept : Dict[int, List[Dict]]
        Only clusters with ``num_points >= MIN_CLUSTER_SIZE``.

Cluster Dictionary Format
-------------------------
Each cluster is represented as a dictionary with (at minimum) these fields:

    {
      "class_id": int,
      "class_name": str,
      "cluster_id": int,
      "num_points": int,
      "confidence": float,
      "confidence_source": str,
      "aabb_min": [x, y, z],
      "aabb_max": [x, y, z],
      "obb_center": [x, y, z] or None,
      "obb_extent": [dx, dy, dz] or None,
      "obb_status": str,
      "points": np.ndarray (C, 3),   # optional, see include_points
      "indices": np.ndarray (C,),    # optional, see include_points
    }

Where Are the Grouped Points Stored?
------------------------------------
If ``include_points=True`` (default), each cluster dictionary stores grouped points in RAM:

- ``cluster_dict["points"]`` is a NumPy array of shape (C, 3) containing the points in
  that cluster.
- ``cluster_dict["indices"]`` is a NumPy array of shape (C,) giving the indices of those
  points *within the class-subset arrays* used for DBSCAN.

Important: these grouped points are **not written to disk by default**.
They exist only in memory and are available only if you keep the returned dictionaries
(e.g., by calling ``main(return_clusters=True)`` from another Python script).

Memory Layout of Returned Results
---------------------------------
After calling ``main(return_clusters=True)``, the returned structures look like:

    per_class_raw
     ├── 0  (ceiling)
     │    ├── cluster_dict_0
     │    ├── cluster_dict_1
     │    └── ...
     ├── 1  (floor)
     │    └── ...
     └── ...

Each ``cluster_dict`` contains (when include_points=True):

    cluster_dict
     ├── class_id
     ├── cluster_id
     ├── num_points
     ├── confidence
     ├── aabb_min
     ├── aabb_max
     ├── obb_center
     ├── obb_extent
     ├── obb_status
     ├── points   ← grouped points stored HERE (NumPy array)
     └── indices

What Exactly Is "points"?
-------------------------
Inside ``summarize_clusters()``, grouped points are created by:

    idx = np.where(cluster_labels == cid)[0]
    c_pts = pts[idx]

Meaning:
- ``pts`` is the class-specific point subset (only points where pred == class_id).
- ``idx`` selects the points belonging to the current DBSCAN cluster (cluster id = cid).
- ``c_pts`` (stored as ``cluster_dict["points"]``) is the grouped point array for that
  cluster with shape (C, 3).

Notes
-----
- Storing ``points`` for every cluster can increase RAM usage for large scenes.
  If memory becomes a problem, set ``include_points=False`` and store only
  ``indices`` or reconstruct clusters on demand from a per-point instance id array.

"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any, Union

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
    """Write a formatted section header into the trace report file."""
    f.write("\n" + "=" * 90 + "\n")
    f.write(title + "\n")
    f.write("=" * 90 + "\n")


def dbscan_cluster_points(pts: np.ndarray, eps: float, min_points: int) -> np.ndarray:
    """Run DBSCAN clustering on a set of 3D points using Open3D.

    Parameters
    ----------
    pts : np.ndarray
        Points of shape (M, 3).
    eps : float
        DBSCAN neighborhood radius.
    min_points : int
        Minimum neighbors required for a core point.

    Returns
    -------
    np.ndarray
        Labels of shape (M,), where values are:
        - 0..K-1 for cluster ids
        - -1 for noise
    """
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64))
    labels = np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )
    return labels


def safe_obb_for_cluster(pts: np.ndarray) -> Tuple[Optional[List[float]], Optional[List[float]], str]:
    """Compute an oriented bounding box (OBB) safely.

    Returns
    -------
    (obb_center, obb_extent, status)
        status is one of:
        - "OK"
        - "SKIP_TOO_FEW_POINTS"
        - "SKIP_DEGENERATE_RANGE"
        - "FAILED_EXCEPTION"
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
    include_points: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Summarize DBSCAN clusters into dictionaries and (optionally) include grouped points.

    Parameters
    ----------
    pts : np.ndarray
        Class-subset points, shape (M, 3).
    conf : np.ndarray
        Class-subset confidences, shape (M,).
    cluster_labels : np.ndarray
        DBSCAN labels for class-subset points, shape (M,).
    class_id : int
        Semantic class id.
    min_cluster_size : int
        Minimum cluster size for inclusion in kept_clusters.
    include_points : bool, default True
        If True, store grouped points and indices in each cluster dictionary.

    Returns
    -------
    raw_clusters : List[Dict[str, Any]]
        All clusters found (no size filtering). If include_points=True,
        each cluster dict contains:
          - "points": np.ndarray (C, 3) grouped points for that cluster
          - "indices": np.ndarray (C,) indices within the class-subset arrays
    kept_clusters : List[Dict[str, Any]]
        Clusters where num_points >= min_cluster_size (same dict format as raw_clusters).
    """
    raw_clusters: List[Dict[str, Any]] = []
    kept_clusters: List[Dict[str, Any]] = []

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

        d: Dict[str, Any] = {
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

        if include_points:
            # Grouped points for this cluster stored IN MEMORY (RAM):
            #   - d["points"]  : (C,3) NumPy array of the cluster's points
            #   - d["indices"] : (C,)  indices within the class-subset pts/conf arrays
            d["points"] = c_pts
            d["indices"] = idx

        raw_clusters.append(d)
        if idx.size >= min_cluster_size:
            kept_clusters.append(d)

    return raw_clusters, kept_clusters


def load_segmentation_npz(npz_path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load segmentation output from NPZ."""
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


def main(
    return_clusters: bool = False,
    include_points: bool = True,
) -> Union[None, Tuple[Dict[int, List[Dict[str, Any]]], Dict[int, List[Dict[str, Any]]]]]:
    """Run DBSCAN per class, write a trace report, and optionally return clusters.

    Parameters
    ----------
    return_clusters : bool, default False
        If True, return (per_class_raw, per_class_kept). These returned dicts
        live in memory (RAM) and include grouped points per cluster when
        include_points=True.
    include_points : bool, default True
        If True, each cluster dictionary includes:
          - "points": np.ndarray (C,3) grouped points stored in RAM
          - "indices": np.ndarray (C,) indices within class-subset arrays

    Returns
    -------
    None or (per_class_raw, per_class_kept)
        If return_clusters is False, returns None.
        If True, returns two dicts mapping class_id -> list of cluster dictionaries.
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    xyz, pred, conf = load_segmentation_npz(NPZ_IN)
    n = xyz.shape[0]

    uniq, cnt = np.unique(pred, return_counts=True)
    dist = {int(u): int(c) for u, c in zip(uniq, cnt)}

    per_class_raw: Dict[int, List[Dict[str, Any]]] = {}
    per_class_kept: Dict[int, List[Dict[str, Any]]] = {}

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
            include_points=include_points,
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

    if return_clusters:
        return per_class_raw, per_class_kept
    return None


if __name__ == "__main__":
    # Default behavior: run and write report (no return values used).
    main(return_clusters=False, include_points=True)