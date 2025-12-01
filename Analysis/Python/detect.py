"""
detect.py - Python implementation of MATLAB +detect package functions

This module provides gaze event detection functions equivalent to the MATLAB
+detect package, including detection of blinks, fixations, and saccades.

Functions:
    gaze_blink: Detects blinks from missing gaze data
    gaze_fixation: Detects fixation events using adaptive velocity threshold
    gaze_saccade: Detects saccade events using adaptive velocity threshold

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""

import sys
import os
import numpy as np
import pandas as pd
from typing import Optional, Tuple
from scipy.signal import savgol_filter, medfilt

# Add ClassDefinitions to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ClassDefinitions'))

try:
    from GazeOriginSeries import GazeOriginSeries
except ImportError:
    GazeOriginSeries = None


def gaze_blink(gaze, min_duration: float = 10.0, max_duration: float = 3000.0) -> pd.DataFrame:
    """
    Detects blinks by identifying the start and stop times of missing gaze data.
    
    Args:
        gaze: GazeOriginSeries containing gaze direction unit vector
        min_duration: Minimum duration (in ms) allowed for a blink (default: 10ms)
        max_duration: Maximum duration (in ms) allowed for a blink (default: 3000ms)
    
    Returns:
        DataFrame with columns: start_time, stop_time, type
    
    Example:
        blink_events = gaze_blink(gaze)
        blink_events = gaze_blink(gaze, min_duration=None, max_duration=1000)
    """
    # Check inputs
    if GazeOriginSeries and not isinstance(gaze, GazeOriginSeries):
        raise TypeError('gaze input must be a GazeOriginSeries')
    
    if not hasattr(gaze, 'IsMissing') or gaze.IsMissing is None:
        raise ValueError('gaze input must contain a valid IsMissing table')
    
    required_cols = ['location_x', 'location_y', 'location_z', 
                     'direction_x', 'direction_y', 'direction_z']
    if not all(col in gaze.IsMissing.columns for col in required_cols):
        raise ValueError('Location and Direction data are missing from GazeOriginSeries.IsMissing')
    
    # Get time in ms
    time_ms = gaze.time.astype(float)
    
    # Get indices for non-missing location but missing direction (blink condition)
    gaze_missing_ix = (
        (~gaze.IsMissing['location_x'] & ~gaze.IsMissing['location_y'] & ~gaze.IsMissing['location_z']) &
        (gaze.IsMissing['direction_x'] & gaze.IsMissing['direction_y'] & gaze.IsMissing['direction_z'])
    )
    
    # Obtain start and stop indices
    idx_start, idx_stop = _logic_to_start_stop(gaze_missing_ix.values)
    
    if len(idx_start) == 0:
        # No blinks detected
        return pd.DataFrame(columns=['start_time', 'stop_time', 'type'])
    
    start_time = time_ms.iloc[idx_start].values
    stop_time = time_ms.iloc[idx_stop].values
    
    # Remove blinks that are too short or too long
    duration = stop_time - start_time
    idx_valid = (duration >= min_duration) & (duration <= max_duration)
    start_time = start_time[idx_valid]
    stop_time = stop_time[idx_valid]
    
    # Construct Event Table
    n_row = len(start_time)
    blink_events = pd.DataFrame({
        'start_time': start_time,
        'stop_time': stop_time,
        'type': ['blink'] * n_row
    })
    
    return blink_events


def gaze_fixation(gaze, 
                  min_duration: float = 20.0,
                  max_duration: float = 300.0,
                  threshold: float = 50.0,
                  median_filt_order: Optional[int] = None,
                  sg_filt_length: Optional[int] = None) -> pd.DataFrame:
    """
    Applies an adaptive velocity threshold method to GazeOriginSeries to
    detect the onset and offset times of fixations.
    
    Args:
        gaze: GazeOriginSeries containing gaze direction unit vector
        min_duration: Minimum duration (in ms) for a fixation (default: 20ms)
        max_duration: Maximum duration (in ms) for a fixation (default: 300ms)
        min_velocity: Minimum velocity threshold in deg/s (default: 50)
        max_velocity: Maximum velocity threshold in deg/s (default: 700)
        threshold: Initial threshold for adaptive detection in deg/s (default: 50)
        median_filt_order: Order for optional median filter on gaze direction
        sg_filt_length: Length (in samples) for optional Savitzky-Golay filter on velocity
    
    Returns:
        DataFrame with columns: start_time, stop_time, type
    
    Example:
        fixation_events = gaze_fixation(gaze)
        fixation_events = gaze_fixation(gaze, median_filt_order=5, sg_filt_length=11)
    """
    # Check inputs
    if GazeOriginSeries and not isinstance(gaze, GazeOriginSeries):
        raise TypeError('gaze input must be a GazeOriginSeries')
    
    # Get required data from GazeOriginSeries
    gaze_direction = np.column_stack([
        gaze.Data['direction_x'].values,
        gaze.Data['direction_y'].values,
        gaze.Data['direction_z'].values
    ])
    
    time_scaler = gaze.Metadata.get('Timescaler', 1000.0)
    time_s = gaze.Data['time'].values / time_scaler
    
    # Apply Median Filter if requested
    if median_filt_order is not None:
        for i in range(3):
            gaze_direction[:, i] = medfilt(gaze_direction[:, i], kernel_size=median_filt_order)
    
    # Compute change in angle between consecutive direction vectors
    dot_product = np.sum(gaze_direction[:-1, :] * gaze_direction[1:, :], axis=1)
    dot_product = np.clip(dot_product, -1.0, 1.0)  # Ensure valid range for arccos
    delta_omega = np.degrees(np.arccos(dot_product))
    
    # Compute rotational velocity
    rotational_velocity = np.concatenate([[np.nan], delta_omega / np.diff(time_s)])
    rotational_velocity = np.abs(rotational_velocity)
    
    # Apply Savitzky-Golay filter if requested
    if sg_filt_length is not None:
        rotational_velocity = savgol_filter(rotational_velocity, sg_filt_length, 2)

    # Set NaN values to zero velocity
    nan_idx = np.isnan(rotational_velocity)
    rotational_velocity[nan_idx] = 0.0
    
    # Detect stationary events (fixations)
    start_time, stop_time, start_idx, stop_idx = _detect_stationary_events(
        rotational_velocity, time_s,
        min_duration / time_scaler,
        max_duration / time_scaler,
        threshold
    )
    
    # Scale start and stop times back to original units
    start_time = start_time * time_scaler
    stop_time = stop_time * time_scaler
    
    # Construct Events Table
    n_row = len(start_time)
    fixation_events = pd.DataFrame({
        'start_time': start_time,
        'stop_time': stop_time,
        'type': ['fixation'] * n_row
    })
    
    return fixation_events


def gaze_saccade(gaze,
                 min_duration: float = 20.0,
                 max_duration: float = 300.0,
                 min_velocity: float = 50.0,
                 max_velocity: float = 700.0,
                 threshold: float = 50.0,
                 median_filt_order: Optional[int] = None,
                 sg_filt_length: Optional[int] = None) -> pd.DataFrame:
    """
    Applies an adaptive velocity threshold method to GazeOriginSeries to
    detect the onset and offset times of saccades.
    
    Args:
        gaze: GazeOriginSeries containing gaze direction unit vector
        min_duration: Minimum duration (in ms) for a saccade (default: 20ms)
        max_duration: Maximum duration (in ms) for a saccade (default: 300ms)
        min_velocity: Minimum velocity threshold in deg/s (default: 50)
        max_velocity: Maximum velocity threshold in deg/s (default: 700)
        threshold: Initial threshold for adaptive detection in deg/s (default: 50)
        median_filt_order: Order for optional median filter on gaze direction
        sg_filt_length: Length (in samples) for optional Savitzky-Golay filter on velocity
    
    Returns:
        DataFrame with columns: start_time, stop_time, type, duration_ms, length_deg,
                                max_velocity, mean_velocity, median_velocity
    
    Example:
        saccade_events = gaze_saccade(gaze)
        saccade_events = gaze_saccade(gaze, median_filt_order=5, sg_filt_length=11)
    """
    # Check inputs
    if GazeOriginSeries and not isinstance(gaze, GazeOriginSeries):
        raise TypeError('gaze input must be a GazeOriginSeries')
    
    # Get required data from GazeOriginSeries
    gaze_direction = np.column_stack([
        gaze.Data['direction_x'].values,
        gaze.Data['direction_y'].values,
        gaze.Data['direction_z'].values
    ])
    
    time_scaler = gaze.Metadata.get('Timescaler', 1000.0)
    time_s = gaze.Data['time'].values / time_scaler

    # Apply Median Filter if requested
    if median_filt_order is not None:
        for i in range(3):
            gaze_direction[:, i] = medfilt(gaze_direction[:, i], kernel_size=median_filt_order)
    
    # Ensure gaze_direction is still a unit vector
    gaze_direction = gaze_direction / np.linalg.norm(gaze_direction, axis=1, keepdims=True)

    # Compute change in angle between consecutive direction vectors
    dot_product = np.sum(gaze_direction[:-1, :] * gaze_direction[1:, :], axis=1)
    dot_product = np.clip(dot_product, -1.0, 1.0)  # Ensure valid range for arccos
    delta_omega = np.degrees(np.arccos(dot_product))

    # Compute rotational velocity
    rotational_velocity = np.concatenate([[np.nan], delta_omega / np.diff(time_s)])
    rotational_velocity = np.abs(rotational_velocity)

    # Apply Savitzky-Golay filter if requested
    if sg_filt_length is not None:
        rotational_velocity = savgol_filter(rotational_velocity, sg_filt_length, 2)

    # Set NaN values to zero velocity
    nan_idx = np.isnan(rotational_velocity)
    rotational_velocity[nan_idx] = 0.0

    # Detect parabolic events (saccades)
    start_time, stop_time, start_idx, stop_idx = _detect_parabolic_events(
        rotational_velocity, time_s,
        min_duration / time_scaler,
        max_duration / time_scaler,
        threshold
    )
    if start_time.size == 0:
        return pd.DataFrame(columns=[
            'start_time', 'stop_time', 'type', 'duration_ms',
            'length_deg', 'max_velocity', 'mean_velocity', 'median_velocity'
        ])

    # Scale start and stop times back to original units
    start_time = start_time * time_scaler
    stop_time = stop_time * time_scaler
    
    # Compute Standard Saccade Measures
    duration = stop_time - start_time
    
    # Saccade length in degrees
    start_direction = gaze_direction[start_idx, :]
    stop_direction = gaze_direction[stop_idx, :]
    dot_product_endpoints = np.sum(start_direction * stop_direction, axis=1)
    dot_product_endpoints = np.clip(dot_product_endpoints, -1.0, 1.0)
    saccade_length = np.abs(np.degrees(np.arccos(dot_product_endpoints)))
    
    # Velocity measures
    max_vel = np.zeros(len(start_idx))
    median_velocity = np.zeros(len(start_idx))
    
    for i in range(len(start_idx)):
        vel_slice = rotational_velocity[start_idx[i]:stop_idx[i]+1]
        max_vel[i] = np.nanmax(np.abs(vel_slice))
        median_velocity[i] = np.nanmedian(vel_slice)
    
    mean_velocity = saccade_length / (duration / time_scaler)
    
    # Construct Events Table
    saccade_events = pd.DataFrame({
        'start_time': start_time,
        'stop_time': stop_time,
        'type': ['saccade'] * len(start_time),
        'duration_ms': duration,
        'length_deg': saccade_length,
        'max_velocity': max_vel,
        'mean_velocity': mean_velocity,
        'median_velocity': median_velocity
    })
    
    # Remove invalid saccades based on velocity threshold
    idx_valid = (saccade_events['max_velocity'] >= min_velocity) & \
                (saccade_events['max_velocity'] <= max_velocity)
    saccade_events = saccade_events[idx_valid].reset_index(drop=True)
    
    return saccade_events


# ============================================================================
# Private Helper Functions
# ============================================================================

def _logic_to_start_stop(idx: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Converts a sequence of boolean values to indices of the beginning and
    end of each sequence of True values.
    
    Args:
        idx: Boolean array
    
    Returns:
        Tuple of (start_indices, stop_indices)
    """
    idx_padded = np.concatenate([[False], idx, [False]])
    start_idx = np.where(np.diff(idx_padded.astype(int)) == 1)[0]
    stop_idx = np.where(np.diff(idx_padded.astype(int)) == -1)[0] - 1
    return start_idx, stop_idx


