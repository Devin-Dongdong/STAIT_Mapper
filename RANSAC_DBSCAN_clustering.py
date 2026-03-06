#!/usr/bin/env python3
"""
adaptive_per_class_dbscan_original_units.py
===========================================

Purpose
-------
Adaptive per-class DBSCAN clustering for semantically labeled point clouds,
while keeping the ORIGINAL coordinate units unchanged.

This script is designed for large indoor point clouds such as:
- S3DIS-style scenes
- XR / LiDAR reconstructed scenes
- RandLA-Net semantic labeling outputs

It clusters points into "instance-like" groups by processing each semantic
class separately and automatically estimating DBSCAN parameters from the
geometry of that class.

Key Idea
--------
Instead of brute-force tuning over many parameter combinations, this script:

1) Splits points by semantic class
2) Estimates local spacing scale per class from k-nearest-neighbor distances
3) Derives class-specific:
   - DBSCAN eps
   - voxel size
4) Chooses raw DBSCAN or voxel DBSCAN automatically based on class size
5) Produces globally unique instance IDs across all classes

Why this is useful
------------------
Different semantic classes have different geometry and density:
- chairs are compact
- tables are broader
- columns are tall and dense
- clutter is irregular

So one global DBSCAN eps is often not ideal.

This script uses per-class adaptive parameters:
    spacing_scale -> eps_class, voxel_class

Important Unit Note
-------------------
This version DOES NOT detect or convert units.

All coordinates remain in their ORIGINAL units, and all derived parameters
(voxel size, eps, RANSAC threshold, box extents) are in those SAME original units.

That means:
- if your input xyz is in meters, outputs are in meters
- if your input xyz is in centimeters, outputs are in centimeters
- if your input xyz is in millimeters, outputs are in millimeters

So you must choose command-line values consistently with your original data units.

Inputs
------
Default NPZ input:
    /home/devin_dongdong/projects/STAIT_Mapper/output/upc_pred_conf_full_kdtree.npz

Expected NPZ arrays:
    pred_full : (N,) int32
        Semantic class prediction per point.
    conf_full : (N,) float32
        Confidence per point. Used for reporting cluster mean confidence only.
    xyz_full : (N,3) float32 or float64, optional
        Point coordinates in original units.

If xyz_full is not present, the script will optionally try to load xyz from UPC.

Expected semantic class convention:
    0: ceiling
    1: floor
    2: wall
    3: beam
    4: column
    5: window
    6: door
    7: table
    8: chair
    9: sofa
    10: bookcase
    11: board
    12: clutter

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

Returned values
---------------
When called as:

    result = main(return_clusters=True, include_points=True)

the function returns a dictionary:

    result
     ├── xyz
     ├── pred
     ├── conf
     ├── instance_id
     ├── keep_mask_from_raw
     ├── per_class_params
     └── per_class_raw

Outputs
-------
Output directory:
    /home/devin_dongdong/projects/STAIT_Mapper/output/

Files produced:
    adaptive_dbscan_instances.npz
    adaptive_dbscan_report.txt

Pipeline
--------
1) Load xyz, pred, conf
2) Keep xyz in original units
3) Optional floor removal with RANSAC
4) For each semantic class:
   a) estimate local spacing using sampled kNN distances
   b) derive eps and voxel size
   c) choose raw DBSCAN or voxel DBSCAN
   d) cluster points
   e) keep only clusters above min_cluster_size_raw
   f) compute cluster summaries (AABB / OBB / confidence / indices / points)
5) Assign globally unique instance IDs
6) Write report + save NPZ
7) Optionally return in-memory cluster structures

Notes
-----
- DBSCAN uses only XYZ distances.
- Confidence is not used for pre-filtering; all points of each class are clustered.
- Confidence is still reported as mean cluster confidence.
- This script is intended for instance-style grouping, not semantic labeling.
- "Stuff" classes like ceiling/floor/wall are skipped by default.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import open3d as o3d


# ============================================================
# Default paths
# ============================================================
NPZ_IN_DEFAULT = Path("/home/devin_dongdong/projects/STAIT_Mapper/output/upc_pred_conf_full_kdtree.npz")
UPC_ROOT_DEFAULT = Path("/home/devin_dongdong/projects/STAIT_Mapper/CMU/UnifiedPointCloud_core")

OUT_DIR = Path("/home/devin_dongdong/projects/STAIT_Mapper/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_NPZ = OUT_DIR / "adaptive_dbscan_instances.npz"
OUT_REPORT = OUT_DIR / "adaptive_dbscan_report.txt"


# ============================================================
# Semantic classes
# ============================================================
S3DIS_CLASSES_13 = [
    "ceiling", "floor", "wall", "beam", "column", "window", "door",
    "table", "chair", "sofa", "bookcase", "board", "clutter"
]
NUM_CLASSES = 13
DEFAULT_SKIP_CLASSES = {0, 1, 2}


# ============================================================
# RANSAC candidate up axes
# ============================================================
UP_AXES = [
    np.array([0.0, 0.0, 1.0], dtype=np.float64),
    np.array([0.0, 1.0, 0.0], dtype=np.float64),
    np.array([1.0, 0.0, 0.0], dtype=np.float64),
]


def write_section(f, title: str) -> None:
    f.write("\n" + "=" * 96 + "\n")
    f.write(title + "\n")
    f.write("=" * 96 + "\n")


def normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v)) + 1e-12
    return v / n


def fmt3(v: np.ndarray) -> str:
    return f"[{v[0]:.3f}, {v[1]:.3f}, {v[2]:.3f}]"


def parse_int_list(s: str) -> List[int]:
    return [int(x.strip()) for x in s.split(",") if x.strip()]


def parse_classes(s: str) -> List[int]:
    s = s.strip()
    if "-" in s and "," not in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x.strip()) for x in s.split(",") if x.strip()]


def clamp(x: float, x_min: float, x_max: float) -> float:
    return max(x_min, min(x, x_max))


def scene_bbox_stats(xyz: np.ndarray) -> Dict[str, Any]:
    mins = xyz.min(axis=0)
    maxs = xyz.max(axis=0)
    span = maxs - mins
    diag = float(np.linalg.norm(span))
    return {
        "min": mins.astype(np.float64),
        "max": maxs.astype(np.float64),
        "span": span.astype(np.float64),
        "diag": diag,
    }


def load_pred_conf_and_xyz(npz_path: Path, upc_root: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray, str]:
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
    xyz = np.asarray(upc.pcd.points, dtype=np.float32)

    n = min(xyz.shape[0], pred.shape[0], conf.shape[0])
    xyz = xyz[:n]
    pred = pred[:n]
    conf = conf[:n]
    return xyz, pred, conf, "upc"


def ransac_remove_floor(
    xyz: np.ndarray,
    *,
    distance_threshold: float,
    ransac_n: int,
    num_iterations: int,
    up_axis: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(xyz.astype(np.float64, copy=False))

    plane_model, inliers = pcd.segment_plane(
        distance_threshold=float(distance_threshold),
        ransac_n=int(ransac_n),
        num_iterations=int(num_iterations),
    )

    a, b, c, d = [float(v) for v in plane_model]
    normal = np.array([a, b, c], dtype=np.float64)
    normal_u = normalize(normal)
    up_u = normalize(up_axis)
    dot_up = float(abs(np.dot(normal_u, up_u)))

    inliers = np.asarray(inliers, dtype=np.int64)
    keep_mask = np.ones((xyz.shape[0],), dtype=bool)
    keep_mask[inliers] = False

    info = {
        "plane_a": a,
        "plane_b": b,
        "plane_c": c,
        "plane_d": d,
        "num_inliers": float(inliers.size),
        "inlier_ratio": float(inliers.size / max(1, xyz.shape[0])),
        "dot_up": dot_up,
    }
    return xyz[keep_mask], keep_mask, info


def sample_indices(n: int, k: int, seed: int) -> np.ndarray:
    if n <= k:
        return np.arange(n, dtype=np.int64)
    rng = np.random.default_rng(seed)
    return rng.choice(n, size=k, replace=False).astype(np.int64)


def estimate_spacing_scale_knn(
    pts: np.ndarray,
    *,
    sample_size: int,
    knn_k: int,
    percentile: float,
    seed: int,
) -> Dict[str, Any]:
    n = int(pts.shape[0])
    idx = sample_indices(n, min(sample_size, n), seed=seed)
    pts_s = pts[idx].astype(np.float64, copy=False)

    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts_s)
    tree = o3d.geometry.KDTreeFlann(pcd)

    query_k = int(knn_k) + 1
    kth_dists = np.empty((pts_s.shape[0],), dtype=np.float64)

    for i in range(pts_s.shape[0]):
        _, _, d2 = tree.search_knn_vector_3d(pts_s[i], query_k)
        d2 = np.asarray(d2, dtype=np.float64)
        if d2.size < query_k:
            kth_dists[i] = 0.0 if d2.size == 0 else float(np.sqrt(d2[-1]))
        else:
            kth_dists[i] = float(np.sqrt(d2[-1]))

    positive = kth_dists[kth_dists > 1e-12]
    if positive.size == 0:
        spacing = 0.0
        d_used = kth_dists
    else:
        d_used = positive
        spacing = float(np.percentile(d_used, percentile))

    return {
        "spacing_scale": float(spacing),
        "used_sample_size": int(pts_s.shape[0]),
        "used_k": int(knn_k),
        "percentile": float(percentile),
        "knn_min": float(np.min(d_used)) if d_used.size else 0.0,
        "knn_p25": float(np.percentile(d_used, 25)) if d_used.size else 0.0,
        "knn_p50": float(np.percentile(d_used, 50)) if d_used.size else 0.0,
        "knn_p60": float(np.percentile(d_used, 60)) if d_used.size else 0.0,
        "knn_p75": float(np.percentile(d_used, 75)) if d_used.size else 0.0,
        "knn_p90": float(np.percentile(d_used, 90)) if d_used.size else 0.0,
        "knn_max": float(np.max(d_used)) if d_used.size else 0.0,
    }


def derive_adaptive_params(
    spacing_scale: float,
    *,
    voxel_scale: float,
    eps_scale: float,
    min_voxel: float,
    max_voxel: float,
    min_eps: float,
    max_eps: float,
) -> Tuple[float, float]:
    voxel = clamp(voxel_scale * spacing_scale, min_voxel, max_voxel)
    eps = clamp(eps_scale * spacing_scale, min_eps, max_eps)
    return float(voxel), float(eps)


def voxel_keys(xyz: np.ndarray, voxel: float) -> np.ndarray:
    q = np.floor(xyz / float(voxel)).astype(np.int64)
    dt = np.dtype([("x", np.int64), ("y", np.int64), ("z", np.int64)])
    return q.view(dt).reshape(-1)


def voxelize_centroids(xyz: np.ndarray, voxel: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    keys = voxel_keys(xyz, voxel)
    order = np.argsort(keys, kind="mergesort")
    keys_s = keys[order]
    xyz_s = xyz[order]

    uniq, first = np.unique(keys_s, return_index=True)
    ends = np.concatenate([first[1:], np.array([keys_s.shape[0]], dtype=first.dtype)])

    m = uniq.shape[0]
    centroids = np.empty((m, 3), dtype=np.float32)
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
    if pts.shape[0] == 0:
        return np.empty((0,), dtype=np.int32)

    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64, copy=False))
    return np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )


def remap_clusters_keep_min_size(
    labels: np.ndarray,
    min_cluster_size: int,
) -> Tuple[np.ndarray, Dict[int, int]]:
    out = np.full(labels.shape, -1, dtype=np.int32)
    uniq = np.unique(labels)
    uniq = uniq[uniq >= 0]

    mapping: Dict[int, int] = {}
    next_id = 0

    for old in uniq:
        mask = labels == old
        size = int(mask.sum())
        if size < min_cluster_size:
            continue
        out[mask] = next_id
        mapping[int(old)] = int(next_id)
        next_id += 1

    return out, mapping


def safe_compute_cluster_boxes(cluster_pts: np.ndarray) -> Dict[str, Any]:
    if cluster_pts.shape[0] == 0:
        return {
            "aabb_min": np.zeros((3,), dtype=np.float32),
            "aabb_max": np.zeros((3,), dtype=np.float32),
            "obb_center": np.zeros((3,), dtype=np.float32),
            "obb_extent": np.zeros((3,), dtype=np.float32),
            "obb_status": "EMPTY",
        }

    aabb_min = cluster_pts.min(axis=0).astype(np.float32)
    aabb_max = cluster_pts.max(axis=0).astype(np.float32)

    obb_center = np.zeros((3,), dtype=np.float32)
    obb_extent = np.zeros((3,), dtype=np.float32)
    obb_status = "NOT_ATTEMPTED"

    try:
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(cluster_pts.astype(np.float64, copy=False))
        obb = pcd.get_oriented_bounding_box()
        obb_center = np.asarray(obb.center, dtype=np.float32)
        obb_extent = np.asarray(obb.extent, dtype=np.float32)
        obb_status = "OK"
    except Exception as e:
        obb_status = f"FAILED: {type(e).__name__}"

    return {
        "aabb_min": aabb_min,
        "aabb_max": aabb_max,
        "obb_center": obb_center,
        "obb_extent": obb_extent,
        "obb_status": obb_status,
    }


def build_cluster_dicts(
    *,
    class_id: int,
    pts: np.ndarray,
    conf_cls: np.ndarray,
    raw_index_global: np.ndarray,
    labels_kept: np.ndarray,
    include_points: bool,
    cluster_id_offset: int,
) -> Tuple[List[Dict[str, Any]], int]:
    cluster_dicts: List[Dict[str, Any]] = []
    uniq = np.unique(labels_kept)
    uniq = uniq[uniq >= 0]

    next_global = cluster_id_offset

    for local_id in uniq:
        mask = labels_kept == local_id
        cluster_pts = pts[mask]
        cluster_conf = conf_cls[mask]
        cluster_idx = raw_index_global[mask]

        box_info = safe_compute_cluster_boxes(cluster_pts)

        d: Dict[str, Any] = {
            "class_id": int(class_id),
            "cluster_id": int(next_global),
            "num_points": int(cluster_pts.shape[0]),
            "confidence": float(np.mean(cluster_conf)) if cluster_conf.size else 0.0,
            "aabb_min": box_info["aabb_min"],
            "aabb_max": box_info["aabb_max"],
            "obb_center": box_info["obb_center"],
            "obb_extent": box_info["obb_extent"],
            "obb_status": box_info["obb_status"],
            "indices": cluster_idx.astype(np.int64, copy=False),
        }

        if include_points:
            d["points"] = cluster_pts.astype(np.float32, copy=False)

        cluster_dicts.append(d)
        next_global += 1

    return cluster_dicts, next_global


def cluster_one_class_adaptive(
    *,
    pts: np.ndarray,
    conf_cls: np.ndarray,
    raw_index_global: np.ndarray,
    class_id: int,
    sample_size_spacing: int,
    knn_k: int,
    knn_percentile: float,
    voxel_scale: float,
    eps_scale: float,
    min_voxel: float,
    max_voxel: float,
    min_eps: float,
    max_eps: float,
    raw_dbscan_max_points: int,
    dbscan_min_points: int,
    min_cluster_size_raw: int,
    seed: int,
    cluster_id_offset: int,
    include_points: bool,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    n_raw = int(pts.shape[0])

    if n_raw < max(30, dbscan_min_points * 3):
        return {
            "ok": False,
            "class_id": int(class_id),
            "reason": "TOO_FEW_POINTS",
            "raw_points": n_raw,
            "cluster_dicts": [],
            "next_global_cluster_id": cluster_id_offset,
        }

    spacing_info = estimate_spacing_scale_knn(
        pts,
        sample_size=sample_size_spacing,
        knn_k=knn_k,
        percentile=knn_percentile,
        seed=seed + class_id * 10007,
    )
    spacing = float(spacing_info["spacing_scale"])

    if not np.isfinite(spacing) or spacing <= 0.0:
        return {
            "ok": False,
            "class_id": int(class_id),
            "reason": "INVALID_SPACING_ESTIMATE",
            "raw_points": n_raw,
            "spacing_info": spacing_info,
            "cluster_dicts": [],
            "next_global_cluster_id": cluster_id_offset,
        }

    voxel, eps = derive_adaptive_params(
        spacing,
        voxel_scale=voxel_scale,
        eps_scale=eps_scale,
        min_voxel=min_voxel,
        max_voxel=max_voxel,
        min_eps=min_eps,
        max_eps=max_eps,
    )

    use_raw = n_raw <= int(raw_dbscan_max_points)

    if use_raw:
        labels_raw = dbscan_labels(pts, eps=eps, min_points=dbscan_min_points)
        mode = "raw"
        voxel_count = 0
        centroid_cluster_count = 0
    else:
        centroids, inv, _ = voxelize_centroids(pts, voxel=voxel)
        voxel_count = int(centroids.shape[0])

        if voxel_count < dbscan_min_points:
            return {
                "ok": False,
                "class_id": int(class_id),
                "reason": "TOO_FEW_VOXELS",
                "raw_points": n_raw,
                "spacing_info": spacing_info,
                "spacing_scale": spacing,
                "voxel": voxel,
                "eps": eps,
                "voxels": voxel_count,
                "cluster_dicts": [],
                "next_global_cluster_id": cluster_id_offset,
            }

        labels_cent = dbscan_labels(centroids, eps=eps, min_points=dbscan_min_points)
        centroid_cluster_count = int(labels_cent.max() + 1) if labels_cent.size and labels_cent.max() >= 0 else 0
        labels_raw = labels_cent[inv]
        mode = "voxel"

    n_clusters_before = int(labels_raw.max() + 1) if labels_raw.size and labels_raw.max() >= 0 else 0
    noise_before = int(np.sum(labels_raw < 0))

    labels_kept, mapping = remap_clusters_keep_min_size(labels_raw, min_cluster_size=min_cluster_size_raw)
    n_clusters_after = len(mapping)
    noise_after = int(np.sum(labels_kept < 0))

    keep_non_noise = labels_kept >= 0
    kept_global_indices = raw_index_global[keep_non_noise]
    kept_instance_local = labels_kept[keep_non_noise]

    cluster_sizes = []
    if n_clusters_after > 0:
        for cid_local in range(n_clusters_after):
            cluster_sizes.append(int(np.sum(labels_kept == cid_local)))

    cluster_dicts, next_global_cluster_id = build_cluster_dicts(
        class_id=class_id,
        pts=pts,
        conf_cls=conf_cls,
        raw_index_global=raw_index_global,
        labels_kept=labels_kept,
        include_points=include_points,
        cluster_id_offset=cluster_id_offset,
    )

    elapsed = float(time.perf_counter() - t0)

    return {
        "ok": True,
        "class_id": int(class_id),
        "mode": mode,
        "raw_points": n_raw,
        "kept_points": int(kept_global_indices.size),
        "noise_points_before_size_filter": int(noise_before),
        "noise_points_after_size_filter": int(noise_after),
        "spacing_info": spacing_info,
        "spacing_scale": float(spacing),
        "voxel": float(voxel),
        "eps": float(eps),
        "dbscan_min_points": int(dbscan_min_points),
        "min_cluster_size_raw": int(min_cluster_size_raw),
        "voxels": int(voxel_count),
        "centroid_clusters_before_size_filter": int(centroid_cluster_count),
        "clusters_before_size_filter": int(n_clusters_before),
        "clusters_after_size_filter": int(n_clusters_after),
        "cluster_size_min": int(np.min(cluster_sizes)) if cluster_sizes else 0,
        "cluster_size_med": int(np.median(cluster_sizes)) if cluster_sizes else 0,
        "cluster_size_max": int(np.max(cluster_sizes)) if cluster_sizes else 0,
        "elapsed_s": elapsed,
        "kept_global_indices": kept_global_indices,
        "kept_instance_local": kept_instance_local,
        "cluster_dicts": cluster_dicts,
        "next_global_cluster_id": next_global_cluster_id,
    }


def main(
    return_clusters: bool = False,
    include_points: bool = True,
) -> Optional[Dict[str, Any]]:
    ap = argparse.ArgumentParser()

    ap.add_argument("--npz_in", type=str, default=str(NPZ_IN_DEFAULT))
    ap.add_argument("--upc_root", type=str, default=str(UPC_ROOT_DEFAULT))

    ap.add_argument("--print_sanity", action="store_true")

    # RANSAC values must be in ORIGINAL xyz units
    ap.add_argument("--enable_ransac", action="store_true")
    ap.add_argument("--ransac_thresh", type=float, default=0.03)
    ap.add_argument("--ransac_n", type=int, default=3)
    ap.add_argument("--ransac_iters", type=int, default=2000)
    ap.add_argument("--floor_dot_min", type=float, default=0.90)
    ap.add_argument("--min_floor_inlier_ratio", type=float, default=0.03)
    ap.add_argument("--up_axis", choices=["auto", "z", "y", "x"], default="auto")

    ap.add_argument("--skip_classes", type=str, default="0,1,2")
    ap.add_argument("--classes", type=str, default="0-12")

    ap.add_argument("--sample_size_spacing", type=int, default=100000)
    ap.add_argument("--knn_k", type=int, default=8)
    ap.add_argument("--knn_percentile", type=float, default=60.0)

    # These values are also in ORIGINAL xyz units
    ap.add_argument("--voxel_scale", type=float, default=0.5)
    ap.add_argument("--eps_scale", type=float, default=1.8)

    ap.add_argument("--min_voxel", type=float, default=0.02)
    ap.add_argument("--max_voxel", type=float, default=0.12)
    ap.add_argument("--min_eps", type=float, default=0.05)
    ap.add_argument("--max_eps", type=float, default=0.40)

    ap.add_argument("--raw_dbscan_max_points", type=int, default=200000)
    ap.add_argument("--dbscan_min_points", type=int, default=20)
    ap.add_argument("--min_cluster_size_raw", type=int, default=100)

    ap.add_argument("--seed", type=int, default=0)

    args = ap.parse_args()

    npz_in = Path(args.npz_in)
    upc_root = Path(args.upc_root)

    xyz, pred, conf, xyz_source = load_pred_conf_and_xyz(npz_in, upc_root)
    n_original = int(xyz.shape[0])

    print(f"[info] loaded xyz_source={xyz_source} N={n_original:,}")
    print("[units] keeping ORIGINAL coordinate units (no unit detection, no conversion)")

    stats = scene_bbox_stats(xyz)
    if args.print_sanity:
        print("[sanity] min:", fmt3(stats["min"]), "max:", fmt3(stats["max"]), "span:", fmt3(stats["span"]), f"diag={stats['diag']:.3f}")

    keep_mask_from_raw = np.ones((n_original,), dtype=bool)

    ransac_info = None
    if args.enable_ransac and xyz.shape[0] >= 1000:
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
                xyz_nf, keep_mask_local, info = ransac_remove_floor(
                    xyz,
                    distance_threshold=float(args.ransac_thresh),
                    ransac_n=int(args.ransac_n),
                    num_iterations=int(args.ransac_iters),
                    up_axis=up,
                )
                ok = (info["dot_up"] >= float(args.floor_dot_min)) and (info["inlier_ratio"] >= float(args.min_floor_inlier_ratio))
                score = float(info["dot_up"] + 5.0 * info["inlier_ratio"] + (10.0 if ok else 0.0))
                cand = (score, up, xyz_nf, keep_mask_local, info, ok)
                if best_floor is None or score > best_floor[0]:
                    best_floor = cand
            except Exception as e:
                print(f"[warn] RANSAC axis {up.tolist()} failed: {e}")

        if best_floor is not None:
            _, up_best, xyz_nf, keep_mask_local, info, ok = best_floor
            ransac_info = dict(info)
            ransac_info["up_axis"] = up_best.tolist()
            ransac_info["applied"] = bool(ok)

            if ok:
                xyz = xyz_nf
                pred = pred[keep_mask_local]
                conf = conf[keep_mask_local]

                keep_mask_new = np.zeros_like(keep_mask_from_raw)
                keep_mask_new[np.flatnonzero(keep_mask_from_raw)[keep_mask_local]] = True
                keep_mask_from_raw = keep_mask_new

                print(f"[info] RANSAC applied. New N={xyz.shape[0]:,} removed={int(info['num_inliers']):,}")
            else:
                print(f"[info] RANSAC not applied. dot_up={info['dot_up']:.3f} inlier_ratio={info['inlier_ratio']*100:.2f}%")

    skip_classes = set(parse_int_list(args.skip_classes))
    classes = [c for c in parse_classes(args.classes) if 0 <= c < NUM_CLASSES]

    uniq, cnt = np.unique(pred, return_counts=True)
    dist = {int(u): int(c) for u, c in zip(uniq, cnt)}
    print("[sanity] pred distribution:")
    for cid in sorted(dist.keys(), key=lambda k: dist[k], reverse=True):
        name = S3DIS_CLASSES_13[cid] if 0 <= cid < len(S3DIS_CLASSES_13) else str(cid)
        print(f"  class {cid:02d} ({name:>8}): {dist[cid]:,}")

    n_filtered = int(xyz.shape[0])
    instance_id = np.full((n_filtered,), -1, dtype=np.int32)

    global_next_instance = 0
    per_class_params: List[Dict[str, Any]] = []
    per_class_raw: Dict[int, List[Dict[str, Any]]] = {}
    total_kept_points = 0

    print("\n[info] start adaptive per-class clustering...")
    t_all = time.perf_counter()

    for cid in classes:
        if cid in skip_classes:
            name = S3DIS_CLASSES_13[cid]
            print(f"[skip] class {cid:02d} ({name}) - skip_classes")
            per_class_params.append({
                "class_id": int(cid),
                "class_name": name,
                "ok": False,
                "reason": "SKIPPED_BY_CONFIG",
            })
            per_class_raw[cid] = []
            continue

        class_mask = pred == cid
        class_idx_global = np.flatnonzero(class_mask).astype(np.int64)
        pts_cls = xyz[class_idx_global]
        conf_cls = conf[class_idx_global]

        name = S3DIS_CLASSES_13[cid] if 0 <= cid < len(S3DIS_CLASSES_13) else str(cid)
        print(f"\n[class] {cid:02d} ({name}) raw_points={pts_cls.shape[0]:,}")

        res = cluster_one_class_adaptive(
            pts=pts_cls,
            conf_cls=conf_cls,
            raw_index_global=class_idx_global,
            class_id=cid,
            sample_size_spacing=int(args.sample_size_spacing),
            knn_k=int(args.knn_k),
            knn_percentile=float(args.knn_percentile),
            voxel_scale=float(args.voxel_scale),
            eps_scale=float(args.eps_scale),
            min_voxel=float(args.min_voxel),
            max_voxel=float(args.max_voxel),
            min_eps=float(args.min_eps),
            max_eps=float(args.max_eps),
            raw_dbscan_max_points=int(args.raw_dbscan_max_points),
            dbscan_min_points=int(args.dbscan_min_points),
            min_cluster_size_raw=int(args.min_cluster_size_raw),
            seed=int(args.seed),
            cluster_id_offset=global_next_instance,
            include_points=include_points,
        )

        if not res["ok"]:
            print(f"  -> FAILED: {res['reason']}")
            per_class_params.append({
                "class_id": int(cid),
                "class_name": name,
                **{k: v for k, v in res.items() if k not in ("cluster_dicts", "kept_global_indices", "kept_instance_local")}
            })
            per_class_raw[cid] = []
            continue

        kept_global_indices = res["kept_global_indices"]
        kept_instance_local = res["kept_instance_local"]
        cluster_dicts = res["cluster_dicts"]

        if kept_global_indices.size > 0:
            instance_id[kept_global_indices] = kept_instance_local + global_next_instance

        global_next_instance = int(res["next_global_cluster_id"])
        total_kept_points += int(kept_global_indices.size)
        per_class_raw[cid] = cluster_dicts

        print(
            f"  -> mode={res['mode']} spacing={res['spacing_scale']:.4f} "
            f"voxel={res['voxel']:.4f} eps={res['eps']:.4f} "
            f"clusters={res['clusters_after_size_filter']} kept_points={res['kept_points']:,} "
            f"noise_after={res['noise_points_after_size_filter']:,} time={res['elapsed_s']:.2f}s"
        )

        keep_summary = {
            k: v for k, v in res.items()
            if k not in ("kept_global_indices", "kept_instance_local", "cluster_dicts")
        }
        keep_summary["class_name"] = name
        per_class_params.append(keep_summary)

    elapsed_all = float(time.perf_counter() - t_all)
    total_instances = int(instance_id.max() + 1) if instance_id.size and instance_id.max() >= 0 else 0
    total_noise = int(np.sum(instance_id < 0))

    np.savez_compressed(
        OUT_NPZ,
        xyz=xyz.astype(np.float32, copy=False),
        pred=pred.astype(np.int32, copy=False),
        conf=conf.astype(np.float32, copy=False),
        instance_id=instance_id.astype(np.int32, copy=False),
        keep_mask_from_raw=keep_mask_from_raw,
        per_class_params=np.array([per_class_params], dtype=object),
    )

    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("ADAPTIVE PER-CLASS DBSCAN REPORT (ORIGINAL UNITS)\n")
        f.write("=" * 96 + "\n\n")
        f.write(f"npz_in: {npz_in}\n")
        f.write(f"xyz_source: {xyz_source}\n")
        f.write("units_mode: original_units_kept\n")
        f.write(f"N original: {n_original:,}\n")
        f.write(f"N after optional RANSAC: {xyz.shape[0]:,}\n")

        write_section(f, "SCENE BBOX (ORIGINAL UNITS)")
        st = scene_bbox_stats(xyz)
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

        write_section(f, "GLOBAL SUMMARY")
        f.write(f"total_instances: {total_instances}\n")
        f.write(f"total_clustered_points: {total_kept_points}\n")
        f.write(f"total_noise_points: {total_noise}\n")
        f.write(f"elapsed_total_s: {elapsed_all:.3f}\n")

        write_section(f, "PER-CLASS SUMMARY")
        for item in per_class_params:
            cid = item.get("class_id", -1)
            cname = item.get("class_name", str(cid))
            f.write(f"\nClass {cid} ({cname})\n")
            for k, v in item.items():
                if k in ("class_id", "class_name"):
                    continue
                f.write(f"  {k}: {v}\n")

    print("\n✅ Done.")
    print(f"  output npz : {OUT_NPZ}")
    print(f"  report     : {OUT_REPORT}")
    print(f"  total_instances={total_instances}")
    print(f"  clustered_points={total_kept_points:,}")
    print(f"  noise_points={total_noise:,}")
    print(f"  elapsed_total_s={elapsed_all:.2f}s")

    if return_clusters:
        return {
            "xyz": xyz,
            "pred": pred,
            "conf": conf,
            "instance_id": instance_id,
            "keep_mask_from_raw": keep_mask_from_raw,
            "per_class_params": per_class_params,
            "per_class_raw": per_class_raw,
        }

    return None


if __name__ == "__main__":
    main(return_clusters=False, include_points=False)