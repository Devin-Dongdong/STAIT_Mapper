#!/usr/bin/env python3
"""
tile_auto_voxel_dbscan_tuner_plus_export.py
===========================================

Runs tile-based **AUTO voxel + DBSCAN clustering** on the output of
``UPC_to_RandLA_Net_points_labeling.py`` and exports clusters in the same
data structure format used by ``DBSCAN_clustering.py``.

Overview
--------
This script takes a semantically labeled point cloud (``xyz`` + ``pred`` + ``confidence``)
and performs scalable instance clustering on **very large scenes** (millions of points).

Why tiling is needed (density-awareness)
----------------------------------------
Even within the same semantic class (e.g., chair), point density can vary greatly due to:
- scan distance / sensor baseline
- occlusion
- viewing angle / surface reflectivity
- SLAM map quality across regions

Tiling preserves **local spatial density**, so voxel size and eps can be tuned locally.

Algorithm pipeline
------------------
1. Load labeled point cloud data
2. Automatically detect coordinate units (m / cm / mm)
3. Optionally remove floor using **RANSAC**
4. Tile the scene spatially to allow clustering of massive datasets
5. Automatically estimate optimal (per tile + class-group):
   - voxel size (from median NN spacing)
   - DBSCAN eps (from k-distance percentile)
6. Run clustering per semantic class:
   - If class points are small enough: **DIRECT DBSCAN on raw points** (no voxel downsample)
   - Otherwise: DBSCAN on voxel centroids (downsample) + propagate labels back (upsample)
7. Assign instance IDs only to the tile "core" to avoid conflicts between overlapping tiles
8. Export cluster dictionaries in the **same format as DBSCAN_clustering.py**

Inputs
------
Default NPZ input:
    ./output/upc_pred_conf_full_kdtree.npz

Expected arrays:

    xyz_full : (N, 3) float32
        Point coordinates in world space.

    pred_full : (N,) int32
        Predicted semantic class id per point (0..12).

    conf_full : (N,) float32
        Per-point prediction confidence.

If ``xyz_full`` is not included in NPZ, xyz will be loaded from UnifiedPointCloud_core.

Outputs
-------
1) Human readable tuning report:
    ./output/tile_voxel_dbscan_report.txt

2) Instance labeling result:
    ./output/tile_instance_output.npz
    Contains:
        instance_id_full : (N,)
        tile_records
        metadata

3) Cluster structure export (optional):
    ./output/INSTANCE_CLUSTERS_TRACE.txt
    ./output/instance_clusters_struct.npz

Returned Data Structures
------------------------
When calling:
    main(return_clusters=True)

the function returns:
    per_class_raw
    per_class_kept

per_class_raw : Dict[int, List[Dict]]
    Contains **all DBSCAN clusters** grouped by semantic class.

per_class_kept : Dict[int, List[Dict]]
    Contains only clusters that satisfy:
        num_points >= MIN_CLUSTER_SIZE

Cluster Dictionary Format
-------------------------
Each cluster is represented by a dictionary:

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
      "points": np.ndarray (C, 3),   # optional
      "indices": np.ndarray (C,)     # optional
    }

Where Are the Grouped Points Stored?
------------------------------------
If ``include_points=True`` (default is False unless you pass --include_points),
each cluster dictionary stores grouped points in RAM:

    cluster_dict["points"]   shape=(C,3)
    cluster_dict["indices"]  full-scene indices into xyz_full/pred_full/conf_full

Important:
These grouped points are NOT written to disk automatically (unless you store them in NPZ).
They exist in memory if you capture returned dictionaries, and optionally are saved in
instance_clusters_struct.npz.

Memory Layout of Returned Results
---------------------------------
After calling:
    main(return_clusters=True)

the returned structure looks like:

    per_class_raw
     ├── 0  (ceiling)
     │    ├── cluster_dict_0
     │    ├── cluster_dict_1
     │    └── ...
     ├── 1  (floor)
     │    └── ...
     ├── 2  (wall)
     │    └── ...
     └── ...

Each cluster_dict contains (when include_points=True):

    cluster_dict
     ├── class_id
     ├── class_name
     ├── cluster_id
     ├── num_points
     ├── confidence
     ├── confidence_source
     ├── aabb_min
     ├── aabb_max
     ├── obb_center
     ├── obb_extent
     ├── obb_status
     ├── points   ← grouped points stored HERE (NumPy array)
     └── indices

What Exactly Is "points"?
-------------------------
Inside ``export_instance_clusters_structures()``, grouped points are created by:

    idx = np.where(instance_id_full == cid)[0]
    c_pts = xyz_full[idx]

Meaning:
- instance_id_full is the per-point instance labeling output
- cid is the current cluster id
- idx selects the indices of all points belonging to that cluster
- c_pts becomes the grouped point array

So:
    cluster_dict["points"]
contains all points belonging to that object cluster.

Memory Usage Considerations
---------------------------
Storing full point arrays for each cluster can use large amounts of RAM.
If memory becomes an issue:
    use --include_indices (recommended)
    avoid --include_points

Clusters can always be reconstructed later using:
    xyz_full[indices]

Notes
-----
This pipeline is designed for massive point clouds (10M+ points):
- LiDAR scans
- photogrammetry reconstructions
- XR spatial mapping
- multi-sensor fused datasets

The tiling + (direct OR voxel) + DBSCAN pipeline ensures:
- scalable clustering
- density-aware tuning
- spatially stable instance detection.

"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import open3d as o3d


# ======================
# Paths (edit if needed)
# ======================
NPZ_IN_DEFAULT = Path("/home/devin_dongdong/projects/STAIT_Mapper/output/upc_pred_conf_full_kdtree.npz")
UPC_ROOT_DEFAULT = Path("/home/devin_dongdong/projects/STAIT_Mapper/CMU/UnifiedPointCloud_core")

OUT_DIR = Path("/home/devin_dongdong/projects/STAIT_Mapper/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_REPORT_DEFAULT = OUT_DIR / "tile_voxel_dbscan_report.txt"
OUT_NPZ_DEFAULT = OUT_DIR / "tile_instance_output.npz"

OUT_STRUCT_TRACE_DEFAULT = OUT_DIR / "INSTANCE_CLUSTERS_TRACE.txt"
OUT_STRUCT_NPZ_DEFAULT = OUT_DIR / "instance_clusters_struct.npz"


# ======================
# Semantic class names
# ======================
S3DIS_CLASSES_13 = [
    "ceiling", "floor", "wall", "beam", "column", "window", "door",
    "table", "chair", "sofa", "bookcase", "board", "clutter"
]
NUM_CLASSES = 13
DEFAULT_SKIP_CLASSES = {0, 1, 2}  # ceiling/floor/wall


# ======================
# RANSAC defaults (meters)
# ======================
UP_AXES = [
    np.array([0.0, 0.0, 1.0], dtype=np.float64),
    np.array([0.0, 1.0, 0.0], dtype=np.float64),
    np.array([1.0, 0.0, 0.0], dtype=np.float64),
]


# ======================
# Default class groups
# ======================
DEFAULT_GROUP_A = [4, 5, 6, 8, 11]   # column, window, door, chair, board
DEFAULT_GROUP_B = [3, 7, 9, 10, 12]  # beam, table, sofa, bookcase, clutter


# ----------------------
# Small helpers
# ----------------------
def write_section(f, title: str) -> None:
    """Write a big header section to a text report."""
    f.write("\n" + "=" * 100 + "\n")
    f.write(title + "\n")
    f.write("=" * 100 + "\n")


def fmt3(v: np.ndarray) -> str:
    """Format a length-3 vector as a compact string."""
    return f"[{v[0]:.3f}, {v[1]:.3f}, {v[2]:.3f}]"


def parse_int_list(s: str) -> List[int]:
    """Parse a comma-separated string of ints into a list."""
    return [int(x.strip()) for x in s.split(",") if x.strip()]


def parse_float_list(s: str) -> List[float]:
    """Parse a comma-separated string of floats into a list."""
    return [float(x.strip()) for x in s.split(",") if x.strip()]


def parse_pair(s: str) -> Tuple[float, float]:
    """Parse exactly two comma-separated floats into a (low, high) tuple."""
    vals = parse_float_list(s)
    if len(vals) != 2:
        raise ValueError(f"Expected two comma-separated floats, got: {s}")
    return float(vals[0]), float(vals[1])


def normalize(v: np.ndarray) -> np.ndarray:
    """Normalize a vector to unit length."""
    n = float(np.linalg.norm(v)) + 1e-12
    return v / n


def scene_bbox_stats(xyz: np.ndarray) -> Dict[str, Any]:
    """Compute axis-aligned bounding box stats and diagonal length."""
    mins = xyz.min(axis=0)
    maxs = xyz.max(axis=0)
    span = maxs - mins
    diag = float(np.linalg.norm(span))
    return {"min": mins.astype(np.float64), "max": maxs.astype(np.float64), "span": span.astype(np.float64), "diag": diag}


def detect_units_and_scale_to_meters(xyz: np.ndarray, units_override: str) -> Tuple[np.ndarray, str, float]:
    """
    Convert input xyz into meters (auto-detect or forced override).

    Returns
    -------
    xyz_m : np.ndarray
        Coordinates in meters.
    units_used : str
        label like "m(auto)" or "cm(forced)" for reporting.
    scale_to_m : float
        Multiplicative scale applied to original xyz.
    """
    if units_override != "auto":
        if units_override == "m":
            return xyz, "m(forced)", 1.0
        if units_override == "cm":
            return (xyz * 0.01).astype(np.float32, copy=False), "cm(forced)", 0.01
        if units_override == "mm":
            return (xyz * 0.001).astype(np.float32, copy=False), "mm(forced)", 0.001
        raise ValueError(f"Invalid units_override: {units_override}")

    diag = scene_bbox_stats(xyz)["diag"]

    if 5.0 <= diag <= 200.0:
        return xyz, "m(auto)", 1.0
    if 200.0 < diag <= 20000.0:
        return (xyz * 0.01).astype(np.float32, copy=False), "cm(auto)", 0.01
    if diag > 20000.0:
        return (xyz * 0.001).astype(np.float32, copy=False), "mm(auto)", 0.001

    return xyz, "m(auto, tiny_diag_warn)", 1.0


def load_pred_conf_and_xyz(npz_path: Path, upc_root: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    """
    Load semantic prediction + confidence + xyz.

    Priority:
    1) If NPZ contains xyz_full, use it.
    2) Otherwise, load xyz from UnifiedPointCloud_core.

    NPZ must contain:
      - pred_full (N,)
      - conf_full (N,)

    Returns
    -------
    xyz : (N,3)
    pred : (N,)
    conf : (N,)
    xyz_source : "npz" or "upc"
    """
    if not npz_path.exists():
        raise FileNotFoundError(f"NPZ not found: {npz_path}")

    z = np.load(npz_path, allow_pickle=True)
    keys = set(z.keys())
    if "pred_full" not in keys or "conf_full" not in keys:
        raise KeyError(f"NPZ must contain pred_full and conf_full. Found: {sorted(keys)}")

    pred = z["pred_full"].astype(np.int32, copy=False).reshape(-1)
    conf = z["conf_full"].astype(np.float32, copy=False).reshape(-1)

    if "xyz_full" in keys:
        xyz = z["xyz_full"].astype(np.float32, copy=False)
        if xyz.ndim != 2 or xyz.shape[1] != 3:
            raise ValueError(f"xyz_full must be (N,3), got {xyz.shape}")
        n = min(xyz.shape[0], pred.shape[0], conf.shape[0])
        if xyz.shape[0] != pred.shape[0] or xyz.shape[0] != conf.shape[0]:
            xyz = xyz[:n]
            pred = pred[:n]
            conf = conf[:n]
        return xyz, pred, conf, "npz"

    sys.path.insert(0, str(upc_root))
    import main as upc_main  # type: ignore

    world = upc_main.main()
    upc = world.get_point_cloud("point_cloud")
    pcd = upc.pcd
    xyz = np.asarray(pcd.points, dtype=np.float32)

    n = min(xyz.shape[0], pred.shape[0], conf.shape[0])
    if xyz.shape[0] != pred.shape[0] or xyz.shape[0] != conf.shape[0]:
        print(f"[warn] length mismatch xyz={xyz.shape[0]:,} pred={pred.shape[0]:,} conf={conf.shape[0]:,}; trim to {n:,}")
        xyz = xyz[:n]
        pred = pred[:n]
        conf = conf[:n]

    return xyz, pred, conf, "upc"


def ransac_remove_floor(
    xyz_m: np.ndarray,
    *,
    distance_threshold_m: float,
    ransac_n: int,
    num_iterations: int,
    up_axis: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """
    Remove a dominant plane using RANSAC (intended for floor removal).

    Returns
    -------
    xyz_no_floor : points with plane inliers removed
    keep_mask : boolean mask of kept points
    info : plane params + quality metrics
    """
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(xyz_m.astype(np.float64, copy=False))

    plane_model, inliers = pcd.segment_plane(
        distance_threshold=float(distance_threshold_m),
        ransac_n=int(ransac_n),
        num_iterations=int(num_iterations),
    )

    a, b, c, d = [float(v) for v in plane_model]
    normal = np.array([a, b, c], dtype=np.float64)
    normal_u = normalize(normal)
    up_u = normalize(up_axis)
    dot_up = float(abs(np.dot(normal_u, up_u)))

    inliers = np.asarray(inliers, dtype=np.int64)
    keep_mask = np.ones((xyz_m.shape[0],), dtype=bool)
    keep_mask[inliers] = False

    info = {
        "plane_a": a, "plane_b": b, "plane_c": c, "plane_d": d,
        "num_inliers": float(inliers.size),
        "inlier_ratio": float(inliers.size / max(1, xyz_m.shape[0])),
        "dot_up": dot_up,
    }
    return xyz_m[keep_mask], keep_mask, info


# ----------------------
# Voxelization + DBSCAN
# ----------------------
def voxel_keys(xyz_m: np.ndarray, voxel_m: float) -> np.ndarray:
    """Compute integer voxel coordinates per point and pack into a structured dtype."""
    q = np.floor(xyz_m / float(voxel_m)).astype(np.int64)
    dt = np.dtype([("x", np.int64), ("y", np.int64), ("z", np.int64)])
    return q.view(dt).reshape(-1)


def voxelize_centroids(xyz_m: np.ndarray, voxel_m: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Voxelize points and compute voxel centroids.

    Returns
    -------
    centroids : (M,3)
    inv : (N,) mapping point -> centroid index
    counts : (M,)
    """
    keys = voxel_keys(xyz_m, voxel_m)
    order = np.argsort(keys, kind="mergesort")
    keys_s = keys[order]
    xyz_s = xyz_m[order]

    uniq, first = np.unique(keys_s, return_index=True)
    ends = np.concatenate([first[1:], np.array([keys_s.shape[0]], dtype=first.dtype)])

    M = uniq.shape[0]
    centroids = np.empty((M, 3), dtype=np.float32)
    counts = (ends - first).astype(np.int32)

    for i, (a, b) in enumerate(zip(first, ends)):
        centroids[i] = xyz_s[a:b].mean(axis=0)

    inv_sorted = np.empty((keys_s.shape[0],), dtype=np.int64)
    for i, (a, b) in enumerate(zip(first, ends)):
        inv_sorted[a:b] = i

    inv = np.empty_like(inv_sorted)
    inv[order] = inv_sorted
    return centroids, inv, counts


