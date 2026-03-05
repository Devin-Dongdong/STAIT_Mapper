#!/usr/bin/env python3
"""
auto_voxel_dbscan_tuner.py
=========================

Purpose
-------
Automatically tune voxel size and DBSCAN parameters for large (multi-million) indoor point clouds.

Key Fixes vs earlier version
----------------------------
1) AUTO UNIT DETECTION + conversion to METERS internally (prevents cm/m mismatch).
2) Sanity prints for bbox/span + voxelization voxel count.
3) Penalize "0 clusters everywhere" so broken runs do NOT become "best".
4) Provide args in METERS (recommended). You can override units if needed.

Pipeline (per evaluation)
-------------------------
1) Load xyz_full + pred_full + conf_full
2) Convert xyz to meters (auto-detected or forced)
3) Optional: RANSAC remove floor plane FIRST
4) For each semantic class (object-like):
   - Optional confidence filter
   - Voxelize points (voxel_size_m)
   - Cluster voxel centroids with DBSCAN (eps_m, min_points)
   - Map centroid labels back to raw sample via voxel index
5) Score each parameter combination; pick best.
6) Write report + save best params.

Outputs
-------
/home/devin_dongdong/projects/STAIT_Mapper/output/
- voxel_dbscan_tuning_report.txt
- voxel_dbscan_best_params.npz

Notes
-----
- DBSCAN uses ONLY XYZ distances.
- Confidence filter is optional (pre-filter).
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
OUT_REPORT = OUT_DIR / "voxel_dbscan_tuning_report.txt"
OUT_BEST_NPZ = OUT_DIR / "voxel_dbscan_best_params.npz"


# ======================
# Semantic class names
# ======================
S3DIS_CLASSES_13 = [
    "ceiling", "floor", "wall", "beam", "column", "window", "door",
    "table", "chair", "sofa", "bookcase", "board", "clutter"
]
NUM_CLASSES = 13

# "Stuff" classes to usually skip in instance clustering
DEFAULT_SKIP_CLASSES = {0, 1, 2}  # ceiling/floor/wall


# ======================
# RANSAC defaults (meters)
# ======================
UP_AXES = [
    np.array([0.0, 0.0, 1.0], dtype=np.float64),
    np.array([0.0, 1.0, 0.0], dtype=np.float64),
    np.array([1.0, 0.0, 0.0], dtype=np.float64),
]


def write_section(f, title: str) -> None:
    f.write("\n" + "=" * 92 + "\n")
    f.write(title + "\n")
    f.write("=" * 92 + "\n")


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

    # Load xyz from UPC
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


def normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v)) + 1e-12
    return v / n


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


def detect_units_and_scale_to_meters(xyz: np.ndarray, units_override: str) -> Tuple[np.ndarray, str, float]:
    """
    Returns xyz_meters, detected_units, scale_to_m

    Heuristic based on scene diagonal:
      - typical indoor scene diagonal in meters ~ 5 to 100
    """
    if units_override != "auto":
        if units_override == "m":
            return xyz, "m(forced)", 1.0
        if units_override == "cm":
            return (xyz * 0.01).astype(np.float32, copy=False), "cm(forced)", 0.01
        if units_override == "mm":
            return (xyz * 0.001).astype(np.float32, copy=False), "mm(forced)", 0.001
        raise ValueError(f"Invalid units_override: {units_override}")

    stats = scene_bbox_stats(xyz)
    diag = stats["diag"]

    # Heuristic thresholds (tuned for indoor scenes)
    # If diag is ~5..200 => likely meters
    # If diag is ~500..20000 => likely centimeters
    # If diag is ~5000..200000 => likely millimeters
    if 5.0 <= diag <= 200.0:
        return xyz, "m(auto)", 1.0
    if 200.0 < diag <= 20000.0:
        # probably centimeters
        return (xyz * 0.01).astype(np.float32, copy=False), "cm(auto)", 0.01
    if diag > 20000.0:
        # probably millimeters
        return (xyz * 0.001).astype(np.float32, copy=False), "mm(auto)", 0.001

    # Very tiny diag => degenerate / collapsed
    # Assume meters but warn
    return xyz, "m(auto, tiny_diag_warn)", 1.0


def ransac_remove_floor(
    xyz_m: np.ndarray,
    *,
    distance_threshold_m: float,
    ransac_n: int,
    num_iterations: int,
    up_axis: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """
    Returns:
      xyz_no_floor, keep_mask, info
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


