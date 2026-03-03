#!/usr/bin/env python3
"""
UPC_to_RandLA_Net_points_labeling.py
===================================

UPC -> RandLA-Net pretrained (S3DIS) -> TRUE softmax confidence
- Feeds ALL UPC points into preprocess/transform (no external sampling)
- Uses post-transform points (coords0) to compute logits/softmax confidence
- Saves segmentation output for DBSCAN into: ./output/segmentation_output.npz

IMPORTANT:
- RandLA-Net transform may internally subsample/crop => N_out << N_in
- Output NPZ is for the post-transform points that actually have pred/conf.
"""

from __future__ import annotations

import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import torch
import torch.nn.functional as F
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
OUT_NPZ = OUT_DIR / "segmentation_output.npz"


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
    if CKPT_PATH.exists():
        return
    print(f"[info] downloading checkpoint:\n  {CKPT_URL}\n-> {CKPT_PATH}")
    urllib.request.urlretrieve(CKPT_URL, CKPT_PATH)
    print("[info] checkpoint downloaded.")


def build_model(device: torch.device) -> ml3d.models.RandLANet:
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
def run_true_softmax_on_upc(
    model: ml3d.models.RandLANet,
    xyz_in: np.ndarray,
    feat_in: np.ndarray,
    device: torch.device,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    preprocess -> transform -> forward logits -> softmax -> (pred, conf)

    Returns:
      xyz_out: (N_out, 3) post-transform points (coords0)
      pred:    (N_out,)
      conf:    (N_out,)
      meta:    debug info
    """
    n_in = xyz_in.shape[0]
    dummy_label = np.zeros((n_in,), dtype=np.int32)

    data = {
        "point": xyz_in.astype(np.float32, copy=False),
        "feat": feat_in.astype(np.float32, copy=False),  # expected in [0,1]
        "label": dummy_label,
    }
    attr = {"split": "test"}

    data_p = model.preprocess(data, attr)
    tr = model.transform(data_p, attr)

    # coords[0] is the densest level (N_out, 3) used for logits output
    coords0 = np.asarray(tr["coords"][0], dtype=np.float32)

    inputs = {
        "coords": [torch.from_numpy(np.array([x])).to(device) for x in tr["coords"]],
        "neighbor_indices": [torch.from_numpy(np.array([x])).to(device) for x in tr["neighbor_indices"]],
        "sub_idx": [torch.from_numpy(np.array([x])).to(device) for x in tr["sub_idx"]],
        "interp_idx": [torch.from_numpy(np.array([x])).to(device) for x in tr["interp_idx"]],
        "features": torch.from_numpy(np.array([tr["features"]])).to(device),
    }

    logits = model(inputs)              # (B, N_out, C)
    probs = F.softmax(logits, dim=-1)   # (B, N_out, C)
    conf_t, pred_t = torch.max(probs, dim=-1)

    pred = pred_t.detach().cpu().numpy().reshape(-1).astype(np.int32, copy=False)
    conf = conf_t.detach().cpu().numpy().reshape(-1).astype(np.float32, copy=False)

    meta: Dict[str, Any] = {
        "n_input_points": int(n_in),
        "n_output_points": int(pred.size),
        "logits_shape": tuple(int(x) for x in logits.shape),
        "probs_shape": tuple(int(x) for x in probs.shape),
        "transform_keys": sorted(list(tr.keys())),
        "note": "N_out is post-transform; transform may internally crop/subsample.",
    }
    return coords0, pred, conf, meta


def main() -> None:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[info] device={device}")

    # 1) Run UPC
    sys.path.insert(0, str(UPC_ROOT))
    import main as upc_main  # noqa: E402

    world = upc_main.main()
    key = "point_cloud"
    upc = world.get_point_cloud(key)
    pcd = upc.pcd

    xyz_in = np.asarray(pcd.points, dtype=np.float32)
    feat_in = np.asarray(pcd.colors, dtype=np.float32)

    if feat_in.shape[0] != xyz_in.shape[0]:
        raise RuntimeError(f"points/colors mismatch: points={xyz_in.shape} colors={feat_in.shape}")

    print(f"[info] UPC scene='{key}' input_points={xyz_in.shape[0]:,}")
    print(f"[info] feat range: min={float(feat_in.min()):.4f} max={float(feat_in.max()):.4f}")

    # 2) Model + inference
    model = build_model(device)
    print("[info] checkpoint loaded into model")

    t0 = time.perf_counter()
    xyz_out, pred, conf, meta = run_true_softmax_on_upc(model, xyz_in, feat_in, device)
    t1 = time.perf_counter()

    dt = float(t1 - t0)
    throughput = float(pred.size / dt) if dt > 0 else float("nan")

    print("\n================ TRUE SOFTMAX CONFIDENCE (UPC INPUT) ================")
    print(f"input points:      {xyz_in.shape[0]:,}  (passed into preprocess/transform)")
    print(f"output points N:   {pred.size:,}      (post-transform; has labels/conf)")
    print(f"time: {dt:.3f}s  throughput: {throughput:.0f} pts/s")
    print(f"conf min/mean/median/max: {conf.min():.4f} / {conf.mean():.4f} / {np.median(conf):.4f} / {conf.max():.4f}")

    print("\nTop predicted classes:")
    print(summarize_top_classes(pred))

    print("\n[debug] transform keys:", meta["transform_keys"])
    print("[note]", meta["note"])

    # 3) Save for DBSCAN
    after_mat = np.concatenate(
        [
            xyz_out.astype(np.float32),                      # x y z
            np.zeros((xyz_out.shape[0], 3), dtype=np.float32),  # placeholder r g b (unknown for coords0)
            pred[:, None].astype(np.float32),
            conf[:, None].astype(np.float32),
        ],
        axis=1,
    ).astype(np.float32)

    np.savez_compressed(
        OUT_NPZ,
        after_mat=after_mat,
        xyz=xyz_out.astype(np.float32),
        pred=pred.astype(np.int32),
        confidence=conf.astype(np.float32),
        meta=np.array([meta], dtype=object),
    )

    print(f"\n[done] saved: {OUT_NPZ}")
    print("\nDone.\n")


if __name__ == "__main__":
    main()