def dbscan_labels(pts: np.ndarray, eps: float, min_points: int) -> np.ndarray:
    """Run Open3D DBSCAN and return labels (-1=noise, 0..K-1=cluster)."""
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64, copy=False))
    labels = np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )
    return labels


def sample_indices(n: int, k: int, seed: int) -> np.ndarray:
    """Random sample without replacement for evaluation sub-sampling."""
    if n <= k:
        return np.arange(n, dtype=np.int64)
    rng = np.random.default_rng(seed)
    return rng.choice(n, size=k, replace=False).astype(np.int64)


# ----------------------
# AUTO estimation (Open3D KDTree)
# ----------------------
def knn_kth_dist_open3d(pts: np.ndarray, k: int, max_query: int, seed: int) -> np.ndarray:
    """
    Estimate distances to the k-th nearest neighbor for a random subset of points.
    Open3D KDTreeFlann includes the query point as the nearest neighbor, so query k+1.

    Returns
    -------
    kth : distances to k-th neighbor for the sampled query points
    """
    pts = pts.astype(np.float64, copy=False)
    n = pts.shape[0]
    if n < (k + 2):
        return np.array([], dtype=np.float32)

    rng = np.random.default_rng(seed)
    qn = min(n, max_query)
    q_idx = rng.choice(n, size=qn, replace=False) if n > qn else np.arange(n)

    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts)
    kdt = o3d.geometry.KDTreeFlann(pcd)

    kth = np.empty((qn,), dtype=np.float32)
    k_query = int(k + 1)
    for i, idx in enumerate(q_idx):
        _, _, d2 = kdt.search_knn_vector_3d(pcd.points[int(idx)], k_query)
        if len(d2) < k_query:
            kth[i] = np.nan
        else:
            kth[i] = float(np.sqrt(d2[-1]))
    kth = kth[np.isfinite(kth)]
    return kth