def voxel_keys(xyz_m: np.ndarray, voxel_m: float) -> np.ndarray:
    q = np.floor(xyz_m / float(voxel_m)).astype(np.int64)
    dt = np.dtype([("x", np.int64), ("y", np.int64), ("z", np.int64)])
    return q.view(dt).reshape(-1)


def voxelize_centroids(xyz_m: np.ndarray, voxel_m: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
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
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts.astype(np.float64, copy=False))
    labels = np.asarray(
        pcd.cluster_dbscan(eps=float(eps), min_points=int(min_points), print_progress=False),
        dtype=np.int32,
    )
    return labels


def sample_indices(n: int, k: int, seed: int) -> np.ndarray:
    if n <= k:
        return np.arange(n, dtype=np.int64)
    rng = np.random.default_rng(seed)
    return rng.choice(n, size=k, replace=False).astype(np.int64)


def evaluate_params(
    *,
    xyz_m: np.ndarray,
    pred: np.ndarray,
    conf: np.ndarray,
    classes: List[int],
    skip_classes: set[int],
    conf_min: float,
    voxel_m: float,
    eps_m: float,
    min_points: int,
    min_cluster_size_raw: int,
    max_points_per_class: int,
    seed: int,
    time_budget_s: float,
    voxel_collapse_warn_voxels: int = 200,
) -> Dict[str, Any]:
    """
    Evaluate one parameter setting on subsampled points per class.
    """
    t0 = time.perf_counter()

    total_raw_considered = 0
    total_raw_clustered = 0
    total_raw_noise = 0

    total_clusters = 0
    total_kept_clusters = 0

    giant_cluster_flags = 0
    too_many_clusters_flags = 0
    collapse_flags = 0

    per_class_summary: Dict[int, Dict[str, Any]] = {}

    for cid in classes:
        if cid in skip_classes:
            continue

        mask = (pred == cid)
        if conf_min > 0.0:
            mask = mask & (conf >= conf_min)

        idx = np.flatnonzero(mask).astype(np.int64)
        n_raw = int(idx.size)
        total_raw_considered += n_raw

        if n_raw < max(50, min_points * 3):
            per_class_summary[cid] = {"raw_points": n_raw, "status": "SKIP_TOO_FEW"}
            continue

        take = min(n_raw, max_points_per_class)
        sub_idx_local = sample_indices(n_raw, take, seed=seed + cid * 9973)
        idx_take = idx[sub_idx_local]
        pts = xyz_m[idx_take].astype(np.float32, copy=False)

        centroids, inv, counts = voxelize_centroids(pts, voxel_m=voxel_m)
        M = int(centroids.shape[0])

        # If voxelization collapses too much -> likely wrong scale for voxel_m
        if take >= 200_000 and M < voxel_collapse_warn_voxels:
            collapse_flags += 1

        if M < min_points:
            per_class_summary[cid] = {
                "raw_points": n_raw,
                "sample_points": take,
                "voxels": M,
                "status": "SKIP_TOO_FEW_VOXELS",
            }
            continue

        labels_c = dbscan_labels(centroids, eps=eps_m, min_points=min_points)
        if labels_c.size == 0 or labels_c.max() < 0:
            total_raw_noise += take
            per_class_summary[cid] = {
                "raw_points": n_raw,
                "sample_points": take,
                "voxels": M,
                "clusters": 0,
                "kept": 0,
                "noise_rate": 1.0,
            }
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
        sizes = []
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
                "voxel_m": voxel_m,
                "eps_m": eps_m,
                "min_points": min_points,
                "conf_min": conf_min,
                "min_cluster_size_raw": min_cluster_size_raw,
                "elapsed_s": float(time.perf_counter() - t0),
            }

    elapsed = float(time.perf_counter() - t0)

    denom = max(1, (total_raw_clustered + total_raw_noise))
    clustered_rate = float(total_raw_clustered / denom)
    noise_rate = float(total_raw_noise / denom)

    # HARD penalty if we got zero clusters overall (this was your failure mode).
    zero_cluster_penalty = 0.0
    if total_clusters == 0:
        zero_cluster_penalty = 5.0

    # Penalize likely unit mismatch collapse
    collapse_penalty = min(3.0, 0.75 * float(collapse_flags))

    # Scoring heuristic (improved):
    score = 0.0
    score += 4.0 * min(1.0, total_kept_clusters / 200.0)
    score += 2.0 * (1.0 - min(1.0, abs(noise_rate - 0.35) / 0.35))
    score += 2.0 * (1.0 - min(1.0, giant_cluster_flags / 5.0))
    score += 1.5 * (1.0 - min(1.0, too_many_clusters_flags / 5.0))
    score += 1.5 * min(1.0, clustered_rate / 0.80)
    score -= 0.5 * min(1.0, elapsed / time_budget_s)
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