def _compute_peak_threshold(x: np.ndarray, 
                            initial_threshold: float = 200.0,
                            min_iterative_diff: float = 1.0) -> float:
    """
    Uses adaptive algorithm from Nyström & Holmqvist (2010) to iteratively
    determine the velocity threshold for saccade detection.
    
    Args:
        x: Velocity data (preferably in degrees/second)
        initial_threshold: Initial velocity threshold (default: 200 deg/s)
        min_iterative_diff: Minimum difference between iterations (default: 1 deg/s)
    
    Returns:
        Peak velocity threshold
    
    Reference:
        Nyström, M., & Holmqvist, K. (2010). An adaptive algorithm for fixation,
        saccade, and glissade detection in eyetracking data. Behavior research
        methods, 42(1), 188-204.
    """
    prev_thresh = initial_threshold + 10
    this_thresh = initial_threshold
    
    while abs(prev_thresh - this_thresh) >= min_iterative_diff:
        prev_thresh = this_thresh
        
        # Update threshold using methods described by Nyström & Holmqvist
        not_peak_pts = x[x < this_thresh]
        avg = np.nanmedian(not_peak_pts)
        sigma = np.subtract(*np.nanpercentile(not_peak_pts, [75, 25])) / 2  # IQR/2
        
        this_thresh = avg + 6 * sigma
    
    return this_thresh


