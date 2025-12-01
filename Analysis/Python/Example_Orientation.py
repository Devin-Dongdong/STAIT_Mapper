"""Example_Orientation.py

Reads `vr_head` (TrackerSeries) and `imu_local_head` (TimeSeries) and plots
orientation x/y/z for both. Each series is trimmed to start at the first
non-NaN orientation sample.

Usage: update paths to point to your STAIT files and run:
    python Example_Orientation.py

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

from TimeSeries import TimeSeries
from TrackerSeries import TrackerSeries


def first_non_nan_start(arr: np.ndarray):
    # returns index of first non-nan element or 0 if none
    isn = ~np.isnan(arr)
    idx = np.argmax(isn) if np.any(isn) else 0
    return idx


def extract_orientation_from_tracker(ts: TrackerSeries):

    df = ts.Data
    # # Attempt to read forward/left/up vectors and compute approximate orientation
    # if all(c in df.columns for c in ['forward_x','forward_y','forward_z']):
    #     print('Tracker Orientation not found, approximating from forward vector')
    #     from scipy.spatial.transform import Rotation as R
    #     forward = [df['forward_x'].to_numpy(dtype=float), df['forward_y'].to_numpy(dtype=float), df['forward_z'].to_numpy(dtype=float)]
    #     left = [df['left_x'].to_numpy(dtype=float), df['left_y'].to_numpy(dtype=float), df['left_z'].to_numpy(dtype=float)]
    #     up = [df['up_x'].to_numpy(dtype=float), df['up_y'].to_numpy(dtype=float), df['up_z'].to_numpy(dtype=float)]
    #     rotation_matrix = np.array([left, up, forward]).T  # Transpose so each column is a basis vector
    #     # Create a mirroring matrix for the Z-axis (this flips the handedness of the coordinate system)
    #     mirror_z = np.array([
    #         [1, 0, 0],
    #         [0, 1, 0],
    #         [0, 0, -1]
    #     ])
    #     rotation_matrix = mirror_z @ rotation_matrix @ mirror_z
    #     # Detect rows with any NaNs in the rotation matrix
    #     nan_rows_mask = np.isnan(rotation_matrix).any(axis=(1, 2))
    #     # Create rotation object only for valid rows
    #     rotation = R.from_matrix(rotation_matrix[~nan_rows_mask])
    #     # Get Euler angles for valid rows; 'ZYX': Yaw (Z), Pitch (Y), Roll (X)
    #     euler = rotation.as_euler('ZYX', degrees=False)
    #     return df['time'].to_numpy(dtype=float)[~nan_rows_mask], euler[:,0], euler[:,1], euler[:,2]

    # Attempt to read forward/left/up vectors and compute approximate orientation
    if all(c in df.columns for c in ['forward_x','forward_y','forward_z']):
        print('Tracker Orientation not found, approximating from forward vector')
        fx = df['forward_x'].to_numpy(dtype=float)
        fy = df['forward_y'].to_numpy(dtype=float)
        fz = df['forward_z'].to_numpy(dtype=float)
        uy = df['up_y'].to_numpy(dtype=float)
        uz = df['up_z'].to_numpy(dtype=float)
        # approximate orientation angles from forward vector
        yaw = np.arctan2(fy, fx)
        pitch = np.arctan2(fz, np.sqrt(fx*fx + fy*fy))
        roll = np.arctan2(uy, uz)
        return df['time'].to_numpy(dtype=float), yaw, pitch, roll

    raise ValueError('Could not find orientation columns in tracker TimeSeries')


def extract_orientation_from_imu(ts: TimeSeries):
    
    df = ts.Data
    # look for Euler angles first
    euler_cols = ['course','pitch','roll']
    if all(c in df.columns for c in euler_cols):
        ox = df['course'].to_numpy(dtype=float)
        oy = df['pitch'].to_numpy(dtype=float)
        oz = df['roll'].to_numpy(dtype=float)
        nan_rows_mask = np.isnan(ox) | np.isnan(oy) | np.isnan(oz)
        ox = np.deg2rad(ox[~nan_rows_mask])
        oy = np.deg2rad(oy[~nan_rows_mask])
        oz = np.deg2rad(oz[~nan_rows_mask])
        return df['time'].to_numpy(dtype=float)[~nan_rows_mask], ox, oy, oz

    # try quaternions for imu as well
    quat_cols = ['orientation_w','orientation_x','orientation_y','orientation_z']
    if all(c in df.columns for c in quat_cols):
        from scipy.spatial.transform import Rotation as R
        q = df[quat_cols].to_numpy(dtype=float)
        nan_rows_mask = np.isnan(q).any(axis=1)
        q = q[~nan_rows_mask]
        # scipy expects [x,y,z,w] by default; ensure correct ordering if needed
        # Here we assume dataframe order is w,x,y,z -> convert
        q_xyzw = q[:, [1,2,3,0]]
        r = R.from_quat(q_xyzw)
        euler = r.as_euler('zyx', degrees=False)
        return df['time'].to_numpy(dtype=float)[~nan_rows_mask], euler[:,0], euler[:,1], euler[:,2]
    
    raise ValueError('Could not find orientation columns in IMU TimeSeries')


def align_and_plot(head_path: str, imu_path: str):
    head = TrackerSeries.read_stait(head_path)
    imu = TimeSeries.read_stait(imu_path)

    th, hx, hy, hz = extract_orientation_from_tracker(head)
    ti, ix, iy, iz = extract_orientation_from_imu(imu)

    print(head.DataAttributes.time.Units.lower())

    # # Time to seconds if needed (NOTE CURRENTLY LABELED INCORRECT IN JSON)
    # if head.DataAttributes.time.Units.lower() in ['ms','milliseconds']:
    #     print('Converting head time from ms to sec')
    #     th = th / 1000.0
    # if imu.DataAttributes.time.Units.lower() in ['ms','milliseconds']:
    #     print('Converting imu time from ms to sec')
    #     ti = ti / 1000.0

    # Trim to first non-NaN for each
    start_h = first_non_nan_start(hx)
    start_i = first_non_nan_start(ix)

    # align times by shifting both to zero at their respective starts
    th_trim = (th[start_h:] - th[start_h]) / 1000.0  # convert to seconds
    hx_trim = hx[start_h:]
    hy_trim = hy[start_h:]
    hz_trim = hz[start_h:]

    ti_trim = (ti[start_i:] - ti[start_i]) / 1000.0  # convert to seconds
    ix_trim = ix[start_i:]
    iy_trim = iy[start_i:]
    iz_trim = iz[start_i:]

    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 8))
    axes[0].plot(th_trim, np.unwrap(hx_trim), label='vr_head_x')
    axes[0].plot(ti_trim, np.unwrap(ix_trim), label='imu_x')
    axes[0].set_ylabel('orientation x')
    axes[0].legend()

    axes[1].plot(th_trim, np.unwrap(hy_trim), label='vr_head_y')
    axes[1].plot(ti_trim, np.unwrap(iy_trim), label='imu_y')
    axes[1].set_ylabel('orientation y')
    axes[1].legend()

    axes[2].plot(th_trim, np.unwrap(hz_trim), label='vr_head_z')
    axes[2].plot(ti_trim, np.unwrap(iz_trim), label='imu_z')
    axes[2].set_ylabel('orientation z')
    axes[2].set_xlabel('normalized time (sec)')
    axes[2].legend(loc='upper right')

    fig.suptitle('Orientation comparison: vr_head vs imu_head')
    plt.tight_layout()
    plt.show()


if __name__ == '__main__':
    # Edit these paths for your dataset (without extension)
    path_root = r'C:\Software\stait-exampledata\Strike\level00\HWT02'
    path_head = path_root + r'\vr_head'
    path_imu = path_root + r'\imu_local_head'
    align_and_plot(path_head, path_imu)
