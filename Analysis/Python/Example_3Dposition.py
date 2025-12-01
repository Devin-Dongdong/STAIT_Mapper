"""Example_3Dposition.py

Reads STAIT TrackerSeries data (head and controller) and plots 3D
distributions of positions. Color and alpha vary with time so the
evolution of position is visible. If matplotlib.animation is available,
an animated view is provided.

Usage: edit the file paths below to point to your STAIT .pqt/.json pairs
and run:
    python Example_3Dposition.py

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
# Add ClassDefinitions to path for imports
import sys
sys.path.insert(0, r'C:\Software\stait-core\Analysis\Python\ClassDefinitions')


import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
from matplotlib import cm
from matplotlib.animation import FuncAnimation

from TimeSeries import TimeSeries
from TrackerSeries import TrackerSeries


def load_positions(ts: TrackerSeries):
    # Expect columns location_x, location_y, location_z
    df = ts.Data
    x = df['location_x'].to_numpy()
    y = df['location_y'].to_numpy()
    z = df['location_z'].to_numpy()
    t = df['time'].to_numpy()
    return x, y, z, t


def plot_3d_positions(path_head: str, path_controller: str = None):
    # Get head and controller positions
    head = TrackerSeries.read_stait(path_head)
    hx, hy, hz, ht = load_positions(head)
    h_valid = ~np.isnan(hx)
    hx = hx[h_valid]; hy = hy[h_valid]; hz = hz[h_valid]; ht = ht[h_valid]

    if path_controller:
        ctrl = TrackerSeries.read_stait(path_controller)
        cx, cy, cz, ct = load_positions(ctrl)
        c_valid = ~np.isnan(cx)
        cx = cx[c_valid]; cy = cy[c_valid]; cz = cz[c_valid]; ct = ct[c_valid]
    else:
        cx = cy = cz = ct = None

    # Normalize time to 0..1 for color/alpha mapping
    ht_norm = (ht - ht.min()) / (ht.max() - ht.min() + 1e-12)
    head_colors = cm.viridis(ht_norm)
    head_alphas = 0.3 + 0.7 * ht_norm  # older points more transparent
    head_colors[:, 3] = head_alphas

    # Create 3D scatter plot
    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')
    head_scatter = ax.scatter(hx, hy, hz, c=head_colors, s=10, depthshade=True, label='head')

    if path_controller and cx is not None:
        # map controller time to head timeline (if different length) via interpolation
        #ct_mapped = np.interp(ht, ct, ct) if ct is not None else ht
        ct_norm = (ct - ct.min()) / (ct.max() - ct.min() + 1e-12)
        ctrl_colors = cm.plasma(ct_norm)
        ctrl_alphas = 0.3 + 0.7 * ct_norm
        ctrl_colors[:, 3] = ctrl_alphas
        ctrl_scatter = ax.scatter(cx, cy, cz, c=ctrl_colors, s=8, marker='o', label='controller')
    else:
        ctrl_scatter = None

    # Labels and legend
    ax.set_xlabel('X (cm)')
    ax.set_ylabel('Y (cm)')
    ax.set_zlabel('Z (cm)')
    ax.set_title('3D Position Distribution (color/alpha ~ time)')
    ax.legend()

    # Optional animation: rotate the view and progressively highlight recent points
    #def update(frame):
    #    angle = (frame % 360)
    #    ax.view_init(elev=30, azim=angle)
    #    return head_scatter,

    #anim = FuncAnimation(fig, update, frames=np.arange(0, 360, 2), interval=50, blit=False)

    plt.show()


if __name__ == '__main__':
    # Edit paths below to your local example files (without extension)
    path_root = r'C:\Software\stait-exampledata\Strike\level01\HWT02'
    path_head = path_root + r'\vr_head'
    path_controller_right = path_root + r'\vr_controller_right'
    plot_3d_positions(path_head, path_controller_right)
