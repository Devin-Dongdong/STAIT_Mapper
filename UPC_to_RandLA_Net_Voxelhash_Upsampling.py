#!/usr/bin/env python3
"""
UPC -> RandLA-Net pretrained (S3DIS) -> TRUE softmax confidence
Then run ONLY upsampling method:
  B) VoxelHash mapping (fast), optionally + KDTree fallback for misses

Outputs (./output/):
- upc_pred_conf_subset.npz
- upc_pred_conf_full_voxelhash.npz
- upc_pred_conf_full_voxelhash_fallback.npz   (if --voxel_fallback_kdtree)
"""

from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import torch
import torch.nn.functional as F
import open3d as o3d
import open3d.ml.torch as ml3d


# =========================
# PATHS (relative to script)
# =========================
PROJECT_ROOT = Path(__file__).resolve().parent
UPC_ROOT = PROJECT_ROOT / "CMU" / "UnifiedPointCloud_core"

MODEL_DIR = PROJECT_ROOT / "Open3D-ML" / "model_zoo"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

CKPT_NAME = "randlanet_s3dis_202201071330utc.pth"
CKPT_PATH = MODEL_DIR / CKPT_NAME
CKPT_URL = f"https://storage.googleapis.com/open3d-releases/model-zoo/{CKPT_NAME}"

OUT_DIR = PROJECT_ROOT / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_SUB_NPZ = OUT_DIR / "upc_pred_conf_subset.npz"
OUT_FULL_VOX = OUT_DIR / "upc_pred_conf_full_voxelhash.npz"
OUT_FULL_VOX_FB = OUT_DIR / "upc_pred_conf_full_voxelhash_fallback.npz"


# =========================
# MODEL CONFIG
# =========================
NUM_CLASSES = 13
LABEL_TO_NAMES = {
    0: "ceiling", 1: "floor", 2: "wall", 3: "beam", 4: "column",
    5: "window", 6: "door", 7: "table", 8: "chair",
    9: "sofa", 10: "bookcase", 11: "board", 12: "clutter",
}


def ensure_checkpoint() -> None:
    """Download RandLA-Net S3DIS checkpoint if missing."""
    if CKPT_PATH.exists():
        return
    print(f"[info] downloading checkpoint:\n  {CKPT_URL}\n-> {CKPT_PATH}")
    urllib.request.urlretrieve(CKPT_URL, CKPT_PATH)
    print("[info] checkpoint downloaded.")


def build_model(device: torch.device) -> ml3d.models.RandLANet:
    """Build RandLA-Net and load pretrained checkpoint."""
    ensure_checkpoint()

    model = ml3d.models.RandLANet(
        num_classes=NUM_CLASSES,
        in_channels=6,
        num_layers=5,
        sub_sampling_ratio=[4, 4, 4, 4, 4],
        dim_output=[16, 64, 128, 256, 512],
        dim_features=8,
    ).to(device)

    pipe = ml3d.pipelines.SemanticSegmentation(model=model, dataset=None)
    pipe.model.device = device
    pipe.load_ckpt(str(CKPT_PATH))

    model.eval()
    return model


def summarize_top_classes(pred: np.ndarray, topk: int = 8) -> str:
    """Human-readable class distribution summary."""
    if pred.size == 0:
        return "(empty)"
    uniq, counts = np.unique(pred, return_counts=True)
    order = np.argsort(counts)[::-1][:topk]
    total = pred.size
    lines = []
    for i in order:
        cid = int(uniq[i])
        name = LABEL_TO_NAMES.get(cid, f"class_{cid}")
        pct = 100.0 * int(counts[i]) / total
        lines.append(f"{cid:>2} ({name:<8})  count={int(counts[i]):>10,}  pct={pct:6.2f}%")
    return "\n".join(lines)