def estimate_voxel_size_m(xyz_m: np.ndarray, *, seed: int, bounds: Tuple[float, float], max_query: int) -> float:
    """
    Estimate voxel size from point spacing:
      voxel ≈ 2 * median(1-NN distance), clamped to bounds
    """
    nn = knn_kth_dist_open3d(xyz_m, k=1, max_query=max_query, seed=seed)
    if nn.size == 0:
        diag = scene_bbox_stats(xyz_m)["diag"]
        v = max(bounds[0], min(bounds[1], 0.01 * max(1.0, diag)))
        return float(v)

    voxel = 2.0 * float(np.median(nn))
    voxel = max(bounds[0], min(bounds[1], voxel))
    return float(voxel)


def estimate_eps_m_from_points(
    pts: np.ndarray,
    *,
    min_points: int,
    seed: int,
    percentile: float,
    bounds: Tuple[float, float],
    max_query: int,
) -> float:
    """
    Generic eps estimator from k-distance distribution:
      eps ≈ percentile(d_k), k=min_points, clamped to bounds
    """
    dk = knn_kth_dist_open3d(pts, k=min_points, max_query=max_query, seed=seed)
    if dk.size == 0:
        return float(max(bounds[0], min(bounds[1], 0.15)))

    eps = float(np.percentile(dk, percentile))
    eps = max(bounds[0], min(bounds[1], eps))
    return float(eps)


def estimate_eps_m_from_centroids(
    centroids: np.ndarray,
    *,
    min_points: int,
    seed: int,
    percentile: float,
    bounds: Tuple[float, float],
    max_query: int,
) -> float:
    """Estimate eps from centroid k-distance distribution (wrapper)."""
    return estimate_eps_m_from_points(
        centroids,
        min_points=min_points,
        seed=seed,
        percentile=percentile,
        bounds=bounds,
        max_query=max_query,
    )


def build_factor_sweep(center: float, factors: List[float], bounds: Tuple[float, float]) -> List[float]:
    """Build a list of candidate values around a center using multiplicative factors."""
    vals: List[float] = []
    for f in factors:
        v = center * float(f)
        if bounds[0] <= v <= bounds[1]:
            vals.append(float(v))
    vals = sorted(set(round(v, 6) for v in vals))
    return vals


# ----------------------
# Evaluation (tile + group, per semantic class)
# ----------------------
def evaluate_tile_group(
    *,
    xyz_tile_m: np.ndarray,
    pred_tile: np.ndarray,
    conf_tile: np.ndarray,
    class_ids: List[int],
    conf_min: float,
    voxel_m: float,
    eps_m: float,
    min_points: int,
    min_cluster_size_raw: int,
    max_points_per_class_eval: int,
    seed: int,
    time_budget_s: float,
    voxel_collapse_warn_voxels: int = 200,
) -> Dict[str, Any]:
    """
    Evaluate one parameter set on a tile for a class group.

    Uses voxelized centroids for evaluation (fast) and scores via heuristics.
    """
    t0 = time.perf_counter()

    total_raw_clustered = 0
    total_raw_noise = 0
    total_clusters = 0
    total_kept_clusters = 0

    giant_cluster_flags = 0
    too_many_clusters_flags = 0
    collapse_flags = 0

    per_class_summary: Dict[int, Dict[str, Any]] = {}

    for cid in class_ids:
        mask = (pred_tile == cid)
        if conf_min > 0.0:
            mask = mask & (conf_tile >= conf_min)

        idx = np.flatnonzero(mask).astype(np.int64)
        n_raw = int(idx.size)

        if n_raw < max(50, min_points * 3):
            per_class_summary[cid] = {"raw_points": n_raw, "status": "SKIP_TOO_FEW"}
            continue

        take = min(n_raw, max_points_per_class_eval)
        sub_idx_local = sample_indices(n_raw, take, seed=seed + cid * 9973)
        idx_take = idx[sub_idx_local]
        pts = xyz_tile_m[idx_take].astype(np.float32, copy=False)

        centroids, inv, _counts = voxelize_centroids(pts, voxel_m=voxel_m)
        M = int(centroids.shape[0])

        if take >= 200_000 and M < voxel_collapse_warn_voxels:
            collapse_flags += 1

        if M < min_points:
            per_class_summary[cid] = {"raw_points": n_raw, "sample_points": take, "voxels": M, "status": "SKIP_TOO_FEW_VOXELS"}
            continue

        labels_c = dbscan_labels(centroids, eps=eps_m, min_points=min_points)
        if labels_c.size == 0 or labels_c.max() < 0:
            total_raw_noise += take
            per_class_summary[cid] = {"raw_points": n_raw, "sample_points": take, "voxels": M, "clusters": 0, "kept": 0, "noise_rate": 1.0}
            continue

        n_clusters = int(labels_c.max() + 1)
        total_clusters += n_clusters

        labels_raw = labels_c[inv]
        noise = (labels_raw < 0)
        n_noise = int(noise.sum())
        n_clustered = int(take - n_noise)

        total_raw_noise += n_noise
        total_raw_clustered += n_clustered

        kept = 0
        giant = 0
        sizes: List[int] = []
        for k in range(n_clusters):
            s = int(np.sum(labels_raw == k))
            sizes.append(s)
            if s >= min_cluster_size_raw:
                kept += 1
            if s >= int(0.60 * take):
                giant += 1

        total_kept_clusters += kept
        if giant > 0:
            giant_cluster_flags += 1
        if n_clusters > 2000:
            too_many_clusters_flags += 1

        per_class_summary[cid] = {
            "raw_points": n_raw,
            "sample_points": take,
            "voxels": M,
            "clusters": n_clusters,
            "kept": kept,
            "noise_rate": float(n_noise / max(1, take)),
            "cluster_size_min": int(np.min(sizes)) if sizes else 0,
            "cluster_size_med": int(np.median(sizes)) if sizes else 0,
            "cluster_size_max": int(np.max(sizes)) if sizes else 0,
        }

        if (time.perf_counter() - t0) > time_budget_s:
            return {
                "ok": False,
                "reason": "TIME_BUDGET_EXCEEDED",
                "voxel_m": float(voxel_m),
                "eps_m": float(eps_m),
                "min_points": int(min_points),
                "conf_min": float(conf_min),
                "min_cluster_size_raw": int(min_cluster_size_raw),
                "elapsed_s": float(time.perf_counter() - t0),
            }

    elapsed = float(time.perf_counter() - t0)

    denom = max(1, (total_raw_clustered + total_raw_noise))
    clustered_rate = float(total_raw_clustered / denom)
    noise_rate = float(total_raw_noise / denom)

    zero_cluster_penalty = 5.0 if total_clusters == 0 else 0.0
    collapse_penalty = min(3.0, 0.75 * float(collapse_flags))

    score = 0.0
    score += 4.0 * min(1.0, total_kept_clusters / 120.0)
    score += 2.0 * (1.0 - min(1.0, abs(noise_rate - 0.35) / 0.35))
    score += 2.0 * (1.0 - min(1.0, giant_cluster_flags / 3.0))
    score += 1.5 * (1.0 - min(1.0, too_many_clusters_flags / 3.0))
    score += 1.5 * min(1.0, clustered_rate / 0.80)
    score -= 0.5 * min(1.0, elapsed / max(1e-6, time_budget_s))
    score -= zero_cluster_penalty
    score -= collapse_penalty

    return {
        "ok": True,
        "voxel_m": float(voxel_m),
        "eps_m": float(eps_m),
        "min_points": int(min_points),
        "conf_min": float(conf_min),
        "min_cluster_size_raw": int(min_cluster_size_raw),
        "elapsed_s": elapsed,
        "total_clusters": int(total_clusters),
        "total_kept_clusters": int(total_kept_clusters),
        "noise_rate": float(noise_rate),
        "clustered_rate": float(clustered_rate),
        "giant_cluster_flags": int(giant_cluster_flags),
        "too_many_clusters_flags": int(too_many_clusters_flags),
        "collapse_flags": int(collapse_flags),
        "score": float(score),
        "per_class_summary": per_class_summary,
    }


