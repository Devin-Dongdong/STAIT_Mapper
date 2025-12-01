"""
Example_ActorLocations.py

Load an ActorCollection and plot all actor collision boxes in 3D
using matplotlib. Boxes are transparent; view auto-rotates.

This script is based on Example_Actors.py and the Actor classes.

Usage:
    python Example_ActorLocations.py

Edit `path_actors` to point at your expanded actor directory.

Contributors: Jon Touryan
"""
# Add ClassDefinitions to path for imports
import sys
sys.path.insert(0, r'C:\Software\stait-core\Analysis\Python\ClassDefinitions')


import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from ActorCollection import ActorCollection


def _get_box_from_attributes(attrs):
    """
    Try to infer a collision box from common attribute patterns.
    Returns (center: np.ndarray(3,), size: np.ndarray(3,)) or None.

    Supported patterns (example):
    - attrs['collision_box_center_x'], attrs['collision_box_center_y'], etc.
    - attrs['collision_box'] = { 'center': [x,y,z], 'size': [sx,sy,sz] }
    - attrs['bbox'] = { 'min': [x0,y0,z0], 'max': [x1,y1,z1] }
    - attrs['position'] + attrs['dimensions']
    - attrs['location'] + attrs['size']
    """
    if not isinstance(attrs, dict):
        return None

    # Pattern 0: Flat attributes collision_box_center_x, collision_box_center_y, etc.
    center_keys = ['collision_box_center_x', 'collision_box_center_y', 'collision_box_center_z']
    size_keys = ['collision_box_extent_x', 'collision_box_extent_y', 'collision_box_extent_z']
    
    if all(k in attrs for k in center_keys) and all(k in attrs for k in size_keys):
        try:
            center = np.array([attrs[k] for k in center_keys], dtype=float)
            size = np.array([attrs[k] for k in size_keys], dtype=float)
            if center.shape == (3,) and size.shape == (3,):
                return center, size
        except (ValueError, TypeError):
            pass

    # Pattern 1: collision_box dict
    cb = attrs.get('collision_box')
    if isinstance(cb, dict):
        center = np.asarray(cb.get('center'), dtype=float)
        size = np.asarray(cb.get('size'), dtype=float)
        if center.shape == (3,) and size.shape == (3,):
            return center, size

    # Pattern 2: bbox min/max
    bbox = attrs.get('bbox')
    if isinstance(bbox, dict):
        mn = np.asarray(bbox.get('min'), dtype=float)
        mx = np.asarray(bbox.get('max'), dtype=float)
        if mn.shape == (3,) and mx.shape == (3,):
            center = (mn + mx) / 2.0
            size = (mx - mn)
            return center, size

    # Pattern 3: position + dimensions
    pos = attrs.get('position') or attrs.get('location')
    dims = attrs.get('dimensions') or attrs.get('size')
    if isinstance(pos, (list, tuple, np.ndarray)) and isinstance(dims, (list, tuple, np.ndarray)):
        center = np.asarray(pos, dtype=float)
        size = np.asarray(dims, dtype=float)
        if center.shape == (3,) and size.shape == (3,):
            return center, size

    return None


def _make_box_vertices(center, size):
    """
    Return 8 vertices (x,y,z) for an axis-aligned box defined by center and size.
    Size is full extents (width, depth, height)."""
    cx, cy, cz = center
    sx, sy, sz = size / 2.0
    # Corners
    verts = np.array([
        [cx - sx, cy - sy, cz - sz],
        [cx + sx, cy - sy, cz - sz],
        [cx + sx, cy + sy, cz - sz],
        [cx - sx, cy + sy, cz - sz],
        [cx - sx, cy - sy, cz + sz],
        [cx + sx, cy - sy, cz + sz],
        [cx + sx, cy + sy, cz + sz],
        [cx - sx, cy + sy, cz + sz],
    ])
    return verts