def _detect_parabolic_events(x: np.ndarray,
                             time: np.ndarray,
                             min_event_duration: float,
                             max_event_duration: float,
                             initial_thresh: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Detect the onset and offset of events characterized by a parabolic
    increase/decrease in value (e.g., saccades from velocity).
    
    Args:
        x: 1D time-series data under analysis
        time: Timestamps (units must match min/max_event_duration)
        min_event_duration: Minimum time between event onset and offset
        max_event_duration: Maximum time between event onset and offset
        initial_thresh: Initial velocity threshold
    
    Returns:
        Tuple of (start_times, stop_times, idx_onset, idx_offset)
    """
    idx_onset = []
    idx_offset = []
    
    # Get initial estimate of event onset/offset
    idx_above_thresh = x >= initial_thresh
    idx_above_thresh = idx_above_thresh.astype(int)
    initial_idx_onset = np.where(np.diff(np.concatenate([[0], idx_above_thresh])) == 1)[0]
    initial_idx_offset = np.where(np.diff(np.concatenate([[0], idx_above_thresh])) == -1)[0]
    
    if len(initial_idx_onset) == 0 or len(initial_idx_offset) == 0:
        print('\tWarning: No events detected above threshold.')
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # Discard improper matches due to starting above thresh or ending above thresh
    if initial_idx_offset[0] < initial_idx_onset[0]:
        initial_idx_offset = initial_idx_offset[1:]
    if len(initial_idx_onset) > 0 and len(initial_idx_offset) > 0 and \
       initial_idx_onset[-1] > initial_idx_offset[-1]:
        initial_idx_onset = initial_idx_onset[:-1]
    
    if len(initial_idx_onset) == 0 or len(initial_idx_offset) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # Get exact onsets and offsets for each event
    idx_onset = []
    idx_offset = []
    
    for i in range(len(initial_idx_onset)):
        onset = _get_event_onset(x, initial_idx_onset[i], initial_thresh)
        offset = _get_event_offset(x, initial_idx_offset[i], initial_thresh)
        
        if not (np.isnan(onset) or np.isnan(offset)):
            event_duration = time[offset] - time[onset]
            if min_event_duration <= event_duration <= max_event_duration:
                idx_onset.append(onset)
                idx_offset.append(offset)
    
    idx_onset = np.array(idx_onset, dtype=int)
    idx_offset = np.array(idx_offset, dtype=int)
    
    if len(idx_onset) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # Map indices to on/off time and return event markers
    start_times = time[idx_onset]
    stop_times = time[idx_offset]
    
    return start_times, stop_times, idx_onset, idx_offset


def _get_event_onset(vel_amp: np.ndarray, start_idx: int, onset_thresh: float) -> int:
    """Find the onset of a parabolic event by searching for local minimum."""
    if start_idx <= 0:
        return np.nan
    
    # Move left until below threshold
    temp_i = start_idx
    while temp_i > 1 and vel_amp[temp_i] < onset_thresh:
        temp_i -= 1
    
    # Move left until at a minimum
    min_found = False
    while not min_found:
        if temp_i <= 1:
            return np.nan
        
        prev_val = vel_amp[temp_i - 1]
        this_val = vel_amp[temp_i]
        next_val = vel_amp[temp_i + 1]
        
        if prev_val >= this_val and this_val < next_val:
            return temp_i
        else:
            temp_i -= 1
    
    return np.nan


def _get_event_offset(vel_amp: np.ndarray, start_idx: int, offset_thresh: float) -> int:
    """Find the offset of a parabolic event by searching for local minimum."""
    if start_idx >= len(vel_amp) - 1:
        return np.nan
    
    # Move right until below threshold
    temp_i = start_idx
    while temp_i < len(vel_amp) - 2 and vel_amp[temp_i] >= offset_thresh:
        temp_i += 1
    
    # Move right until at a minimum
    min_found = False
    while not min_found:
        if temp_i >= len(vel_amp) - 2:
            return np.nan
        
        prev_val = vel_amp[temp_i - 1]
        this_val = vel_amp[temp_i]
        next_val = vel_amp[temp_i + 1]
        
        if prev_val >= this_val and this_val < next_val:
            return temp_i
        elif np.isnan(prev_val) or np.isnan(this_val):
            return np.nan
        else:
            temp_i += 1
    
    return np.nan


def _detect_stationary_events(vel_mag: np.ndarray,
                              time: np.ndarray,
                              min_event_duration: float,
                              max_event_duration: float,
                              vel_thresh: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Detect stationary events (fixations) where velocity is below threshold.
    
    Args:
        vel_mag: Magnitude of velocity waveform
        time: Corresponding timestamps
        min_event_duration: Minimum duration of a valid event
        max_event_duration: Maximum duration of a valid event
        vel_thresh: Velocity threshold below which we consider it stationary
    
    Returns:
        Tuple of (start_times, stop_times, idx_start, idx_stop)
    """
    # Identify intervals below threshold
    idx_below_thresh = vel_mag <= vel_thresh
    idx_below_thresh = idx_below_thresh.astype(int)
    
    # Detect transitions
    idx_onset = np.where(np.diff(np.concatenate([[0], idx_below_thresh])) == 1)[0]
    idx_offset = np.where(np.diff(np.concatenate([[0], idx_below_thresh])) == -1)[0]
    
    if len(idx_onset) == 0 or len(idx_offset) == 0:
        print('\tWarning: No stationary events detected below threshold.')
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # Ensure pairs of onsets and offsets match properly
    if idx_offset[0] < idx_onset[0]:
        idx_offset = idx_offset[1:]
    if len(idx_onset) > 0 and len(idx_offset) > 0 and idx_onset[-1] > idx_offset[-1]:
        idx_onset = idx_onset[:-1]
    
    if len(idx_onset) == 0 or len(idx_offset) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # For each event, refine onset and offset
    idx_start = []
    idx_stop = []
    
    for i in range(len(idx_onset)):
        onset = _get_fixation_onset(vel_mag, idx_onset[i], vel_thresh)
        offset = _get_fixation_offset(vel_mag, idx_offset[i], vel_thresh)
        
        if not (np.isnan(onset) or np.isnan(offset)):
            event_dur = time[offset] - time[onset]
            if min_event_duration <= event_dur <= max_event_duration:
                idx_start.append(onset)
                idx_stop.append(offset)
    
    idx_start = np.array(idx_start, dtype=int)
    idx_stop = np.array(idx_stop, dtype=int)
    
    if len(idx_start) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    
    # Map indices to on/off time and return event markers
    start_times = time[idx_start]
    stop_times = time[idx_stop]
    
    return start_times, stop_times, idx_start, idx_stop


def _get_fixation_onset(vel_amp: np.ndarray, start_idx: int, fixation_thresh: float) -> int:
    """Find the onset of a fixation event by searching for local minimum."""
    if start_idx <= 0:
        return np.nan
    
    # Move left until above threshold
    temp_i = start_idx
    while temp_i > 1 and vel_amp[temp_i] < fixation_thresh:
        temp_i -= 1
    
    # Move right to find minimum below threshold
    temp_i = temp_i + 1
    min_found = False
    
    while not min_found:
        if temp_i <= 1 or temp_i >= len(vel_amp) - 2:
            return np.nan
        
        prev_val = vel_amp[temp_i - 1]
        this_val = vel_amp[temp_i]
        next_val = vel_amp[temp_i + 1]
        
        if prev_val >= this_val and this_val <= next_val:
            return temp_i
        else:
            temp_i += 1
    
    return np.nan


def _get_fixation_offset(vel_amp: np.ndarray, start_idx: int, fixation_thresh: float) -> int:
    """Find the offset of a fixation event by searching for local minimum."""
    if start_idx >= len(vel_amp) - 1:
        return np.nan
    
    # Move right until out of below-threshold region
    temp_i = start_idx
    while temp_i < len(vel_amp) - 2 and vel_amp[temp_i] < fixation_thresh:
        temp_i += 1
    
    # Move left to find minimum below threshold
    temp_i = temp_i - 1
    min_found = False
    
    while not min_found:
        if temp_i <= 1 or temp_i >= len(vel_amp) - 2:
            return np.nan
        
        prev_val = vel_amp[temp_i - 1]
        this_val = vel_amp[temp_i]
        next_val = vel_amp[temp_i + 1]
        
        if prev_val >= this_val and this_val <= next_val and this_val < fixation_thresh:
            return temp_i
        else:
            temp_i -= 1
    
    return np.nan