def looks_bad(best: Dict[str, Any]) -> bool:
    """Heuristic gate to decide if a tuned result is obviously poor."""
    if int(best.get("total_clusters", 0)) == 0:
        return True
    if float(best.get("noise_rate", 1.0)) > 0.85:
        return True
    if int(best.get("collapse_flags", 0)) > 0:
        return True
    if int(best.get("giant_cluster_flags", 0)) >= 2:
        return True
    return False


def choose_best_params_for_tile_group(
    *,
    xyz_tile_m: np.ndarray,
    pred_tile: np.ndarray,
    conf_tile: np.ndarray,
    class_ids: List[int],
    conf_min_list: List[float],
    min_points_list: List[int],
    min_cluster_size_raw_list: List[int],
    voxel_bounds: Tuple[float, float],
    eps_bounds: Tuple[float, float],
    eps_percentile: float,
    seed: int,
    time_budget_s: float,
    max_points_per_class_eval: int,
    knn_max_query: int,
    retune_on_bad: bool,
) -> Dict[str, Any]:
    """
    Per tile + class-group parameter selection:
    (1) Estimate voxel0 from median NN spacing
    (2) Estimate eps0 from k-distance on voxel centroids
    (3) Sweep a small refinement grid around (voxel0, eps0)
    (4) Optionally re-estimate and retry once if "best" looks bad
    """
    mask_group = np.zeros(pred_tile.shape[0], dtype=bool)
    for cid in class_ids:
        mask_group |= (pred_tile == cid)

    conf_gate = float(min(conf_min_list)) if len(conf_min_list) > 0 else 0.0
    if conf_gate > 0.0:
        mask_group &= (conf_tile >= conf_gate)

    idx_all = np.flatnonzero(mask_group).astype(np.int64)
    if idx_all.size < 1000:
        return {"ok": False, "reason": "TOO_FEW_GROUP_POINTS"}

    sub_n = min(200_000, int(idx_all.size))
    sub_idx = idx_all[sample_indices(idx_all.size, sub_n, seed=seed + 10)]
    xyz_est = xyz_tile_m[sub_idx].astype(np.float32, copy=False)

    voxel0 = estimate_voxel_size_m(
        xyz_est,
        seed=seed + 11,
        bounds=voxel_bounds,
        max_query=min(knn_max_query, xyz_est.shape[0]),
    )

    mp0 = int(min_points_list[0]) if len(min_points_list) else 10
    centroids_tmp, _inv_tmp, _cnt_tmp = voxelize_centroids(xyz_est, voxel_m=voxel0)
    eps0 = estimate_eps_m_from_centroids(
        centroids_tmp,
        min_points=mp0,
        seed=seed + 12,
        percentile=eps_percentile,
        bounds=eps_bounds,
        max_query=min(knn_max_query, centroids_tmp.shape[0]),
    )

    voxel_list = build_factor_sweep(voxel0, factors=[0.70, 0.85, 1.00, 1.15, 1.35], bounds=voxel_bounds)
    eps_list = build_factor_sweep(eps0, factors=[0.75, 0.90, 1.00, 1.10, 1.25, 1.40], bounds=eps_bounds)

    best: Optional[Dict[str, Any]] = None
    trials: List[Dict[str, Any]] = []

    t_start = time.perf_counter()
    for voxel_m in voxel_list:
        for eps_m in eps_list:
            if eps_m < 1.2 * voxel_m or eps_m > 6.0 * voxel_m:
                continue
            for mp in min_points_list:
                for conf_min in conf_min_list:
                    for mcs in min_cluster_size_raw_list:
                        res = evaluate_tile_group(
                            xyz_tile_m=xyz_tile_m,
                            pred_tile=pred_tile,
                            conf_tile=conf_tile,
                            class_ids=class_ids,
                            conf_min=float(conf_min),
                            voxel_m=float(voxel_m),
                            eps_m=float(eps_m),
                            min_points=int(mp),
                            min_cluster_size_raw=int(mcs),
                            max_points_per_class_eval=int(max_points_per_class_eval),
                            seed=int(seed),
                            time_budget_s=float(time_budget_s),
                        )
                        trials.append(res)
                        if res.get("ok", False):
                            if best is None or float(res["score"]) > float(best["score"]):
                                best = res
            if (time.perf_counter() - t_start) > (1.25 * time_budget_s):
                break

    if best is None:
        return {"ok": False, "reason": "NO_SUCCESSFUL_TRIALS", "voxel0": voxel0, "eps0": eps0}

    best_out = dict(best)
    best_out["voxel0_est"] = float(voxel0)
    best_out["eps0_est"] = float(eps0)
    best_out["num_trials"] = int(len(trials))
    best_out["retuned"] = False

    if retune_on_bad and looks_bad(best_out):
        voxel0b = estimate_voxel_size_m(
            xyz_est,
            seed=seed + 111,
            bounds=voxel_bounds,
            max_query=min(knn_max_query, xyz_est.shape[0]),
        )
        centroids_tmp_b, _, _ = voxelize_centroids(xyz_est, voxel_m=voxel0b)
        mpb = int(best_out.get("min_points", mp0))
        eps0b = estimate_eps_m_from_centroids(
            centroids_tmp_b,
            min_points=mpb,
            seed=seed + 112,
            percentile=eps_percentile,
            bounds=eps_bounds,
            max_query=min(knn_max_query, centroids_tmp_b.shape[0]),
        )

        voxel_list2 = build_factor_sweep(voxel0b, factors=[0.85, 1.00, 1.15], bounds=voxel_bounds)
        eps_list2 = build_factor_sweep(eps0b, factors=[0.85, 1.00, 1.15, 1.30], bounds=eps_bounds)

        best2: Optional[Dict[str, Any]] = None
        t2_start = time.perf_counter()
        for voxel_m in voxel_list2:
            for eps_m in eps_list2:
                if eps_m < 1.2 * voxel_m or eps_m > 6.0 * voxel_m:
                    continue
                for mp in min_points_list:
                    for conf_min in conf_min_list:
                        for mcs in min_cluster_size_raw_list:
                            res = evaluate_tile_group(
                                xyz_tile_m=xyz_tile_m,
                                pred_tile=pred_tile,
                                conf_tile=conf_tile,
                                class_ids=class_ids,
                                conf_min=float(conf_min),
                                voxel_m=float(voxel_m),
                                eps_m=float(eps_m),
                                min_points=int(mp),
                                min_cluster_size_raw=int(mcs),
                                max_points_per_class_eval=int(max_points_per_class_eval),
                                seed=int(seed + 77),
                                time_budget_s=float(time_budget_s),
                            )
                            if res.get("ok", False):
                                if best2 is None or float(res["score"]) > float(best2["score"]):
                                    best2 = res
                if (time.perf_counter() - t2_start) > time_budget_s:
                    break

        if best2 is not None and float(best2["score"]) > float(best_out["score"]):
            best_out = dict(best2)
            best_out["voxel0_est"] = float(voxel0b)
            best_out["eps0_est"] = float(eps0b)
            best_out["retuned"] = True

    best_out["ok"] = True
    return best_out


# ----------------------
# Tile generation (XY)
# ----------------------
def iter_tiles_xy(
    bbox_min: np.ndarray,
    bbox_max: np.ndarray,
    tile_size_m: float,
) -> List[Tuple[int, int, float, float, float, float]]:
    """Generate core XY tiles covering the bounding box."""
    x_min, y_min = float(bbox_min[0]), float(bbox_min[1])
    x_max, y_max = float(bbox_max[0]), float(bbox_max[1])

    nx = int(np.ceil((x_max - x_min) / tile_size_m))
    ny = int(np.ceil((y_max - y_min) / tile_size_m))

    tiles: List[Tuple[int, int, float, float, float, float]] = []
    for ix in range(nx):
        x0 = x_min + ix * tile_size_m
        x1 = min(x0 + tile_size_m, x_max)
        for iy in range(ny):
            y0 = y_min + iy * tile_size_m
            y1 = min(y0 + tile_size_m, y_max)
            tiles.append((ix, iy, x0, x1, y0, y1))
    return tiles


