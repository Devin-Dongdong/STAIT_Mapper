# core/labeled_point_cloud.py
'''LabeledPointCloud class definition for point clouds with semantic labels.'''

from typing import Optional, Dict
from core.unified_point_cloud import UnifiedPointCloud
import numpy as np

class LabeledPointCloud(UnifiedPointCloud):
    """Point cloud with per-point semantic labels and confidence scores."""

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
        super().__init__(upc.pcd, metadata=upc.metadata.copy())

        num_points = len(self.pcd.points)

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

        # Update metadata
        self.add_metadata('has_labels', True)
        self.add_metadata('num_classes', len(np.unique(labels)))
        self.add_metadata('label_names', self.label_names)

    @classmethod
    def from_ml_inference(cls, upc: UnifiedPointCloud,
                          inference_results: Dict,
                          label_names: Optional[Dict[int, str]] = None):
        """
        Create from Open3D ML inference results.

        Args:
            upc: Source UnifiedPointCloud
            inference_results: Dict with 'predict_labels' and 'predict_scores'
            label_names: Class name mapping
        """
        labels = inference_results['predict_labels']
        instance = cls(upc, labels, label_names)
        instance.add_metadata('confidence_scores', inference_results['predict_scores'])
        return instance

    def split_by_label(self, label_key: int) -> 'LabeledPointCloud':
        """Extract points with specific label."""
        mask = self.labels == label_key
        indices = np.where(mask)[0]

        # Create new point cloud with subset
        new_pcd = self.pcd.select_by_index(indices)
        new_labels = self.labels[mask]

        return LabeledPointCloud(
            UnifiedPointCloud(new_pcd),
            new_labels,
            self.label_names
        )

    def colorize_by_labels(self, colormap: Optional[Dict[int, np.ndarray]] = None):
        """Apply colors based on semantic labels."""
        # Default colormap or custom
        # Apply colors to self.pcd.colors
        # TODO: Implement colorization logic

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

        return LabeledPointCloud(
            UnifiedPointCloud(new_pcd),
            new_labels,
            new_scores,
            self.label_names
        )

    def get_confidence_per_point(self) -> np.ndarray:
        """Get max confidence score for each point's predicted label."""
        if self.scores.ndim == 1:
            return self.scores
        else:
            # Return confidence of predicted class
            return np.max(self.scores, axis=1)
