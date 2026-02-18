import open3d.ml.torch as ml3d
import numpy as np
from pathlib import Path

NUM_CLASSES = 13

DATASET_PATH = "/home/devin_dongdong/projects/STAIT_Mapper/Open3D-ML/datasets/S3DIS"
CKPT_PATH = "/home/devin_dongdong/models/randlanet_s3dis_202201071330utc.pth"

# Where to write your “before/after” samples
OUT_DIR = Path("/home/devin_dongdong/projects/STAIT_Mapper")
OUT_FILE = OUT_DIR / "s3dis_sample_before_after.txt"

dataset = ml3d.datasets.S3DIS(
    dataset_path=DATASET_PATH,
    use_cache=False
)

model = ml3d.models.RandLANet(
    num_classes=NUM_CLASSES,
    in_channels=6,
    num_layers=5,
    sub_sampling_ratio=[4, 4, 4, 4, 4],
    dim_output=[16, 64, 128, 256, 512],
    dim_features=8
)

pipeline = ml3d.pipelines.SemanticSegmentation(model=model)
pipeline.load_ckpt(CKPT_PATH)

def n(split_name: str) -> int:
    sp = dataset.get_split(split_name)
    return len(getattr(sp, "path_list", []))

print("train samples:", n("train"))
print("test samples:", n("test"))

# pick a split that has data
use_split = "test" if n("test") > 0 else "train"
split = dataset.get_split(use_split)

# ---- Load one sample ----
data = split.get_data(0)

print("\n===== RAW DATA DICTIONARY KEYS =====")
print(list(data.keys()))

# ---- Points ----
pts = data["point"]
feat = data.get("feat", None)
gt = data.get("label", None)

print("\n===== POINT =====")
print("point shape:", pts.shape)
print("point dtype:", pts.dtype)
print("point min xyz:", np.min(pts, axis=0))
print("point max xyz:", np.max(pts, axis=0))
print("first 5 points:\n", pts[:5])

# ---- Features ----
if feat is not None:
    print("\n===== FEAT =====")
    print("feat shape:", feat.shape)
    print("feat dtype:", feat.dtype)
    print("feat min:", np.min(feat, axis=0))
    print("feat max:", np.max(feat, axis=0))
    print("first 5 feats:\n", feat[:5])

# ---- Labels (ground truth, if provided) ----
if gt is not None:
    print("\n===== LABEL =====")
    print("label shape:", gt.shape)
    print("label dtype:", gt.dtype)
    uniq, cnt = np.unique(gt, return_counts=True)
    print("unique labels (id: count):")
    for u, c in zip(uniq[:50], cnt[:50]):
        print(f"  {int(u)}: {int(c)}")
    print("first 20 labels:\n", gt[:20])

# ---- Prepare “before ML” rows: [x y z r g b] (+ gt_label if present) ----
def stack_before(pts_xyz: np.ndarray, feat_rgb: np.ndarray | None, gt_label: np.ndarray | None) -> np.ndarray:
    if feat_rgb is None:
        raise RuntimeError("No 'feat' in data. Expected RGB features for in_channels=6.")
    if pts_xyz.shape[0] != feat_rgb.shape[0]:
        raise RuntimeError(f"point/feat size mismatch: {pts_xyz.shape[0]} vs {feat_rgb.shape[0]}")
    before = np.concatenate([pts_xyz, feat_rgb], axis=1)  # Nx6
    if gt_label is not None:
        if gt_label.shape[0] != before.shape[0]:
            raise RuntimeError(f"label size mismatch: {gt_label.shape[0]} vs {before.shape[0]}")
        before = np.concatenate([before, gt_label.reshape(-1, 1)], axis=1)  # Nx7
    return before

before_mat = stack_before(pts, feat, gt)

# ---- Run inference ----
result = pipeline.run_inference(data)
pred = result["predict_labels"]

print("\n===== INFERENCE OUTPUT =====")
print("Used split:", use_split)
print("Prediction shape:", pred.shape)
print("First 20 predictions:\n", pred[:20])

# Quick sanity accuracy if GT exists
if gt is not None and pred.shape[0] == gt.shape[0]:
    acc = float(np.mean(pred == gt))
    print(f"\nQuick per-point match rate (not mIoU): {acc:.4f}")

# ---- Prepare “after ML” rows: [x y z r g b pred_label] (+ gt_label if present) ----
if pred.shape[0] != before_mat.shape[0]:
    raise RuntimeError(
        f"Prediction length {pred.shape[0]} != number of points {before_mat.shape[0]}. "
        "This should usually match for per-point segmentation outputs."
    )

after_mat = np.concatenate([before_mat[:, :6], pred.reshape(-1, 1)], axis=1)  # Nx7: xyzrgb + pred
if gt is not None:
    after_mat = np.concatenate([after_mat, gt.reshape(-1, 1)], axis=1)  # Nx8: xyzrgb + pred + gt

# ---- Write first/last 10 rows to a text file ----
OUT_DIR.mkdir(parents=True, exist_ok=True)

def write_block(f, title: str, mat: np.ndarray, columns: list[str]) -> None:
    f.write(title + "\n")
    f.write("columns: " + " ".join(columns) + "\n")
    f.write(f"shape: {mat.shape}\n")
    f.write("first 10 rows:\n")
    np.savetxt(f, mat[:10], fmt="%.5f %.5f %.5f %.0f %.0f %.0f " + " ".join(["%d"] * (mat.shape[1] - 6)))
    f.write("last 10 rows:\n")
    np.savetxt(f, mat[-10:], fmt="%.5f %.5f %.5f %.0f %.0f %.0f " + " ".join(["%d"] * (mat.shape[1] - 6)))
    f.write("\n")

with open(OUT_FILE, "w", encoding="utf-8") as f:
    # BEFORE
    if gt is None:
        write_block(
            f,
            "===== BEFORE ML (raw sample from loader) =====",
            before_mat,
            ["x", "y", "z", "r", "g", "b"]
        )
    else:
        write_block(
            f,
            "===== BEFORE ML (raw sample from loader) =====",
            before_mat,
            ["x", "y", "z", "r", "g", "b", "gt_label"]
        )

    # AFTER
    if gt is None:
        write_block(
            f,
            "===== AFTER ML (added prediction label) =====",
            after_mat,
            ["x", "y", "z", "r", "g", "b", "pred_label"]
        )
    else:
        write_block(
            f,
            "===== AFTER ML (added prediction label) =====",
            after_mat,
            ["x", "y", "z", "r", "g", "b", "pred_label", "gt_label"]
        )

print(f"\n✅ Wrote before/after samples to:\n  {OUT_FILE}")