def bounds_mask_xy(xyz: np.ndarray, x0: float, x1: float, y0: float, y1: float) -> np.ndarray:
    """Boolean mask selecting points inside [x0,x1) and [y0,y1) (XY only)."""
    x = xyz[:, 0]
    y = xyz[:, 1]
    return (x >= x0) & (x < x1) & (y >= y0) & (y < y1)


# ----------------------
# Apply clustering to tile (expanded), assign to core
# ----------------------
def apply_tile_group_clustering(
    *,
    xyz_m: np.ndarray,
    pred: np.ndarray,
    conf: np.ndarray,
    tile_exp_mask: np.ndarray,
    tile_core_mask: np.ndarray,
    class_ids: List[int],
    voxel_m: float,
    eps_m: float,
    min_points: int,
    conf_min: float,
    global_instance_id: np.ndarray,
    next_cluster_id: int,
    # ---- NEW: direct DBSCAN controls
    direct_dbscan_max: int,
    direct_eps_from_raw: bool,
    direct_eps_percentile: float,
    direct_eps_bounds: Tuple[float, float],
    knn_max_query: int,
    seed: int,
) -> Tuple[int, Dict[str, Any]]:
    """
    Apply DBSCAN per class for one tile-group and assign global instance IDs.

    Key rule:
      - DBSCAN is computed using points in EXPANDED tile bounds (for boundary stability),
      - but assignments are written only to CORE tile bounds (conflict-free across tiles).

    Two modes per class:
      A) DIRECT mode (no downsample) if n_raw <= direct_dbscan_max
      B) VOXEL mode (downsample+upsample) if n_raw > direct_dbscan_max
    """
    stats: Dict[str, Any] = {"per_class": {}, "assigned_points": 0, "new_clusters": 0}

    for cid in class_ids:
        m = tile_exp_mask & (pred == cid)
        if conf_min > 0.0:
            m = m & (conf >= conf_min)

        idx = np.flatnonzero(m).astype(np.int64)
        n_raw = int(idx.size)
        if n_raw < max(50, min_points * 3):
            stats["per_class"][cid] = {"status": "SKIP_TOO_FEW", "raw_points": n_raw}
            continue

        pts = xyz_m[idx].astype(np.float32, copy=False)

        # -------- DIRECT DBSCAN path (no voxelization) --------
        if n_raw <= int(direct_dbscan_max):
            if direct_eps_from_raw:
                eps_use = estimate_eps_m_from_points(
                    pts,
                    min_points=int(min_points),
                    seed=int(seed + cid * 1337),
                    percentile=float(direct_eps_percentile),
                    bounds=direct_eps_bounds,
                    max_query=min(int(knn_max_query), pts.shape[0]),
                )
            else:
                eps_use = float(eps_m)

            labels_raw = dbscan_labels(pts, eps=float(eps_use), min_points=int(min_points))
            if labels_raw.size == 0 or labels_raw.max() < 0:
                stats["per_class"][cid] = {"status": "ALL_NOISE", "mode": "DIRECT", "raw_points_expanded": n_raw, "eps_used": float(eps_use)}
                continue

            n_clusters = int(labels_raw.max() + 1)
            stats["new_clusters"] += n_clusters

            core_idx_mask = tile_core_mask[idx]
            idx_core = idx[core_idx_mask]
            lbl_core = labels_raw[core_idx_mask]

            ok = (lbl_core >= 0)
            assigned = int(np.sum(ok))
            stats["assigned_points"] += assigned

            if assigned > 0:
                global_instance_id[idx_core[ok]] = (next_cluster_id + lbl_core[ok]).astype(np.int64, copy=False)

            next_cluster_id += n_clusters

            stats["per_class"][cid] = {
                "status": "OK",
                "mode": "DIRECT",
                "raw_points_expanded": n_raw,
                "clusters": n_clusters,
                "assigned_core_points": assigned,
                "noise_core_points": int(np.sum(~ok)),
                "eps_used": float(eps_use),
            }
            continue

        # -------- VOXEL path (downsample+upsample) --------
        centroids, inv, _counts = voxelize_centroids(pts, voxel_m=float(voxel_m))
        if centroids.shape[0] < min_points:
            stats["per_class"][cid] = {
                "status": "SKIP_TOO_FEW_VOXELS",
                "mode": "VOXEL",
                "raw_points_expanded": n_raw,
                "voxels": int(centroids.shape[0]),
            }
            continue

        labels_c = dbscan_labels(centroids, eps=float(eps_m), min_points=int(min_points))
        if labels_c.size == 0 or labels_c.max() < 0:
            stats["per_class"][cid] = {"status": "ALL_NOISE", "mode": "VOXEL", "raw_points_expanded": n_raw, "voxels": int(centroids.shape[0])}
            continue

        n_clusters = int(labels_c.max() + 1)
        stats["new_clusters"] += n_clusters

        labels_raw = labels_c[inv]  # expanded raw labels
        core_idx_mask = tile_core_mask[idx]
        idx_core = idx[core_idx_mask]
        lbl_core = labels_raw[core_idx_mask]

        ok = (lbl_core >= 0)
        assigned = int(np.sum(ok))
        stats["assigned_points"] += assigned

        if assigned > 0:
            global_instance_id[idx_core[ok]] = (next_cluster_id + lbl_core[ok]).astype(np.int64, copy=False)

        next_cluster_id += n_clusters

        stats["per_class"][cid] = {
            "status": "OK",
            "mode": "VOXEL",
            "raw_points_expanded": n_raw,
            "voxels": int(centroids.shape[0]),
            "clusters": n_clusters,
            "assigned_core_points": assigned,
            "noise_core_points": int(np.sum(~ok)),
            "voxel_m": float(voxel_m),
            "eps_m": float(eps_m),
        }

    return next_cluster_id, stats


# ----------------------
# Export DBSCAN_clustering.py-style data structures
# ----------------------
def safe_obb_from_points(pts: np.ndarray) -> Tuple[Optional[List[float]], Optional[List[float]], str]:
    """Compute OBB safely (may fail on degenerate geometry)."""
    try:
        if pts.shape[0] < 10:
            return None, None, "OBB_SKIP_TOO_FEW_POINTS"
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64, copy=False))
        obb = pcd.get_oriented_bounding_box()
        c = [float(x) for x in np.asarray(obb.center)]
        e = [float(x) for x in np.asarray(obb.extent)]
        return c, e, "OBB_OK"
    except Exception as e:
        return None, None, f"OBB_FAIL: {type(e).__name__}"


def build_cluster_dict(
    *,
    class_id: int,
    class_name: str,
    cluster_id: int,
    indices_full: np.ndarray,
    xyz_full: np.ndarray,
    conf_full: np.ndarray,
    include_points: bool,
    include_indices: bool,
) -> Dict[str, Any]:
    """Build a single cluster dict matching DBSCAN_clustering.py format."""
    pts = xyz_full[indices_full]
    mins = pts.min(axis=0)
    maxs = pts.max(axis=0)

    conf_mean = float(np.mean(conf_full[indices_full])) if indices_full.size > 0 else 0.0
    obb_center, obb_extent, obb_status = safe_obb_from_points(pts)

    d: Dict[str, Any] = {
        "class_id": int(class_id),
        "class_name": str(class_name),
        "cluster_id": int(cluster_id),
        "num_points": int(indices_full.size),
        "confidence": conf_mean,
        "confidence_source": "mean(conf_full[indices_full])",
        "aabb_min": [float(x) for x in mins],
        "aabb_max": [float(x) for x in maxs],
        "obb_center": obb_center,
        "obb_extent": obb_extent,
        "obb_status": obb_status,
    }

    if include_indices:
        d["indices"] = indices_full.astype(np.int64, copy=False)
    if include_points:
        d["points"] = pts.astype(np.float32, copy=False)
    return d


