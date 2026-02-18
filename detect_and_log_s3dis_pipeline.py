#!/usr/bin/env python3
"""
detect_and_log_s3dis_pipeline.py

This script demonstrates a full, readable "data journey" for ONE S3DIS sample:

A) ORIGINAL (raw S3DIS txt files)                     -> x y z r g b  (no label in the row)
B) LOADER OUTPUT / BEFORE SEGMENTATION (Open3D-ML)    -> point (x y z), feat (r g b), gt_label
C) AFTER SEGMENTATION                                 -> pred_label (+ optional per-point confidence if available)
D) BEFORE OBJECT DETECTION (filtered target-class pts)-> only points predicted as TARGET_CLASS_ID
E) AFTER OBJECT DETECTION                              -> clustered instances + bounding boxes + box confidence

It writes everything into ONE human-readable file with:
- shapes
- column definitions
- first and last 10 rows (or fewer if not enough points)
- clear explanations of what's happening at each stage
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import open3d as o3d
import open3d.ml.torch as ml3d


# ----------------------------
# CONFIG
# ----------------------------
DATASET_PATH = "/home/devin_dongdong/projects/STAIT_Mapper/Open3D-ML/datasets/S3DIS"
CKPT_PATH = "/home/devin_dongdong/models/randlanet_s3dis_202201071330utc.pth"

OUT_DIR = Path("/home/devin_dongdong/projects/STAIT_Mapper")
OUT_FILE = OUT_DIR / "s3dis_full_pipeline_trace.txt"

NUM_CLASSES = 13

# "chair" in Open3D's S3DIS mapping is typically id=8
TARGET_CLASS_ID = 8

# Clustering (pseudo object detection)
DBSCAN_EPS = 0.10
DBSCAN_MIN_POINTS = 50
MIN_CLUSTER_SIZE = 200

# how many rows to log at head/tail
K = 10


# ----------------------------
# Small helpers
# ----------------------------
def head_tail(mat: np.ndarray, k: int) -> Tuple[np.ndarray, np.ndarray]:
    if mat.shape[0] <= k:
        return mat, mat
    return mat[:k], mat[-k:]


def fmt_rows(rows: np.ndarray, col_types: List[str]) -> str:
    """
    col_types: list like ["f5","f5","f5","i","i","i","i"] where:
      - "f5" means float with 5 decimals
      - "i" means int
    """
    out_lines = []
    for r in rows:
        parts = []
        for val, t in zip(r, col_types):
            if t == "i":
                parts.append(f"{int(val)}")
            else:  # float
                parts.append(f"{float(val):.5f}")
        out_lines.append(" ".join(parts))
    return "\n".join(out_lines)


def write_section(f, title: str) -> None:
    f.write("\n" + "=" * 90 + "\n")
    f.write(title + "\n")
    f.write("=" * 90 + "\n")


def n(dataset, split_name: str) -> int:
    sp = dataset.get_split(split_name)
    return len(getattr(sp, "path_list", []))


def try_get_per_point_confidence(result: Dict) -> Optional[np.ndarray]:
    """
    If the Open3D version returns logits/probs, convert to per-point confidence.
    Confidence = max softmax probability per point.
    """
    for k in ("predict_probs", "predict_scores", "predict_logits"):
        if k in result:
            arr = np.asarray(result[k])
            # Expect (N, C)
            if arr.ndim == 2:
                arr = arr - arr.max(axis=1, keepdims=True)
                probs = np.exp(arr) / np.exp(arr).sum(axis=1, keepdims=True)
                return probs.max(axis=1)
    return None


def find_one_raw_annotation_file() -> Optional[Path]:
    """
    Find any annotation file under the raw Stanford3dDataset directory so we can show
    what "raw data" looks like before loader adds labels.
    """
    raw_root = Path(DATASET_PATH) / "Stanford3dDataset_v1.2_Aligned_Version"
    if not raw_root.exists():
        return None
    # Find any Annotations/*.txt file
    hits = list(raw_root.rglob("Annotations/*.txt"))
    return hits[0] if hits else None


def load_raw_xyzrgb(path: Path) -> np.ndarray:
    """
    Load raw x y z r g b from a single annotation txt file.
    """
    arr = np.loadtxt(path, dtype=np.float64)
    # Ensure Nx6
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.shape[1] != 6:
        raise RuntimeError(f"Expected 6 columns in raw annotation file, got {arr.shape[1]}: {path}")
    return arr


# ----------------------------
# Main
# ----------------------------
def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Build dataset/model/pipeline
    dataset = ml3d.datasets.S3DIS(dataset_path=DATASET_PATH, use_cache=False)

    model = ml3d.models.RandLANet(
        num_classes=NUM_CLASSES,
        in_channels=6,
        num_layers=5,
        sub_sampling_ratio=[4, 4, 4, 4, 4],
        dim_output=[16, 64, 128, 256, 512],
        dim_features=8,
    )

    pipeline = ml3d.pipelines.SemanticSegmentation(model=model)
    pipeline.load_ckpt(CKPT_PATH)

    train_n = n(dataset, "train")
    test_n = n(dataset, "test")
    use_split = "test" if test_n > 0 else "train"
    split = dataset.get_split(use_split)

    # Load one sample from loader
    data = split.get_data(0)
    pts = np.asarray(data["point"])                    # (N,3)
    feat = np.asarray(data.get("feat"))                # (N,3)
    gt = np.asarray(data.get("label")) if "label" in data else None

    # Run segmentation
    seg_result = pipeline.run_inference(data)
    pred = np.asarray(seg_result["predict_labels"])    # (N,)
    conf = try_get_per_point_confidence(seg_result)    # (N,) or None

    # Before object detection: filter target class points (pred == TARGET_CLASS_ID)
    mask = (pred == TARGET_CLASS_ID)
    idx = np.where(mask)[0]
    target_pts = pts[idx]
    target_feat = feat[idx] if feat is not None else None
    target_gt = gt[idx] if gt is not None else None
    target_pred = pred[idx]
    target_conf = conf[idx] if conf is not None else None

    # Object detection via clustering (DBSCAN) on target points
    detections = []
    cluster_labels = None
    if target_pts.shape[0] > 0:
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(target_pts.astype(np.float64))
        cluster_labels = np.array(
            pcd.cluster_dbscan(eps=DBSCAN_EPS, min_points=DBSCAN_MIN_POINTS, print_progress=False),
            dtype=np.int32
        )
        n_clusters = int(cluster_labels.max() + 1) if cluster_labels.size > 0 and cluster_labels.max() >= 0 else 0

        for cid in range(n_clusters):
            c_idx = np.where(cluster_labels == cid)[0]
            if c_idx.size < MIN_CLUSTER_SIZE:
                continue
            c_pts = target_pts[c_idx]

            # Boxes
            aabb_min = c_pts.min(axis=0)
            aabb_max = c_pts.max(axis=0)

            c_pcd = o3d.geometry.PointCloud()
            c_pcd.points = o3d.utility.Vector3dVector(c_pts.astype(np.float64))
            obb = c_pcd.get_oriented_bounding_box()
            obb_center = np.asarray(obb.center)
            obb_extent = np.asarray(obb.extent)

            # Confidence:
            # - if per-point conf exists: average cluster conf
            # - else if gt exists: purity (how many truly are chair)
            # - else: size heuristic
            if target_conf is not None:
                box_conf = float(np.mean(target_conf[c_idx]))
                conf_source = "mean(per-point softmax max)"
            elif target_gt is not None:
                box_conf = float(np.mean(target_gt[c_idx] == TARGET_CLASS_ID))
                conf_source = "purity vs gt_label"
            else:
                box_conf = float(min(1.0, c_idx.size / 2000.0))
                conf_source = "size heuristic"

            detections.append({
                "class_id": int(TARGET_CLASS_ID),
                "cluster_id": int(cid),
                "num_points": int(c_idx.size),
                "confidence": box_conf,
                "confidence_source": conf_source,
                "aabb_min": aabb_min.tolist(),
                "aabb_max": aabb_max.tolist(),
                "obb_center": obb_center.tolist(),
                "obb_extent": obb_extent.tolist(),
            })

    # ----------------------------
    # Write one readable file
    # ----------------------------
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write("S3DIS FULL PIPELINE TRACE (one sample)\n")
        f.write(f"dataset_path: {DATASET_PATH}\n")
        f.write(f"ckpt_path:    {CKPT_PATH}\n")
        f.write(f"split_used:   {use_split}\n")
        f.write(f"target_class_id (pseudo detection): {TARGET_CLASS_ID}\n")
        f.write(f"dbscan eps={DBSCAN_EPS} min_points={DBSCAN_MIN_POINTS} min_cluster_size={MIN_CLUSTER_SIZE}\n")
        f.write(f"sample N points: {pts.shape[0]}\n")

        # A) ORIGINAL raw txt example (no label column)
        write_section(f, "A) ORIGINAL RAW S3DIS ANNOTATION FILE (before loader, no label column in rows)")
        raw_file = find_one_raw_annotation_file()
        if raw_file is None:
            f.write("Could not find any raw annotation file under Stanford3dDataset_v1.2_Aligned_Version.\n")
            f.write("This section is skipped.\n")
        else:
            raw_arr = load_raw_xyzrgb(raw_file)
            h, t = head_tail(raw_arr, K)
            f.write(f"Example file: {raw_file}\n")
            f.write("Meaning: each row is x y z r g b. The label is NOT stored per-row;\n")
            f.write("it is inferred from the filename (e.g., chair_1.txt => class 'chair').\n\n")
            f.write(f"shape: {raw_arr.shape}\n")
            f.write("columns: x y z r g b\n\n")
            f.write("first rows:\n")
            f.write(fmt_rows(h, ["f5","f5","f5","i","i","i"]) + "\n\n")
            f.write("last rows:\n")
            f.write(fmt_rows(t, ["f5","f5","f5","i","i","i"]) + "\n")

        # B) Loader output / before segmentation
        write_section(f, "B) LOADER OUTPUT / BEFORE SEGMENTATION (what the ML will consume)")
        before = np.concatenate([pts, feat], axis=1)  # Nx6
        if gt is not None:
            before = np.concatenate([before, gt.reshape(-1, 1)], axis=1)  # Nx7
        f.write("Open3D-ML loader reads many raw annotation txt files, assigns a numeric class id,\n")
        f.write("and returns arrays in a dictionary:\n")
        f.write("  - point: (N,3) XYZ\n")
        f.write("  - feat:  (N,3) RGB (0..255 here)\n")
        f.write("  - label: (N,)  ground-truth class id (if available)\n\n")
        f.write(f"point shape: {pts.shape}, feat shape: {feat.shape}, gt_label: {None if gt is None else gt.shape}\n")
        f.write(f"combined matrix shape (xyzrgb + gt if present): {before.shape}\n")
        f.write("columns: x y z r g b" + (" gt_label" if gt is not None else "") + "\n\n")
        h, t = head_tail(before, K)
        f.write("first 10 rows:\n")
        f.write(fmt_rows(h, ["f5","f5","f5","i","i","i"] + (["i"] if gt is not None else [])) + "\n\n")
        f.write("last 10 rows:\n")
        f.write(fmt_rows(t, ["f5","f5","f5","i","i","i"] + (["i"] if gt is not None else [])) + "\n")

        # C) After segmentation
        write_section(f, "C) AFTER SEGMENTATION (per-point predicted label, optional per-point confidence)")
        after_seg = np.concatenate([pts, feat, pred.reshape(-1, 1)], axis=1)  # Nx7
        col_types = ["f5","f5","f5","i","i","i","i"]
        col_names = "x y z r g b pred_label"
        if conf is not None:
            after_seg = np.concatenate([after_seg, conf.reshape(-1, 1)], axis=1)  # Nx8
            col_types.append("f5")
            col_names += " pred_conf"
        if gt is not None:
            after_seg = np.concatenate([after_seg, gt.reshape(-1, 1)], axis=1)    # Nx9 or Nx8
            col_types.append("i")
            col_names += " gt_label"

        f.write("Semantic segmentation outputs a label per point (NOT bounding boxes).\n")
        f.write("pred_label = model's class id prediction for each point.\n")
        if conf is None:
            f.write("Note: Your Open3D-ML version did NOT expose per-point logits/probs in result,\n")
            f.write("so pred_conf is not available here.\n\n")
        else:
            f.write("pred_conf = max softmax probability per point (a per-point confidence).\n\n")

        f.write(f"shape: {after_seg.shape}\n")
        f.write(f"columns: {col_names}\n\n")
        h, t = head_tail(after_seg, K)
        f.write("first 10 rows:\n")
        f.write(fmt_rows(h, col_types) + "\n\n")
        f.write("last 10 rows:\n")
        f.write(fmt_rows(t, col_types) + "\n")

        # D) Before object detection (filter target class points)
        write_section(f, f"D) BEFORE OBJECT DETECTION (filter points where pred_label == {TARGET_CLASS_ID})")
        f.write("We create 'candidate object points' by taking only points predicted as the target class.\n")
        f.write("This is NOT learned detection yet; it's selection based on segmentation output.\n\n")
        if target_pts.shape[0] == 0:
            f.write(f"No points predicted as class {TARGET_CLASS_ID}. Nothing to detect.\n")
        else:
            cand = np.concatenate([target_pts, target_feat, target_pred.reshape(-1, 1)], axis=1)  # Mx7
            cand_types = ["f5","f5","f5","i","i","i","i"]
            cand_cols = "x y z r g b pred_label"
            if target_conf is not None:
                cand = np.concatenate([cand, target_conf.reshape(-1, 1)], axis=1)
                cand_types.append("f5")
                cand_cols += " pred_conf"
            if target_gt is not None:
                cand = np.concatenate([cand, target_gt.reshape(-1, 1)], axis=1)
                cand_types.append("i")
                cand_cols += " gt_label"

            f.write(f"candidate points M: {target_pts.shape[0]}\n")
            f.write(f"shape: {cand.shape}\n")
            f.write(f"columns: {cand_cols}\n\n")
            h, t = head_tail(cand, K)
            f.write("first 10 candidate points:\n")
            f.write(fmt_rows(h, cand_types) + "\n\n")
            f.write("last 10 candidate points:\n")
            f.write(fmt_rows(t, cand_types) + "\n")

        # E) After object detection (clusters + boxes)
        write_section(f, "E) AFTER OBJECT DETECTION (cluster points -> object instances -> bounding boxes)")
        f.write("We do 'pseudo object detection' by clustering the candidate points (DBSCAN).\n")
        f.write("Each cluster is treated as one detected object instance.\n")
        f.write("For each cluster we compute:\n")
        f.write("  - AABB: axis-aligned bounding box (min/max XYZ)\n")
        f.write("  - OBB:  oriented bounding box (center + extents)\n")
        f.write("  - confidence: derived from per-point conf (if available) OR purity vs GT OR size heuristic\n\n")

        if target_pts.shape[0] == 0:
            f.write("No candidate points => no detections.\n")
        else:
            if cluster_labels is None or cluster_labels.size == 0 or cluster_labels.max() < 0:
                f.write("DBSCAN found 0 clusters.\n")
            else:
                n_clusters_found = int(cluster_labels.max() + 1)
                f.write(f"DBSCAN found clusters (before filtering by MIN_CLUSTER_SIZE): {n_clusters_found}\n")
                f.write(f"Detections kept (after MIN_CLUSTER_SIZE={MIN_CLUSTER_SIZE}): {len(detections)}\n\n")

                if len(detections) == 0:
                    f.write("All clusters were too small and were filtered out.\n")
                else:
                    for d in detections:
                        f.write(f"- cluster_id={d['cluster_id']} class_id={d['class_id']} points={d['num_points']}\n")
                        f.write(f"  confidence={d['confidence']:.3f} (source: {d['confidence_source']})\n")
                        f.write(f"  AABB min={d['aabb_min']} max={d['aabb_max']}\n")
                        f.write(f"  OBB  center={d['obb_center']} extent={d['obb_extent']}\n\n")

    print(f"✅ Wrote full pipeline trace to:\n  {OUT_FILE}")


if __name__ == "__main__":
    main()
