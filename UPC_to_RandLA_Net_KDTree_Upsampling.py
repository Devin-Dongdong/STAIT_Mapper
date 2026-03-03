#!/usr/bin/env python3
"""
UPC -> RandLA-Net pretrained (S3DIS) -> TRUE softmax confidence
Then run ONLY upsampling method:
  A) KDTree nearest neighbor (reference)

Outputs (./output/):
- upc_pred_conf_subset.npz
- upc_pred_conf_full_kdtree.npz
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
OUT_FULL_KDTREE = OUT_DIR / "upc_pred_conf_full_kdtree.npz"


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


def upsample_kdtree(
    xyz_full: np.ndarray,
    xyz_sub: np.ndarray,
    pred_sub: np.ndarray,
    conf_sub: np.ndarray,
    k: int,
    chunk: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """KDTree upsampling: assign each full point the label/conf from nearest subset points (with voting for k>1)."""
    pcd_sub = o3d.geometry.PointCloud()
    pcd_sub.points = o3d.utility.Vector3dVector(xyz_sub.astype(np.float64, copy=False))
    kdtree = o3d.geometry.KDTreeFlann(pcd_sub)

    n_full = xyz_full.shape[0]
    pred_full = np.empty((n_full,), dtype=np.int32)
    conf_full = np.empty((n_full,), dtype=np.float32)

    t0 = time.perf_counter()
    for start in range(0, n_full, chunk):
        end = min(start + chunk, n_full)
        pts = xyz_full[start:end].astype(np.float64, copy=False)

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

        dt = time.perf_counter() - t0
        rate = end / dt if dt > 0 else float("nan")
        print(f"[upsample:kdtree] {end:,}/{n_full:,} labeled ({rate:,.0f} pts/s)")

    return pred_full, conf_full


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    ap.add_argument("--kdtree_k", type=int, default=1)
    ap.add_argument("--kdtree_chunk", type=int, default=250_000)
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

    # 3) KDTree upsampling
    print("\n================ UPSAMPLING A (KDTree ONLY) ================")
    ta0 = time.perf_counter()
    pred_kd, conf_kd = upsample_kdtree(
        xyz_full=xyz_full,
        xyz_sub=xyz_sub,
        pred_sub=pred_sub,
        conf_sub=conf_sub,
        k=args.kdtree_k,
        chunk=args.kdtree_chunk,
    )
    ta1 = time.perf_counter()
    print(f"[kdtree] done in {(ta1 - ta0):.3f}s")

    np.savez_compressed(
        OUT_FULL_KDTREE,
        pred_full=pred_kd.astype(np.int32, copy=False),
        conf_full=conf_kd.astype(np.float32, copy=False),
        upsample_method=np.array(["kdtree"], dtype=object),
        kdtree_k=np.array([args.kdtree_k], dtype=np.int32),
    )
    print(f"[done] saved: {OUT_FULL_KDTREE}")

    print("\nDone.\n")


if __name__ == "__main__":
    main()