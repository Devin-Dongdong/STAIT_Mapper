"""Example_IMU.py

Compute orientation from IMU sensor channels using the `ahrs` package
and compare the result with orientation quaternions stored in the IMU
TimeSeries (.pqt/.json). The script attempts to be robust to several
common column name variants for accelerometer, gyroscope and magnetometer.

Usage: edit the dataset paths at the bottom and run:
    python Example_IMU.py

This file relies on the TimeSeries class in ClassDefinitions (same folder
layout as other examples).

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
# Add ClassDefinitions to path for imports
import sys
sys.path.insert(0, r'C:\Software\stait-core\Analysis\Python\ClassDefinitions')

from typing import Tuple, Optional
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.spatial.transform import Rotation

from TimeSeries import TimeSeries


def _find_columns(df: pd.DataFrame, candidates: list) -> Optional[list]:
    """Return the first matching list of column names found in df from a
    list of candidate name-lists. Each element in candidates is itself a
    list of column names that must all be present.
    """
    cols = set(df.columns)
    for cand in candidates:
        if all(c in cols for c in cand):
            return cand
    return None


def extract_imu_vectors(ts: TimeSeries) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray], np.ndarray]:
    """Extract accel, gyro, mag (optional) and time arrays from a TimeSeries.

    Returns (t, acc, gyr, mag) where acc/gyr/mag are Nx3 arrays and mag may
    be None if not present.
    """
    df = ts.Data
    # Common candidate column sets (most specific first)
    accel_candidates = [
        ['acceleration_x','acceleration_y','acceleration_z'],
        ['accel_x','accel_y','accel_z'],
        ['accelerometer_x','accelerometer_y','accelerometer_z']
    ]
    gyro_candidates = [
        ['gyro_x','gyro_y','gyro_z'],
        ['angular_velocity_x','angular_velocity_y','angular_velocity_z'],
        ['gyroscope_x','gyroscope_y','gyroscope_z']
    ]
    mag_candidates = [
        ['magnetometer_x','magnetometer_y','magnetometer_z'],
        ['mag_x','mag_y','mag_z'],
        ['magnet_x','magnet_y','magnet_z']
    ]

    a_cols = _find_columns(df, accel_candidates)
    g_cols = _find_columns(df, gyro_candidates)
    m_cols = _find_columns(df, mag_candidates)

    if a_cols is None or g_cols is None:
        raise ValueError('Could not find required accel/gyro columns in IMU TimeSeries. Columns found: ' + ','.join(list(df.columns)))

    t = df['time'].to_numpy(dtype=float)
    acc = df[a_cols].to_numpy(dtype=float)
    gyr = df[g_cols].to_numpy(dtype=float)
    mag = df[m_cols].to_numpy(dtype=float) if m_cols is not None else None

    return t, acc, gyr, mag


def compute_orientation_madgwick(acc: np.ndarray, gyr: np.ndarray, mag: Optional[np.ndarray], sample_period: float = None, beta: float = 0.1) -> np.ndarray:
    """Compute orientation quaternions using the Madgwick filter from `ahrs`.

    acc: Nx3 m/s^2 (or g units)
    gyr: Nx3 in deg/s or rad/s (we expect deg/s or will convert if unit guess is rad/s)
    mag: Nx3 in nT or None
    sample_period: seconds between samples. If None, computed from index spacing.

    Returns Nx4 array of quaternions in (w,x,y,z) order to match the TimeSeries convention.
    """
    try:
        from ahrs.filters import Madgwick
    except Exception as e:
        raise ImportError('The `ahrs` package is required to compute orientation. Install with `pip install ahrs`') from e

    N = acc.shape[0]
    if sample_period is None:
        sample_period = 1.0 / 200.0  # default fallback 200 Hz

    # Ensure gyro is in rad/s for Madgwick which expects rad/s
    # Heuristic: if median absolute value < 1.0 assume it's radians, else degrees
    medg = np.median(np.abs(gyr))
    gyr_rad = gyr.copy()
    if medg > 1.0:  # likely degrees/sec
        print(f'Assuming gyro in deg/s (median abs {medg:.2f}), converting to rad/s')
        gyr_rad = np.deg2rad(gyr)

    # Create filter
    filt = Madgwick(beta=beta, sampleperiod=sample_period)

    q = np.zeros((N, 4), dtype=float)
    # initialize to identity quaternion
    q[0] = np.array([1.0, 0.0, 0.0, 0.0])

    for i in range(1, N):
        if mag is None:
            q[i] = filt.updateIMU(q[i-1], gyr_rad[i], acc[i])
        else:
            q[i] = filt.updateMARG(q[i-1], gyr_rad[i], acc[i], mag[i])

    # Madgwick returns (w,x,y,z) or sometimes (x,y,z,w) depending on version; ensure w-first
    # We'll trust the ahrs Madgwick which returns q as array [w,x,y,z]
    return q


def read_imu_and_compare(path_root: str, imu_type: str, max_samples: int = 10000):
    # Read IMU timeseries (local IMU with raw sensor data)
    path_imu_local = path_root + f'\\imu_local_{imu_type}'
    imu_local = TimeSeries.read_stait(path_imu_local)

    # Extract sensor arrays
    t, acc, gyr, mag = extract_imu_vectors(imu_local)
    print(f'Extracted {len(t)} samples from IMU TimeSeries with accel, gyro, mag={mag is not None}')
 
    # Limit to max_samples for speed, and convert units if needed
    t = t[:max_samples]
    acc = acc[:max_samples] * 9.80655 / 1000    # convert mg to m/s^2
    gyr = gyr[:max_samples]
    if mag is not None:
        mag = mag[:max_samples] / 10            # convert mG to mT

    # Estimate sample period from time values (assume time in seconds or ms)
    dt = np.median(np.diff(t)) if len(t) > 1 else 0.005
    # If time values look like milliseconds (>1e3) convert to seconds for filter
    if np.median(t) > 1e3:
        dt = dt / 1000.0

    # Compute orientation from acc, gyr, mag using Madgwick filter
    est_local = compute_orientation_madgwick(acc, gyr, mag, sample_period=dt, beta=0.01)  # Nx4 (w,x,y,z)

    # Prepare IMU stored orientation (if present)
    df = imu_local.Data
    quat_cols = None
    for variant in [['orientation_w','orientation_x','orientation_y','orientation_z'], ['quat_w','quat_x','quat_y','quat_z']]:
        if all(c in df.columns for c in variant):
            quat_cols = variant
            break

    # Extract stored quaternions if present
    stored_local = None
    if quat_cols is not None:
        qdf = df[quat_cols].to_numpy(dtype=float)
        stored_local = qdf                                  # assumed w,x,y,z

    # Limit stored_q to max_samples if needed
    stored_local = stored_local[:max_samples] if stored_local is not None else None

    # Read IMU timeseries (world IMU with processed data)
    path_imu_world = path_root + f'\\imu_world_{imu_type}'
    imu_world = TimeSeries.read_stait(path_imu_world)

    # Extract world/global euler angles
    df = imu_world.Data
    yaw = pitch = roll = None
    euler_cols = ['course','pitch','roll']
    if all(c in df.columns for c in euler_cols):
        yaw   = df['course'].to_numpy(dtype=float)
        pitch = df['pitch'].to_numpy(dtype=float)
        roll  = df['roll'].to_numpy(dtype=float)
        yaw   = np.deg2rad(yaw[:max_samples])
        pitch = np.deg2rad(pitch[:max_samples])
        roll  = np.deg2rad(roll[:max_samples])
        angles = np.column_stack((yaw, pitch, roll))

    # Convert to Rotation objects (Note: scipy uses (x,y,z,w) by default)
    rotations_a = Rotation.from_quat(stored_local, scalar_first=True)
    rotations_b = Rotation.from_euler('zyx', angles, degrees=False)
    rotations_c = Rotation.from_quat(est_local, scalar_first=True)
    
    # Sanity Check: Rotate stored data by 90 degrees about Z and test alignment code
    #rotations_a = Rotation.from_quat(stored_q, scalar_first=True)
    #rotation_vector = Rotation.from_rotvec([0, 0, np.pi/2]) 
    #rotations_a = rotation_vector.apply(rotations_a.as_rotvec())
    #rotations_a = Rotation.from_rotvec(rotations_a)

    # Align the two sets of rotations (weighted by angular velocity to minimize dynamic segments)
    avg_velocity = np.gradient(angles, axis=0)
    avg_velocity = np.mean(np.abs(avg_velocity), axis=1) + 1e-6  # avoid zero division
    rotation_alignment, rmsd = Rotation.align_vectors(rotations_a.as_rotvec(), rotations_b.as_rotvec(), weights=1/avg_velocity)
    #rotation_alignment = Rotation.from_rotvec([0, 0, 0])  # Identity for no alignment (debug)

    # Print the optimal rotation in euler angles and RMSD
    optimal_rotation = rotation_alignment.as_euler('zyx', degrees=True)
    print("Optimal Rotation Quaternion:", optimal_rotation)
    print("RMSD:", rmsd)

    # Apply the optimal rotation to the computed quaternions
    stored_rotated = rotation_alignment.apply(rotations_a.as_rotvec())
    stored_rotated = Rotation.from_rotvec(stored_rotated)
    
    est_rotated = rotation_alignment.apply(rotations_c.as_rotvec())
    est_rotated = Rotation.from_rotvec(est_rotated)

    # Convert back to euler angles for easier visualization & interpretation
    stored = stored_rotated.as_euler('zyx', degrees=False)      # yaw, pitch, roll
    est = est_rotated.as_euler('zyx', degrees=False)            # yaw, pitch, roll
    #est = rotations_c.as_euler('zyx', degrees=False)            # yaw, pitch, roll (without alignment)


    # Plot comparison: unwrapped euler angles over time
    times_sec = t if np.median(t) <= 1e3 else t / 1000.0

    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 8))
    labels = ['z (yaw)','y (pitch)','z (roll)']
    for i in range(3):
        # Plot computed angles
        axes[i].plot(times_sec, np.unwrap(est[:, i]), label='madgwick ' + labels[i], alpha=0.5)
        if stored is not None:
            # Plot stored angles if present
            axes[i].plot(times_sec, np.unwrap(stored[:, i]), label='local ' + labels[i])
        # Plot world IMU angles if present
        if yaw is not None and i == 0:
            axes[i].plot(times_sec, np.unwrap(yaw), label='global z (yaw)')
        if pitch is not None and i == 1:
            axes[i].plot(times_sec, np.unwrap(pitch), label='global y (pitch)')
        if roll is not None and i == 2:
            axes[i].plot(times_sec, np.unwrap(roll), label='global x (roll)')
        axes[i].legend()
        axes[i].set_ylabel(labels[i])

    axes[-1].set_xlabel('time (s)')
    fig.suptitle('IMU orientation: computed (Madgwick) vs original (Noraxon)')
    plt.tight_layout()
    plt.show()


if __name__ == '__main__':
    # Edit this path to point to your local IMU dataset (use level00 for faster compute and to avoid nan issues)
    path_root = r'C:\Software\stait-exampledata\Strike\level00\HWT02'
    imu_type = 'left_hand'  # 'head', 'left_hand', 'upper_spine', 'pelvis', 'object_1', etc.
    read_imu_and_compare(path_root, imu_type, 50000)