def _box_faces(verts):
    """Return faces (list of vertex index lists) for a box."""
    return [
        [verts[i] for i in [0, 1, 2, 3]],  # bottom
        [verts[i] for i in [4, 5, 6, 7]],  # top
        [verts[i] for i in [0, 1, 5, 4]],  # front
        [verts[i] for i in [2, 3, 7, 6]],  # back
        [verts[i] for i in [1, 2, 6, 5]],  # right
        [verts[i] for i in [0, 3, 7, 4]],  # left
    ]


def _set_axes_equal(ax):
    """Make 3D plot axes have equal scale."""
    x_limits = ax.get_xlim3d()
    y_limits = ax.get_ylim3d()
    z_limits = ax.get_zlim3d()
    x_range = abs(x_limits[1] - x_limits[0])
    y_range = abs(y_limits[1] - y_limits[0])
    z_range = abs(z_limits[1] - z_limits[0])
    max_range = max([x_range, y_range, z_range])
    x_middle = np.mean(x_limits)
    y_middle = np.mean(y_limits)
    z_middle = np.mean(z_limits)
    ax.set_xlim3d([x_middle - max_range/2, x_middle + max_range/2])
    ax.set_ylim3d([y_middle - max_range/2, y_middle + max_range/2])
    ax.set_zlim3d([z_middle - max_range/2, z_middle + max_range/2])


def main():
    # Update this path to your expanded actors root folder
    path_actors = r'C:\Software\stait-exampledata\Strike\level00\HWT02\Actors'

    print('Loading ActorCollection...')
    ac = ActorCollection.read_expanded(path_actors)
    print(f"Loaded {len(ac.Collection)} actors")

    boxes = []
    names = []
    for actor in ac.Collection:
        info = _get_box_from_attributes(actor.Attributes)
        if info is None:
            # Try possessions for collision info
            if isinstance(actor.Possessions, dict):
                for _, poss in actor.Possessions.items():
                    if hasattr(poss, 'Attributes') and isinstance(poss.Attributes, dict):
                        info = _get_box_from_attributes(poss.Attributes)
                        if info is not None:
                            break
        if info is None:
            continue
        center, size = info
        boxes.append((center, size))
        names.append(actor.Attributes.get('name') or actor.Attributes.get('id') or 'actor')

    if not boxes:
        print('No collision boxes found in Attributes/Possessions. Nothing to plot.')
        return

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')
    ax.set_title('Actor Collision Boxes (transparent)')

    # Plot each box
    colors = plt.cm.tab20(np.linspace(0, 1, len(boxes)))
    all_pts = []
    for i, (center, size) in enumerate(boxes):
        # Plot only reasonable size boxes
        if size.max() <= 1000 and size.min() >= 5:
            verts = _make_box_vertices(center, size)
            faces = _box_faces(verts)
            box = Poly3DCollection(faces, facecolors=colors[i], edgecolors='k', linewidths=0.5, alpha=0.25)
            ax.add_collection3d(box)
            all_pts.append(verts)
            # label at center of collision box
            #ax.text(center[0], center[1], center[2], str(names[i]), fontsize=8)

    # Fit axes limits around all points
    all_pts = np.vstack(all_pts)
    ax.set_xlim(all_pts[:, 0].min(), all_pts[:, 0].max())
    ax.set_ylim(all_pts[:, 1].min(), all_pts[:, 1].max())
    ax.set_zlim(all_pts[:, 2].min(), all_pts[:, 2].max())
    _set_axes_equal(ax)

    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_zlabel('Z')

    # Simple rotation animation
    def _animate():
        for az in range(0, 180, 2):
            ax.view_init(elev=30, azim=az)
            plt.pause(0.02)
    
    print('Displaying plot (close window to end)...')
    # Start rotation asynchronously-ish
    try:
        _animate()
    except Exception:
        pass

    plt.show()


if __name__ == '__main__':
    main()
