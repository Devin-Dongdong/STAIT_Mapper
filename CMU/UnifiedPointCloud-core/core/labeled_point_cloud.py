# core/labeled_point_cloud.py
'''LabeledPointCloud class definition for point clouds with semantic labels.'''

from typing import Optional, Dict
import colorsys
import numpy as np
import open3d as o3d


from core.unified_point_cloud import UnifiedPointCloud


class LabeledPointCloud:
    """Point cloud with per-point semantic labels and confidence scores.

    Uses composition (HAS-A) instead of inheritance to wrap a UnifiedPointCloud
    with additional label/score data.
    """

    def __init__(self, upc: UnifiedPointCloud,
                 labels: np.ndarray,
                 scores: np.ndarray,
                 label_names: Optional[Dict[int, str]] = None):
        """
        Create labeled point cloud from UnifiedPointCloud + ML predictions.

        Args:
            upc: Source UnifiedPointCloud
            labels: Per-point class labels (N,) as integers
            scores: Per-point confidence scores (N,) or (N, num_classes)
            label_names: Mapping {0: 'ground', 1: 'building', ...}
        """
        self.upc = upc  # Composition - wrap the UPC

        num_points = len(upc.pcd.points)

        # Validate labels
        if len(labels) != num_points:
            raise ValueError(f"Labels ({len(labels)}) must match points ({num_points})")

        # Validate scores
        if scores.ndim == 1:
            if len(scores) != num_points:
                raise ValueError(f"Scores ({len(scores)}) must match points ({num_points})")
        elif scores.ndim == 2:
            if scores.shape[0] != num_points:
                raise ValueError(f"Scores shape {scores.shape} doesn't match points ({num_points})")

        # Store as numpy arrays (parallel to pcd.points)
        self.labels = labels.astype(np.int32)
        self.scores = scores.astype(np.float32)
        self.label_names = label_names or {}

        # Update wrapped UPC metadata
        self.upc.add_metadata('has_labels', True)
        self.upc.add_metadata('num_classes', len(np.unique(labels)))
        self.upc.add_metadata('label_names', self.label_names)

    # Delegate properties to wrapped UPC
    @property
    def pcd(self) -> o3d.geometry.PointCloud:
        """Access underlying Open3D point cloud."""
        return self.upc.pcd

    @property
    def metadata(self) -> Dict:
        """Access underlying metadata."""
        return self.upc.metadata

    @classmethod
    def from_ml_inference(cls, upc: UnifiedPointCloud,
                          inference_results: Dict,
                          label_names: Optional[Dict[int, str]] = None):
        """
        Create from ML inference results.

        Args:
            upc: Source UnifiedPointCloud
            inference_results: Dict with 'predict_labels' and 'predict_scores'
            label_names: Class name mapping

        Returns:
            LabeledPointCloud instance
        """
        labels = inference_results['predict_labels']
        scores = inference_results['predict_scores']

        return cls(upc, labels, scores, label_names)

    def extract_label(self, label: int) -> 'LabeledPointCloud':
        """
        Extract points with specific label value.
        
        Args:
            label: Integer label value to extract
            
        Returns:
            New LabeledPointCloud with only points matching the label
        """
        mask = self.labels == label
        indices = np.where(mask)[0]

        if len(indices) == 0:
            print(f"Warning: No points found with label {label}")

        # Create subset point cloud
        new_pcd = self.pcd.select_by_index(indices)
        new_labels = self.labels[mask]
        new_scores = self.scores[mask]

        # Create new UPC for subset
        subset_upc = UnifiedPointCloud(new_pcd, metadata=self.metadata.copy())
        return LabeledPointCloud(subset_upc, new_labels, new_scores, self.label_names)

    def split_by_label(self) -> list:
        """
        Split the labeled point cloud into separate LabeledPointClouds for each unique label.

        Returns:
            List of LabeledPointCloud objects, one per unique label.
        """
        unique_labels = np.unique(self.labels)
        split_lpcs = []
        for label in unique_labels:
            lpc = self.extract_label(label)
            split_lpcs.append(lpc)
        return split_lpcs

    def get_label_statistics(self) -> Dict[str, int]:
        """Get point counts per label."""
        unique, counts = np.unique(self.labels, return_counts=True)
        stats = {}
        for label, count in zip(unique, counts):
            name = self.label_names.get(label, f"class_{label}")
            stats[name] = int(count)
        return stats

    def filter_by_confidence(self, threshold: float) -> 'LabeledPointCloud':
        """Remove low-confidence predictions."""
        if self.scores.ndim == 1:
            mask = self.scores >= threshold
        else:
            mask = np.max(self.scores, axis=1) >= threshold

        indices = np.where(mask)[0]
        new_pcd = self.pcd.select_by_index(indices)
        new_labels = self.labels[mask]
        new_scores = self.scores[mask]

        # Create new UPC for filtered subset
        filtered_upc = UnifiedPointCloud(new_pcd, metadata=self.metadata.copy())
        return LabeledPointCloud(filtered_upc, new_labels, new_scores, self.label_names)

    def get_confidence_per_point(self) -> np.ndarray:
        """Get max confidence score for each point's predicted label."""
        if self.scores.ndim == 1:
            return self.scores
        else:
            return np.max(self.scores, axis=1)

    def colorize_by_labels(self, colormap: Optional[Dict[int, np.ndarray]] = None):
        """
        Apply colors based on semantic labels.
        
        Args:
            colormap: Optional dict mapping label -> RGB array.
                     If None, uses default colormap.
        """
        if colormap is None:
            # Default colormap: generate distinct colors for each label
            unique_labels = np.unique(self.labels)
            colormap = {}
            for i, label in enumerate(unique_labels):
                # Use HSV to generate distinct colors
                hue = (i * 137.5) % 360  # Golden angle
                rgb = self._hsv_to_rgb(hue / 360, 0.8, 0.9)
                colormap[label] = rgb

        # Apply colors
        colors = np.zeros((len(self.labels), 3), dtype=np.float64)
        for label, color in colormap.items():
            mask = self.labels == label
            colors[mask] = color

        self.pcd.colors = o3d.utility.Vector3dVector(colors)
        print(f"Applied colors to {len(np.unique(self.labels))} label classes")

    @staticmethod
    def _hsv_to_rgb(h: float, s: float, v: float) -> np.ndarray:
        """Convert HSV to RGB (all values 0-1)."""

        return np.array(colorsys.hsv_to_rgb(h, s, v))

    def __repr__(self):
        return (f"LabeledPointCloud(points={len(self.pcd.points)}, "
                f"num_classes={len(np.unique(self.labels))}, "
                f"labels={list(self.label_names.values())})")