@torch.no_grad()
def infer_on_transformed_points(
    model: ml3d.models.RandLANet,
    xyz_full: np.ndarray,
    feat_full: np.ndarray,
    device: torch.device,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict[str, Any]]:
    """Run model on transformed points and return subset prediction + confidence + mapping indices."""
    dummy_label = np.zeros((xyz_full.shape[0],), dtype=np.int32)
    data = {
        "point": xyz_full.astype(np.float32, copy=False),
        "feat": feat_full.astype(np.float32, copy=False),
        "label": dummy_label,
    }
    attr = {"split": "test"}

    data_p = model.preprocess(data, attr)
    tr = model.transform(data_p, attr)

    if "point_inds" not in tr:
        raise RuntimeError(
            "transform() did not return 'point_inds'. Cannot map predictions back to full UPC.\n"
            f"transform keys: {sorted(list(tr.keys()))}"
        )

    point_inds = np.asarray(tr["point_inds"]).reshape(-1).astype(np.int64, copy=False)

    inputs = {
        "coords": [torch.from_numpy(np.array([x])).to(device) for x in tr["coords"]],
        "neighbor_indices": [torch.from_numpy(np.array([x])).to(device) for x in tr["neighbor_indices"]],
        "sub_idx": [torch.from_numpy(np.array([x])).to(device) for x in tr["sub_idx"]],
        "interp_idx": [torch.from_numpy(np.array([x])).to(device) for x in tr["interp_idx"]],
        "features": torch.from_numpy(np.array([tr["features"]])).to(device),
    }

    logits = model(inputs)
    probs = F.softmax(logits, dim=-1)
    conf_t, pred_t = torch.max(probs, dim=-1)

    pred_sub = pred_t.detach().cpu().numpy().reshape(-1).astype(np.int32, copy=False)
    conf_sub = conf_t.detach().cpu().numpy().reshape(-1).astype(np.float32, copy=False)

    meta: Dict[str, Any] = {
        "transform_keys": sorted(list(tr.keys())),
        "logits_shape": tuple(int(x) for x in logits.shape),
        "note": "Pred/conf are only for N_out (post-transform). Upsampling fills all original points.",
    }

    if pred_sub.shape[0] != point_inds.shape[0]:
        n = min(pred_sub.shape[0], point_inds.shape[0])
        pred_sub = pred_sub[:n]
        conf_sub = conf_sub[:n]
        point_inds = point_inds[:n]
        meta["warning"] = f"Length mismatch pred_sub vs point_inds; trimmed to n={n}"

    return pred_sub, conf_sub, point_inds, meta


def _vox_keys_struct(xyz: np.ndarray, voxel: float) -> np.ndarray:
    """Convert xyz to structured voxel keys so we can sort/search quickly."""
    q = np.floor(xyz / float(voxel)).astype(np.int64)
    dt = np.dtype([("x", np.int64), ("y", np.int64), ("z", np.int64)])
    return q.view(dt).reshape(-1)