def export_instance_clusters_structures(
    *,
    instance_id_full: np.ndarray,
    pred_full: np.ndarray,
    conf_full: np.ndarray,
    xyz_full_m: np.ndarray,
    min_cluster_size: int,
    skip_classes: set[int],
    include_points: bool,
    include_indices: bool,
    out_trace: Path,
    out_npz: Path,
    meta: Dict[str, Any],
) -> Tuple[Dict[int, List[Dict[str, Any]]], Dict[int, List[Dict[str, Any]]]]:
    """
    Export DBSCAN_clustering.py-style structures:
      per_class_raw  : Dict[class_id] -> List[cluster_dict] for ALL clusters
      per_class_kept : Dict[class_id] -> List[cluster_dict] for clusters with num_points >= min_cluster_size
    """
    per_class_raw: Dict[int, List[Dict[str, Any]]] = {cid: [] for cid in range(NUM_CLASSES)}
    per_class_kept: Dict[int, List[Dict[str, Any]]] = {cid: [] for cid in range(NUM_CLASSES)}

    valid = (instance_id_full >= 0)
    idx_valid = np.flatnonzero(valid).astype(np.int64)
    if idx_valid.size == 0:
        with open(out_trace, "w", encoding="utf-8") as f:
            f.write("INSTANCE CLUSTERS TRACE\n")
            f.write("No valid instance IDs found (instance_id_full all -1).\n")
        np.savez_compressed(
            out_npz,
            per_class_raw=np.array([per_class_raw], dtype=object),
            per_class_kept=np.array([per_class_kept], dtype=object),
            meta=np.array([meta], dtype=object),
        )
        return per_class_raw, per_class_kept

    cls = pred_full[idx_valid].astype(np.int64, copy=False)
    inst = instance_id_full[idx_valid].astype(np.int64, copy=False)

    big = int(inst.max() + 1) if inst.size else 1
    combo = cls * big + inst

    order = np.argsort(combo, kind="mergesort")
    idx_sorted = idx_valid[order]
    cls_sorted = cls[order]
    inst_sorted = inst[order]
    combo_sorted = combo[order]

    uniq, first = np.unique(combo_sorted, return_index=True)
    ends = np.concatenate([first[1:], np.array([combo_sorted.shape[0]], dtype=first.dtype)])

    with open(out_trace, "w", encoding="utf-8") as f:
        f.write("INSTANCE CLUSTERS TRACE\n")
        f.write("=" * 92 + "\n")
        f.write(f"min_cluster_size: {min_cluster_size}\n")
        f.write(f"include_points: {include_points}\n")
        f.write(f"include_indices: {include_indices}\n")
        f.write("=" * 92 + "\n\n")

        for a, b in zip(first, ends):
            cid = int(cls_sorted[a])
            if cid in skip_classes:
                continue

            cluster_id = int(inst_sorted[a])
            indices_full = idx_sorted[a:b]

            cdict = build_cluster_dict(
                class_id=cid,
                class_name=S3DIS_CLASSES_13[cid] if 0 <= cid < len(S3DIS_CLASSES_13) else str(cid),
                cluster_id=cluster_id,
                indices_full=indices_full,
                xyz_full=xyz_full_m,
                conf_full=conf_full,
                include_points=include_points,
                include_indices=include_indices,
            )

            per_class_raw[cid].append(cdict)
            if cdict["num_points"] >= min_cluster_size:
                per_class_kept[cid].append(cdict)

            f.write(
                f"class={cid:02d}({cdict['class_name']:<8}) "
                f"cluster_id={cluster_id:6d} "
                f"n={cdict['num_points']:7d} "
                f"conf={cdict['confidence']:.3f} "
                f"aabb_min={cdict['aabb_min']} "
                f"aabb_max={cdict['aabb_max']} "
                f"obb={cdict['obb_status']}\n"
            )

    np.savez_compressed(
        out_npz,
        per_class_raw=np.array([per_class_raw], dtype=object),
        per_class_kept=np.array([per_class_kept], dtype=object),
        meta=np.array([meta], dtype=object),
    )

    return per_class_raw, per_class_kept