def parse_int_list(s: str) -> List[int]:
    return [int(x.strip()) for x in s.split(",") if x.strip()]


def parse_float_list(s: str) -> List[float]:
    return [float(x.strip()) for x in s.split(",") if x.strip()]


def parse_classes(s: str) -> List[int]:
    s = s.strip()
    if "-" in s and "," not in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x.strip()) for x in s.split(",") if x.strip()]


def fmt3(v: np.ndarray) -> str:
    return f"[{v[0]:.3f}, {v[1]:.3f}, {v[2]:.3f}]"


def main() -> None:
    ap = argparse.ArgumentParser()

    ap.add_argument("--npz_in", type=str, default=str(NPZ_IN_DEFAULT))
    ap.add_argument("--upc_root", type=str, default=str(UPC_ROOT_DEFAULT))

    # Units
    ap.add_argument("--units_override", choices=["auto", "m", "cm", "mm"], default="auto",
                    help="Force units for xyz before converting to meters. auto uses bbox diag heuristic.")
    ap.add_argument("--print_sanity", action="store_true", help="Print bbox/span sanity info.")

    # RANSAC (optional) — now in meters
    ap.add_argument("--enable_ransac", action="store_true")
    ap.add_argument("--ransac_thresh_m", type=float, default=0.03, help="RANSAC distance threshold in meters (e.g., 0.02~0.05).")
    ap.add_argument("--ransac_n", type=int, default=3)
    ap.add_argument("--ransac_iters", type=int, default=2000)
    ap.add_argument("--floor_dot_min", type=float, default=0.90)
    ap.add_argument("--min_floor_inlier_ratio", type=float, default=0.03)
    ap.add_argument("--up_axis", choices=["auto", "z", "y", "x"], default="auto")

    # Which classes
    ap.add_argument("--skip_classes", type=str, default="0,1,2", help="Comma list of class IDs to skip.")
    ap.add_argument("--classes", type=str, default="0-12", help="Range like 0-12 or list like 3,4,5,...")

    # Grid search — now in meters
    ap.add_argument("--voxel_list_m", type=str, default="0.05,0.08,0.10,0.12",
                    help="Voxel sizes in meters. Typical indoor: 0.05~0.12")
    ap.add_argument("--eps_list_m", type=str, default="0.12,0.16,0.20,0.24,0.30",
                    help="DBSCAN eps in meters. Typical indoor: 0.12~0.30")
    ap.add_argument("--min_points_list", type=str, default="10,20,30")

    # Other knobs
    ap.add_argument("--conf_min_list", type=str, default="0.0,0.1,0.2")
    ap.add_argument("--min_cluster_size_raw_list", type=str, default="100,200,500")

    # Evaluation speed
    ap.add_argument("--max_points_per_class", type=int, default=400_000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--time_budget_s", type=float, default=60.0)

    args = ap.parse_args()

    npz_in = Path(args.npz_in)
    upc_root = Path(args.upc_root)

    xyz, pred, conf, xyz_source = load_pred_conf_and_xyz(npz_in, upc_root)
    print(f"[info] loaded xyz_source={xyz_source} N={xyz.shape[0]:,}")

    stats0 = scene_bbox_stats(xyz)
    xyz_m, units_used, scale_to_m = detect_units_and_scale_to_meters(xyz, args.units_override)
    stats1 = scene_bbox_stats(xyz_m)

    print(f"[units] units_used={units_used} scale_to_m={scale_to_m}")
    if args.print_sanity:
        print("[sanity/raw ] min:", fmt3(stats0["min"]), "max:", fmt3(stats0["max"]), "span:", fmt3(stats0["span"]), f"diag={stats0['diag']:.3f}")
        print("[sanity/m   ] min:", fmt3(stats1["min"]), "max:", fmt3(stats1["max"]), "span:", fmt3(stats1["span"]), f"diag={stats1['diag']:.3f}")

    # Optional RANSAC on meters data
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

    # Parse grid lists
    voxel_list = parse_float_list(args.voxel_list_m)
    eps_list = parse_float_list(args.eps_list_m)
    min_points_list = parse_int_list(args.min_points_list)
    conf_min_list = parse_float_list(args.conf_min_list)
    min_cluster_size_raw_list = parse_int_list(args.min_cluster_size_raw_list)

    skip_classes = set(parse_int_list(args.skip_classes))
    classes = parse_classes(args.classes)
    classes = [c for c in classes if 0 <= c < NUM_CLASSES]

    # Quick semantic distribution sanity
    uniq, cnt = np.unique(pred, return_counts=True)
    dist = {int(u): int(c) for u, c in zip(uniq, cnt)}
    print("[sanity] pred distribution (top):")
    for cid in sorted(dist.keys(), key=lambda k: dist[k], reverse=True)[:8]:
        name = S3DIS_CLASSES_13[cid] if 0 <= cid < len(S3DIS_CLASSES_13) else str(cid)
        print(f"  class {cid:02d} ({name:>8}): {dist[cid]:,}")

    # Grid search
    best: Optional[Dict[str, Any]] = None
    trials: List[Dict[str, Any]] = []

    print("[info] starting grid search...")
    for voxel_m in voxel_list:
        for eps_m in eps_list:
            for mp in min_points_list:
                for conf_min in conf_min_list:
                    for mcs in min_cluster_size_raw_list:
                        # eps sanity: usually 2-4x voxel, allow 1.2x..6x
                        if eps_m < 1.2 * voxel_m:
                            continue
                        if eps_m > 6.0 * voxel_m:
                            continue

                        res = evaluate_params(
                            xyz_m=xyz_m,
                            pred=pred,
                            conf=conf,
                            classes=classes,
                            skip_classes=skip_classes,
                            conf_min=float(conf_min),
                            voxel_m=float(voxel_m),
                            eps_m=float(eps_m),
                            min_points=int(mp),
                            min_cluster_size_raw=int(mcs),
                            max_points_per_class=int(args.max_points_per_class),
                            seed=int(args.seed),
                            time_budget_s=float(args.time_budget_s),
                        )

                        trials.append(res)
                        if res.get("ok", False):
                            print(
                                f"[trial] voxel={voxel_m:.3f}m eps={eps_m:.3f}m mp={mp} conf_min={conf_min:.2f} mcs={mcs} "
                                f"score={res['score']:.3f} noise={res['noise_rate']:.2f} kept={res['total_kept_clusters']} "
                                f"clusters={res['total_clusters']} collapse={res['collapse_flags']} t={res['elapsed_s']:.1f}s"
                            )
                            if best is None or float(res["score"]) > float(best["score"]):
                                best = res
                        else:
                            print(
                                f"[trial] voxel={voxel_m:.3f}m eps={eps_m:.3f}m mp={mp} conf_min={conf_min:.2f} mcs={mcs} "
                                f"FAILED: {res.get('reason')} t={res.get('elapsed_s', 0):.1f}s"
                            )

    if best is None:
        raise RuntimeError("No successful trials. Expand your grid or increase time_budget_s / max_points_per_class.")

    # Report
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("AUTO VOXEL+DBSCAN TUNING REPORT\n")
        f.write("=" * 92 + "\n\n")
        f.write(f"npz_in: {npz_in}\n")
        f.write(f"xyz_source: {xyz_source}\n")
        f.write(f"units_used: {units_used}\n")
        f.write(f"scale_to_m: {scale_to_m}\n")
        f.write(f"N (after optional RANSAC): {xyz_m.shape[0]:,}\n")
        f.write(f"skip_classes: {sorted(list(skip_classes))}\n")
        f.write("classes: " + ",".join(str(c) for c in classes) + "\n\n")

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

        write_section(f, "BEST PARAMETERS (METERS)")
        f.write(f"voxel_size_m: {best['voxel_m']}\n")
        f.write(f"dbscan_eps_m:  {best['eps_m']}\n")
        f.write(f"dbscan_min_points: {best['min_points']}\n")
        f.write(f"conf_min: {best['conf_min']}\n")
        f.write(f"min_cluster_size_raw: {best['min_cluster_size_raw']}\n\n")

        f.write("BEST METRICS\n")
        f.write(f"score: {best['score']:.4f}\n")
        f.write(f"noise_rate: {best['noise_rate']:.4f}\n")
        f.write(f"clustered_rate: {best['clustered_rate']:.4f}\n")
        f.write(f"total_clusters: {best['total_clusters']}\n")
        f.write(f"total_kept_clusters: {best['total_kept_clusters']}\n")
        f.write(f"giant_cluster_flags: {best['giant_cluster_flags']}\n")
        f.write(f"too_many_clusters_flags: {best['too_many_clusters_flags']}\n")
        f.write(f"collapse_flags: {best['collapse_flags']}\n")
        f.write(f"elapsed_s: {best['elapsed_s']:.3f}\n")

        write_section(f, "PER-CLASS SUMMARY (BEST)")
        pcs: Dict[int, Dict[str, Any]] = best["per_class_summary"]
        for cid in sorted(pcs.keys()):
            name = S3DIS_CLASSES_13[cid] if 0 <= cid < len(S3DIS_CLASSES_13) else str(cid)
            f.write(f"\nClass {cid} ({name})\n")
            for k, v in pcs[cid].items():
                f.write(f"  {k}: {v}\n")

        write_section(f, "TOP 20 TRIALS")
        ok_trials = [t for t in trials if t.get("ok", False)]
        ok_trials_sorted = sorted(ok_trials, key=lambda r: float(r["score"]), reverse=True)[:20]
        for t in ok_trials_sorted:
            f.write(
                f"score={t['score']:.3f} voxel={t['voxel_m']:.3f} eps={t['eps_m']:.3f} mp={t['min_points']} "
                f"conf_min={t['conf_min']:.2f} mcs={t['min_cluster_size_raw']} "
                f"noise={t['noise_rate']:.2f} kept={t['total_kept_clusters']} clusters={t['total_clusters']} "
                f"collapse={t['collapse_flags']} t={t['elapsed_s']:.1f}s\n"
            )

    # Save best params
    np.savez_compressed(
        OUT_BEST_NPZ,
        best_params=np.array([{
            "voxel_size_m": float(best["voxel_m"]),
            "dbscan_eps_m": float(best["eps_m"]),
            "dbscan_min_points": int(best["min_points"]),
            "conf_min": float(best["conf_min"]),
            "min_cluster_size_raw": int(best["min_cluster_size_raw"]),
            "skip_classes": sorted(list(skip_classes)),
            "classes": classes,
            "units_used": units_used,
            "scale_to_m": float(scale_to_m),
            "note": "All params are in METERS. Apply to your clustering script after converting xyz to meters the same way.",
        }], dtype=object),
        best_metrics=np.array([{
            "score": float(best["score"]),
            "noise_rate": float(best["noise_rate"]),
            "clustered_rate": float(best["clustered_rate"]),
            "total_clusters": int(best["total_clusters"]),
            "total_kept_clusters": int(best["total_kept_clusters"]),
            "collapse_flags": int(best["collapse_flags"]),
            "elapsed_s": float(best["elapsed_s"]),
        }], dtype=object),
        per_class_summary=np.array([best["per_class_summary"]], dtype=object),
    )

    print("\n✅ Done.")
    print(f"  report: {OUT_REPORT}")
    print(f"  best params npz: {OUT_BEST_NPZ}")
    print(f"  units_used={units_used} scale_to_m={scale_to_m}")
    print(f"  BEST: voxel={best['voxel_m']:.3f}m eps={best['eps_m']:.3f}m mp={best['min_points']} conf_min={best['conf_min']:.2f} mcs={best['min_cluster_size_raw']}")
    print(f"        score={best['score']:.3f} noise={best['noise_rate']:.2f} kept={best['total_kept_clusters']} clusters={best['total_clusters']} collapse={best['collapse_flags']} t={best['elapsed_s']:.1f}s")


if __name__ == "__main__":
    main()