def upsample_voxelhash(
    xyz_full: np.ndarray,
    xyz_sub: np.ndarray,
    pred_sub: np.ndarray,
    conf_sub: np.ndarray,
    voxel: float,
    chunk: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """VoxelHash upsampling.

    For each voxel cell, we choose a representative subset point (highest confidence).
    Full points that land in a voxel with a representative get that label/conf.
    Others are marked as miss with label=12/conf=0.0 (and can be filled by fallback).
    """
    n_full = xyz_full.shape[0]
    pred_full = np.empty((n_full,), dtype=np.int32)
    conf_full = np.empty((n_full,), dtype=np.float32)

    # Build voxel map from subset points
    sub_keys = _vox_keys_struct(xyz_sub, voxel)
    order = np.argsort(sub_keys, kind="mergesort")
    sub_keys_s = sub_keys[order]
    pred_s = pred_sub[order]
    conf_s = conf_sub[order]

    uniq_keys, first_idx = np.unique(sub_keys_s, return_index=True)
    ends = np.concatenate([first_idx[1:], np.array([sub_keys_s.shape[0]], dtype=first_idx.dtype)])

    rep_pred = np.empty((uniq_keys.shape[0],), dtype=np.int32)
    rep_conf = np.empty((uniq_keys.shape[0],), dtype=np.float32)
    for i, (a, b) in enumerate(zip(first_idx, ends)):
        j_local = int(a + np.argmax(conf_s[a:b]))
        rep_pred[i] = pred_s[j_local]
        rep_conf[i] = conf_s[j_local]

    hit_mask = np.zeros((n_full,), dtype=bool)
    nuniq = uniq_keys.shape[0]

    t0 = time.perf_counter()
    for start in range(0, n_full, chunk):
        end = min(start + chunk, n_full)
        full_keys = _vox_keys_struct(xyz_full[start:end], voxel)

        pos = np.searchsorted(uniq_keys, full_keys)

        hit = (pos >= 0) & (pos < nuniq)
        if np.any(hit):
            hit_idx = np.flatnonzero(hit)
            pos_hit = pos[hit_idx]
            hit[hit_idx] = (uniq_keys[pos_hit] == full_keys[hit_idx])

        if np.any(hit):
            pos_hit = pos[hit]
            pred_full[start:end][hit] = rep_pred[pos_hit]
            conf_full[start:end][hit] = rep_conf[pos_hit]

        hit_mask[start:end] = hit

        dt = time.perf_counter() - t0
        rate = end / dt if dt > 0 else float("nan")
        hit_pct = 100.0 * float(np.mean(hit)) if hit.size else 0.0
        print(f"[upsample:voxelhash] {end:,}/{n_full:,} processed ({rate:,.0f} pts/s), hit={hit_pct:.2f}%")

    miss = ~hit_mask
    pred_full[miss] = 12
    conf_full[miss] = 0.0
    return pred_full, conf_full, hit_mask


def upsample_kdtree_for_subset(
    xyz_query: np.ndarray,
    xyz_sub: np.ndarray,
    pred_sub: np.ndarray,
    conf_sub: np.ndarray,
    k: int,
    chunk: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """KDTree labeling helper used ONLY for fallback in this voxel script."""
    pcd_sub = o3d.geometry.PointCloud()
    pcd_sub.points = o3d.utility.Vector3dVector(xyz_sub.astype(np.float64, copy=False))
    kdtree = o3d.geometry.KDTreeFlann(pcd_sub)

    n_full = xyz_query.shape[0]
    pred_full = np.empty((n_full,), dtype=np.int32)
    conf_full = np.empty((n_full,), dtype=np.float32)

    for start in range(0, n_full, chunk):
        end = min(start + chunk, n_full)
        pts = xyz_query[start:end].astype(np.float64, copy=False)

        for i in range(end - start):
            _, idx, _ = kdtree.search_knn_vector_3d(pts[i], int(k))
            nn = np.asarray(idx, dtype=np.int64)
            if nn.size == 0:
                pred_full[start + i] = 12
                conf_full[start + i] = 0.0
            elif nn.size == 1:
                j = int(nn[0])
                pred_full[start + i] = pred_sub[j]
                conf_full[start + i] = conf_sub[j]
            else:
                labs = pred_sub[nn]
                vals, counts = np.unique(labs, return_counts=True)
                pred_full[start + i] = int(vals[np.argmax(counts)])
                conf_full[start + i] = float(np.mean(conf_sub[nn]))

    return pred_full, conf_full


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", choices=["cuda", "cpu"], default="cuda")

    ap.add_argument("--voxel_size", type=float, default=0.05, help="In your coordinate units (cm if UPC is cm).")
    ap.add_argument("--voxel_chunk", type=int, default=1_000_000)

    ap.add_argument("--voxel_fallback_kdtree", action="store_true")
    ap.add_argument("--kdtree_k", type=int, default=1, help="Only used when voxel fallback is enabled.")
    ap.add_argument("--kdtree_chunk", type=int, default=250_000, help="Only used when voxel fallback is enabled.")

    args = ap.parse_args()

    dev = "cuda" if (args.device == "cuda" and torch.cuda.is_available()) else "cpu"
    device = torch.device(dev)
    print(f"[info] device={device}")

    # 1) UPC
    sys.path.insert(0, str(UPC_ROOT))
    import main as upc_main  # noqa: E402

    world = upc_main.main()
    key = "point_cloud"
    upc = world.get_point_cloud(key)
    pcd = upc.pcd

    xyz_full = np.asarray(pcd.points, dtype=np.float32)
    feat_full = np.asarray(pcd.colors, dtype=np.float32)
    if feat_full.shape[0] != xyz_full.shape[0]:
        raise RuntimeError(f"points/colors mismatch: points={xyz_full.shape} colors={feat_full.shape}")

    print(f"[info] UPC scene='{key}' full_points={xyz_full.shape[0]:,}")
    print(f"[info] feat range: min={float(feat_full.min()):.4f} max={float(feat_full.max()):.4f}")

    # 2) Inference subset
    model = build_model(device)
    print("[info] checkpoint loaded into model")

    t0 = time.perf_counter()
    pred_sub, conf_sub, point_inds, meta = infer_on_transformed_points(model, xyz_full, feat_full, device)
    t1 = time.perf_counter()

    xyz_sub = xyz_full[point_inds]

    print("\n================ TRUE SOFTMAX CONFIDENCE (SUBSET) ================")
    print(f"input points (full): {xyz_full.shape[0]:,}")
    print(f"output points (sub): {pred_sub.size:,}")
    print(f"time (model only):   {(t1 - t0):.3f}s  throughput={pred_sub.size / max(1e-9, (t1 - t0)):.0f} sub_pts/s")
    print(f"conf min/mean/median/max: {conf_sub.min():.4f} / {conf_sub.mean():.4f} / {np.median(conf_sub):.4f} / {conf_sub.max():.4f}")
    print("\nTop predicted classes (subset):")
    print(summarize_top_classes(pred_sub))

    np.savez_compressed(
        OUT_SUB_NPZ,
        pred_sub=pred_sub.astype(np.int32, copy=False),
        conf_sub=conf_sub.astype(np.float32, copy=False),
        point_inds=point_inds.astype(np.int64, copy=False),
        meta=np.array([str(meta)], dtype=object),
    )
    print(f"[done] saved subset: {OUT_SUB_NPZ}")

    # 3) VoxelHash upsampling
    print("\n================ UPSAMPLING B (VoxelHash ONLY) ================")
    tb0 = time.perf_counter()
    pred_vx, conf_vx, hit_mask = upsample_voxelhash(
        xyz_full=xyz_full,
        xyz_sub=xyz_sub,
        pred_sub=pred_sub,
        conf_sub=conf_sub,
        voxel=args.voxel_size,
        chunk=args.voxel_chunk,
    )
    tb1 = time.perf_counter()
    hit_rate = 100.0 * float(np.mean(hit_mask)) if hit_mask.size else 0.0
    print(f"[voxelhash] done in {(tb1 - tb0):.3f}s  hit_rate={hit_rate:.2f}%")

    np.savez_compressed(
        OUT_FULL_VOX,
        pred_full=pred_vx.astype(np.int32, copy=False),
        conf_full=conf_vx.astype(np.float32, copy=False),
        hit_mask=hit_mask,
        upsample_method=np.array(["voxelhash"], dtype=object),
        voxel_size=np.array([args.voxel_size], dtype=np.float32),
    )
    print(f"[done] saved: {OUT_FULL_VOX}")

    # 4) Optional fallback
    if args.voxel_fallback_kdtree:
        print("\n================ UPSAMPLING B2 (VoxelHash + KDTree Fallback) ================")
        miss = ~hit_mask
        n_miss = int(np.sum(miss))
        print(f"[voxelhash+fb] missing points: {n_miss:,}")

        if n_miss > 0:
            tc0 = time.perf_counter()
            pred_m, conf_m = upsample_kdtree_for_subset(
                xyz_query=xyz_full[miss],
                xyz_sub=xyz_sub,
                pred_sub=pred_sub,
                conf_sub=conf_sub,
                k=args.kdtree_k,
                chunk=max(50_000, min(args.kdtree_chunk, n_miss)),
            )
            pred_fb = pred_vx.copy()
            conf_fb = conf_vx.copy()
            pred_fb[miss] = pred_m
            conf_fb[miss] = conf_m
            tc1 = time.perf_counter()
            print(f"[voxelhash+fb] fallback done in {(tc1 - tc0):.3f}s")

            np.savez_compressed(
                OUT_FULL_VOX_FB,
                pred_full=pred_fb.astype(np.int32, copy=False),
                conf_full=conf_fb.astype(np.float32, copy=False),
                hit_mask=hit_mask,
                upsample_method=np.array(["voxelhash+fallback_kdtree"], dtype=object),
                voxel_size=np.array([args.voxel_size], dtype=np.float32),
                kdtree_k=np.array([args.kdtree_k], dtype=np.int32),
            )
            print(f"[done] saved: {OUT_FULL_VOX_FB}")
        else:
            print("[voxelhash+fb] no misses; fallback not needed.")

    print("\nDone.\n")


if __name__ == "__main__":
    main()