# ----------------------
# Main
# ----------------------
def main(return_clusters: bool = False) -> Any:
    """
    Run the full pipeline. If return_clusters=True, returns:
      (instance_id_full, per_class_raw, per_class_kept)
    Otherwise returns only instance_id_full.
    """
    ap = argparse.ArgumentParser()

    ap.add_argument("--npz_in", type=str, default=str(NPZ_IN_DEFAULT))
    ap.add_argument("--upc_root", type=str, default=str(UPC_ROOT_DEFAULT))

    ap.add_argument("--out_report", type=str, default=str(OUT_REPORT_DEFAULT))
    ap.add_argument("--out_npz", type=str, default=str(OUT_NPZ_DEFAULT))

    # Units
    ap.add_argument("--units_override", choices=["auto", "m", "cm", "mm"], default="auto")
    ap.add_argument("--print_sanity", action="store_true")

    # Optional RANSAC
    ap.add_argument("--enable_ransac", action="store_true")
    ap.add_argument("--ransac_thresh_m", type=float, default=0.03)
    ap.add_argument("--ransac_n", type=int, default=3)
    ap.add_argument("--ransac_iters", type=int, default=2000)
    ap.add_argument("--floor_dot_min", type=float, default=0.90)
    ap.add_argument("--min_floor_inlier_ratio", type=float, default=0.03)
    ap.add_argument("--up_axis", choices=["auto", "z", "y", "x"], default="auto")

    # Tiling
    ap.add_argument("--tile_size_m", type=float, default=10.0, help="Core tile size (meters). 5~15 typical.")
    ap.add_argument("--overlap_m", type=float, default=1.0, help="Overlap margin around core tile (meters).")
    ap.add_argument("--min_points_in_tile", type=int, default=50_000, help="Skip a tile/group if too few points.")

    # Groups
    ap.add_argument("--skip_classes", type=str, default="0,1,2")
    ap.add_argument("--group_a", type=str, default=",".join(map(str, DEFAULT_GROUP_A)))
    ap.add_argument("--group_b", type=str, default=",".join(map(str, DEFAULT_GROUP_B)))

    # Per-group tuning knobs (lists)
    ap.add_argument("--group_a_min_points_list", type=str, default="6,10,14")
    ap.add_argument("--group_b_min_points_list", type=str, default="10,20,30")

    ap.add_argument("--group_a_conf_min_list", type=str, default="0.0,0.1,0.2")
    ap.add_argument("--group_b_conf_min_list", type=str, default="0.0,0.1,0.2")

    ap.add_argument("--group_a_min_cluster_size_raw_list", type=str, default="60,120,200")
    ap.add_argument("--group_b_min_cluster_size_raw_list", type=str, default="100,200,500")

    # Auto bounds
    ap.add_argument("--voxel_bounds_m", type=str, default="0.02,0.15")
    ap.add_argument("--eps_bounds_m", type=str, default="0.05,0.60")
    ap.add_argument("--eps_percentile", type=float, default=90.0)

    # Evaluation/performance
    ap.add_argument("--max_points_per_class_eval", type=int, default=250_000, help="Per-class subsample for evaluation.")
    ap.add_argument("--time_budget_s", type=float, default=45.0, help="Time budget per tile/group tuning.")
    ap.add_argument("--knn_max_query", type=int, default=40_000, help="Max KNN queries for estimation.")
    ap.add_argument("--retune_on_bad", action="store_true")
    ap.add_argument("--seed", type=int, default=0)

    # ---- NEW: DIRECT DBSCAN controls
    ap.add_argument(
        "--direct_dbscan_max",
        type=int,
        default=150_000,
        help="If class points in expanded tile <= this, run DIRECT DBSCAN on raw points (no voxel downsample).",
    )
    ap.add_argument(
        "--direct_eps_from_raw",
        action="store_true",
        help="If set, estimate eps from raw points k-distance when using DIRECT mode (recommended).",
    )
    ap.add_argument(
        "--direct_eps_percentile",
        type=float,
        default=90.0,
        help="Percentile for eps estimation in DIRECT mode (if --direct_eps_from_raw).",
    )
    ap.add_argument(
        "--direct_eps_bounds_m",
        type=str,
        default="0.02,0.80",
        help="Bounds for DIRECT eps estimation (meters).",
    )

    # Export DBSCAN_clustering.py-style structures
    ap.add_argument("--export_clusters", action="store_true", help="Export per_class_raw/per_class_kept cluster dicts.")
    ap.add_argument("--min_cluster_size_export", type=int, default=200, help="MIN_CLUSTER_SIZE used in per_class_kept.")
    ap.add_argument("--include_points", action="store_true", help="Store cluster_dict['points'] arrays (RAM heavy).")
    ap.add_argument("--include_indices", action="store_true", help="Store cluster_dict['indices'] (recommended).")
    ap.add_argument("--out_struct_trace", type=str, default=str(OUT_STRUCT_TRACE_DEFAULT))
    ap.add_argument("--out_struct_npz", type=str, default=str(OUT_STRUCT_NPZ_DEFAULT))

    args = ap.parse_args()

    npz_in = Path(args.npz_in)
    upc_root = Path(args.upc_root)
    out_report = Path(args.out_report)
    out_npz = Path(args.out_npz)

    out_struct_trace = Path(args.out_struct_trace)
    out_struct_npz = Path(args.out_struct_npz)

    # ---- load
    xyz, pred, conf, xyz_source = load_pred_conf_and_xyz(npz_in, upc_root)
    print(f"[info] loaded xyz_source={xyz_source} N={xyz.shape[0]:,}")

    stats0 = scene_bbox_stats(xyz)
    xyz_m, units_used, scale_to_m = detect_units_and_scale_to_meters(xyz, args.units_override)
    stats1 = scene_bbox_stats(xyz_m)

    print(f"[units] units_used={units_used} scale_to_m={scale_to_m}")
    if args.print_sanity:
        print("[sanity/raw ] min:", fmt3(stats0["min"]), "max:", fmt3(stats0["max"]), "span:", fmt3(stats0["span"]), f"diag={stats0['diag']:.3f}")
        print("[sanity/m   ] min:", fmt3(stats1["min"]), "max:", fmt3(stats1["max"]), "span:", fmt3(stats1["span"]), f"diag={stats1['diag']:.3f}")

    # ---- optional RANSAC
    ransac_info = None
    if args.enable_ransac and xyz_m.shape[0] >= 1000:
        axes = UP_AXES
        if args.up_axis == "z":
            axes = [UP_AXES[0]]
        elif args.up_axis == "y":
            axes = [UP_AXES[1]]
        elif args.up_axis == "x":
            axes = [UP_AXES[2]]

        best_floor = None
        for up in axes:
            try:
                xyz_nf, keep_mask, info = ransac_remove_floor(
                    xyz_m,
                    distance_threshold_m=float(args.ransac_thresh_m),
                    ransac_n=int(args.ransac_n),
                    num_iterations=int(args.ransac_iters),
                    up_axis=up,
                )
                ok = (info["dot_up"] >= float(args.floor_dot_min)) and (info["inlier_ratio"] >= float(args.min_floor_inlier_ratio))
                score = float(info["dot_up"] + 5.0 * info["inlier_ratio"] + (10.0 if ok else 0.0))
                cand = (score, up, xyz_nf, keep_mask, info, ok)
                if best_floor is None or score > best_floor[0]:
                    best_floor = cand
            except Exception as e:
                print(f"[warn] ransac axis {up.tolist()} failed: {e}")

        if best_floor is not None:
            _, up_best, xyz_nf, keep_mask, info, ok = best_floor
            ransac_info = dict(info)
            ransac_info["up_axis"] = up_best.tolist()
            ransac_info["applied"] = bool(ok)
            if ok:
                xyz_m = xyz_nf
                pred = pred[keep_mask]
                conf = conf[keep_mask]
                print(f"[info] RANSAC applied. New N={xyz_m.shape[0]:,} inliers={int(info['num_inliers']):,} ({info['inlier_ratio']*100:.2f}%)")
            else:
                print(f"[info] RANSAC NOT applied. dot_up={info['dot_up']:.3f}, inlier_ratio={info['inlier_ratio']*100:.2f}%")

    # ---- parse groups
    skip_classes = set(parse_int_list(args.skip_classes))
    group_a = [c for c in parse_int_list(args.group_a) if (0 <= c < NUM_CLASSES) and (c not in skip_classes)]
    group_b = [c for c in parse_int_list(args.group_b) if (0 <= c < NUM_CLASSES) and (c not in skip_classes)]

    # ---- parse per-group lists
    gA_mp = parse_int_list(args.group_a_min_points_list)
    gB_mp = parse_int_list(args.group_b_min_points_list)
    gA_conf = parse_float_list(args.group_a_conf_min_list)
    gB_conf = parse_float_list(args.group_b_conf_min_list)
    gA_mcs = parse_int_list(args.group_a_min_cluster_size_raw_list)
    gB_mcs = parse_int_list(args.group_b_min_cluster_size_raw_list)

    voxel_bounds = parse_pair(args.voxel_bounds_m)
    eps_bounds = parse_pair(args.eps_bounds_m)
    direct_eps_bounds = parse_pair(args.direct_eps_bounds_m)

    # ---- instance output (full-res)
    instance_id_full = np.full((xyz_m.shape[0],), -1, dtype=np.int64)
    next_cluster_id = 0

    # ---- tiles
    bbox = scene_bbox_stats(xyz_m)
    tiles = iter_tiles_xy(bbox["min"], bbox["max"], float(args.tile_size_m))
    print(f"[tiles] tile_size={args.tile_size_m}m overlap={args.overlap_m}m -> {len(tiles)} tiles")

    tile_records: List[Dict[str, Any]] = []
    t_all0 = time.perf_counter()

    for (ix, iy, x0, x1, y0, y1) in tiles:
        core_mask = bounds_mask_xy(xyz_m, x0, x1, y0, y1)

        xm0 = x0 - float(args.overlap_m)
        xm1 = x1 + float(args.overlap_m)
        ym0 = y0 - float(args.overlap_m)
        ym1 = y1 + float(args.overlap_m)
        exp_mask = bounds_mask_xy(xyz_m, xm0, xm1, ym0, ym1)

        if int(np.sum(core_mask)) < 10_000:
            continue

        idx_exp = np.flatnonzero(exp_mask).astype(np.int64)
        xyz_tile = xyz_m[idx_exp]
        pred_tile = pred[idx_exp]
        conf_tile = conf[idx_exp]

        record: Dict[str, Any] = {
            "tile_ix": ix,
            "tile_iy": iy,
            "core_bounds": [x0, x1, y0, y1],
            "exp_bounds": [xm0, xm1, ym0, ym1],
            "N_core": int(np.sum(core_mask)),
            "N_exp": int(idx_exp.size),
            "groups": {},
        }

        def run_group(
            name: str,
            class_ids: List[int],
            mp_list: List[int],
            conf_list: List[float],
            mcs_list: List[int],
        ) -> Optional[Dict[str, Any]]:
            if len(class_ids) == 0:
                return None

            mask_g = np.zeros(pred_tile.shape[0], dtype=bool)
            for cid in class_ids:
                mask_g |= (pred_tile == cid)
            n_g = int(np.sum(mask_g))
            if n_g < int(args.min_points_in_tile):
                return {"ok": False, "reason": "TOO_FEW_POINTS_IN_TILE_GROUP", "points": n_g}

            best = choose_best_params_for_tile_group(
                xyz_tile_m=xyz_tile,
                pred_tile=pred_tile,
                conf_tile=conf_tile,
                class_ids=class_ids,
                conf_min_list=conf_list,
                min_points_list=mp_list,
                min_cluster_size_raw_list=mcs_list,
                voxel_bounds=voxel_bounds,
                eps_bounds=eps_bounds,
                eps_percentile=float(args.eps_percentile),
                seed=int(args.seed) + ix * 10007 + iy * 30011 + (1 if name == "A" else 2) * 123,
                time_budget_s=float(args.time_budget_s),
                max_points_per_class_eval=int(args.max_points_per_class_eval),
                knn_max_query=int(args.knn_max_query),
                retune_on_bad=bool(args.retune_on_bad),
            )
            best["points"] = n_g
            best["classes"] = class_ids
            return best

        bestA = run_group("A", group_a, gA_mp, gA_conf, gA_mcs)
        record["groups"]["A"] = bestA

        bestB = run_group("B", group_b, gB_mp, gB_conf, gB_mcs)
        record["groups"]["B"] = bestB

        for gname, best in [("A", bestA), ("B", bestB)]:
            if not isinstance(best, dict) or not best.get("ok", False):
                continue

            class_ids = best.get("classes", [])
            if not isinstance(class_ids, list) or len(class_ids) == 0:
                continue

            # NEW: pass direct DBSCAN controls
            next_cluster_id, apply_stats = apply_tile_group_clustering(
                xyz_m=xyz_m,
                pred=pred,
                conf=conf,
                tile_exp_mask=exp_mask,
                tile_core_mask=core_mask,
                class_ids=[int(c) for c in class_ids],
                voxel_m=float(best["voxel_m"]),
                eps_m=float(best["eps_m"]),
                min_points=int(best["min_points"]),
                conf_min=float(best["conf_min"]),
                global_instance_id=instance_id_full,
                next_cluster_id=next_cluster_id,
                direct_dbscan_max=int(args.direct_dbscan_max),
                direct_eps_from_raw=bool(args.direct_eps_from_raw),
                direct_eps_percentile=float(args.direct_eps_percentile),
                direct_eps_bounds=direct_eps_bounds,
                knn_max_query=int(args.knn_max_query),
                seed=int(args.seed) + ix * 10007 + iy * 30011 + (99 if gname == "A" else 199),
            )
            record["groups"][gname]["apply_stats"] = apply_stats

        tile_records.append(record)

        if (len(tile_records) % 5) == 0:
            done = int(np.sum(instance_id_full >= 0))
            print(f"[progress] tiles_done={len(tile_records)} assigned_points={done:,} next_cluster_id={next_cluster_id:,}")

    elapsed_all = float(time.perf_counter() - t_all0)
    assigned_total = int(np.sum(instance_id_full >= 0))

    # ---- Write report
    with open(out_report, "w", encoding="utf-8") as f:
        f.write("TILE-BASED AUTO VOXEL+DBSCAN REPORT\n")
        f.write("=" * 100 + "\n\n")
        f.write(f"npz_in: {npz_in}\n")
        f.write(f"xyz_source: {xyz_source}\n")
        f.write(f"units_used: {units_used}\n")
        f.write(f"scale_to_m: {scale_to_m}\n")
        f.write(f"N (after optional RANSAC): {xyz_m.shape[0]:,}\n")
        f.write(f"tile_size_m: {args.tile_size_m}\n")
        f.write(f"overlap_m: {args.overlap_m}\n")
        f.write(f"voxel_bounds_m: {voxel_bounds}\n")
        f.write(f"eps_bounds_m: {eps_bounds}\n")
        f.write(f"eps_percentile: {args.eps_percentile}\n")
        f.write(f"skip_classes: {sorted(list(skip_classes))}\n")
        f.write(f"group_A: {group_a}\n")
        f.write(f"group_B: {group_b}\n")
        f.write(f"direct_dbscan_max: {args.direct_dbscan_max}\n")
        f.write(f"direct_eps_from_raw: {bool(args.direct_eps_from_raw)}\n")
        f.write(f"direct_eps_percentile: {args.direct_eps_percentile}\n")
        f.write(f"direct_eps_bounds_m: {direct_eps_bounds}\n")
        f.write(f"assigned_total_points: {assigned_total:,}\n")
        f.write(f"next_cluster_id_final: {next_cluster_id:,}\n")
        f.write(f"elapsed_s_total: {elapsed_all:.2f}\n\n")

        write_section(f, "SCENE BBOX (METERS)")
        st = scene_bbox_stats(xyz_m)
        f.write(f"min:  {st['min'].tolist()}\n")
        f.write(f"max:  {st['max'].tolist()}\n")
        f.write(f"span: {st['span'].tolist()}\n")
        f.write(f"diag: {st['diag']:.6f}\n")

        write_section(f, "RANSAC INFO")
        if ransac_info is None:
            f.write("RANSAC: disabled or not run.\n")
        else:
            for k, v in ransac_info.items():
                f.write(f"{k}: {v}\n")

        write_section(f, "TILES SUMMARY")
        f.write(f"tiles_total_generated: {len(tiles)}\n")
        f.write(f"tiles_processed: {len(tile_records)}\n")

        write_section(f, "PER-TILE DETAILS")
        for rec in tile_records:
            f.write(f"\nTile ({rec['tile_ix']},{rec['tile_iy']})\n")
            f.write(f"  core_bounds: {rec['core_bounds']}\n")
            f.write(f"  exp_bounds:  {rec['exp_bounds']}\n")
            f.write(f"  N_core: {rec['N_core']:,}  N_exp: {rec['N_exp']:,}\n")

            for gname in ["A", "B"]:
                g = rec["groups"].get(gname)
                if not isinstance(g, dict):
                    continue
                f.write(f"  Group {gname}:\n")
                for k in [
                    "ok", "reason", "points", "voxel0_est", "eps0_est", "voxel_m", "eps_m", "min_points",
                    "conf_min", "min_cluster_size_raw", "score", "noise_rate", "clustered_rate",
                    "total_clusters", "total_kept_clusters", "collapse_flags", "giant_cluster_flags", "retuned"
                ]:
                    if k in g:
                        f.write(f"    {k}: {g[k]}\n")
                if "apply_stats" in g:
                    a = g["apply_stats"]
                    f.write(f"    apply_assigned_points: {a.get('assigned_points', 0)}\n")
                    f.write(f"    apply_new_clusters: {a.get('new_clusters', 0)}\n")

    # ---- Save instance output NPZ
    np.savez_compressed(
        out_npz,
        instance_id_full=instance_id_full.astype(np.int64, copy=False),
        tile_records=np.array(tile_records, dtype=object),
        meta=np.array([{
            "npz_in": str(npz_in),
            "xyz_source": xyz_source,
            "units_used": units_used,
            "scale_to_m": float(scale_to_m),
            "tile_size_m": float(args.tile_size_m),
            "overlap_m": float(args.overlap_m),
            "voxel_bounds_m": voxel_bounds,
            "eps_bounds_m": eps_bounds,
            "eps_percentile": float(args.eps_percentile),
            "skip_classes": sorted(list(skip_classes)),
            "group_A": group_a,
            "group_B": group_b,
            "direct_dbscan_max": int(args.direct_dbscan_max),
            "direct_eps_from_raw": bool(args.direct_eps_from_raw),
            "direct_eps_percentile": float(args.direct_eps_percentile),
            "direct_eps_bounds_m": direct_eps_bounds,
            "assigned_total_points": int(assigned_total),
            "next_cluster_id_final": int(next_cluster_id),
            "elapsed_s_total": float(elapsed_all),
        }], dtype=object),
    )

    print("\n✅ Done.")
    print(f"  report: {out_report}")
    print(f"  npz:    {out_npz}")
    print(f"  assigned_points: {assigned_total:,} / {xyz_m.shape[0]:,}")
    print(f"  clusters_created: {next_cluster_id:,}")
    print(f"  elapsed_s_total: {elapsed_all:.2f}")

    # ---- Export DBSCAN_clustering.py-style data structures (optional)
    per_class_raw = None
    per_class_kept = None
    if bool(args.export_clusters) or bool(return_clusters):
        meta = {
            "npz_in": str(npz_in),
            "xyz_source": xyz_source,
            "units_used": units_used,
            "scale_to_m": float(scale_to_m),
            "min_cluster_size_export": int(args.min_cluster_size_export),
            "include_points": bool(args.include_points),
            "include_indices": bool(args.include_indices),
            "assigned_total_points": int(assigned_total),
            "clusters_created": int(next_cluster_id),
        }
        per_class_raw, per_class_kept = export_instance_clusters_structures(
            instance_id_full=instance_id_full,
            pred_full=pred,
            conf_full=conf,
            xyz_full_m=xyz_m,
            min_cluster_size=int(args.min_cluster_size_export),
            skip_classes=skip_classes,
            include_points=bool(args.include_points),
            include_indices=bool(args.include_indices),
            out_trace=out_struct_trace,
            out_npz=out_struct_npz,
            meta=meta,
        )
        print(f"\n[export] trace: {out_struct_trace}")
        print(f"[export] npz:   {out_struct_npz}")

    if return_clusters:
        return instance_id_full, per_class_raw, per_class_kept

    return instance_id_full


if __name__ == "__main__":
    main(return_clusters=False)