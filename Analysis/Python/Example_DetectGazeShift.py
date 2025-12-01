"""Example_DetectGazeShift.py

This example demonstrates how to use the detect module to detect saccade 
and fixation events from gaze data. The script loads gaze data, applies
processing (resampling, median filtering), detects events, and visualizes
the results.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""

import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

# Add ClassDefinitions to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ClassDefinitions'))

from GazeOriginSeries import GazeOriginSeries
import process
import detect


def plot_event_boxes(ax, start_times, stop_times, color='red', alpha=0.3):
    """
    Plot transparent boxes indicating the beginning and end of events.
    
    Args:
        ax: matplotlib axis object
        start_times: array of event start times
        stop_times: array of event stop times
        color: color for the boxes
        alpha: transparency level (0-1)
    """
    y_limits = ax.get_ylim()
    
    for start, stop in zip(start_times, stop_times):
        width = stop - start
        height = y_limits[1] - y_limits[0]
        rect = Rectangle((start, y_limits[0]), width, height,
                        facecolor=color, edgecolor=color, alpha=alpha)
        ax.add_patch(rect)


def main():
    # Set path to example data
    path_gaze = r'C:\Software\stait-exampledata\Strike\level01\HWT02\vr_gaze_main'
    
    print("Loading gaze data...")
    # Load gaze data as a GazeOriginSeries object
    gaze = GazeOriginSeries.read_stait(path_gaze)
    
    # Configure a 30-second analysis window to reduce memory and runtime
    time_scaler = gaze.Metadata.get('Timescaler', 1000.0)
    START_SEC = 400.0
    DURATION_SEC = 30.0
    start_t = START_SEC * time_scaler
    stop_t = (START_SEC + DURATION_SEC) * time_scaler
    
    # Ensure requested window falls within data bounds
    data_min = float(gaze.Data['time'].min())
    data_max = float(gaze.Data['time'].max())
    if start_t < data_min:
        start_t = data_min
        stop_t = min(start_t + DURATION_SEC * time_scaler, data_max)
    if stop_t > data_max:
        stop_t = data_max
        start_t = max(stop_t - DURATION_SEC * time_scaler, data_min)
    
    # Slice first, then resample to avoid processing entire recording
    print(f"Slicing data to 30s window: {start_t/time_scaler:.1f}-{stop_t/time_scaler:.1f} seconds")
    gaze = gaze.slice_time(start_t, stop_t)
    
    # Resample to 200 Hz after slicing
    print("Resampling 30s window to 200 Hz...")
    # Original sample rate estimate (if needed for logging)
    try:
        orig_fs = 1.0 / np.median(np.diff(gaze.Data['time'].values) / time_scaler)
        print(f"Estimated original sample rate in window: ~{orig_fs:.1f} Hz")
    except Exception:
        pass
    gaze = process.resample(gaze, 200)
    
    # Detect Gaze Events
    print("\nDetecting saccades...")
    gaze = GazeOriginSeries(Data=gaze.Data, Metadata=gaze.Metadata,
                            IsAnomalous=gaze.IsAnomalous,
                            IsMissing=gaze.IsMissing,
                            DataAttributes=gaze.DataAttributes,
                            History=gaze.History)
    
    # Set detection parameters
    min_duration = 20       # use default min duration (20 ms)
    max_duration = 100      # ms
    min_velocity = 50       # deg/s
    max_velocity = 700      # deg/s
    threshold = 50          # deg/s
    median_filt_order = 101 # samples
    sg_filt_length = None   # do not use Savitzky-Golay filter
    
    # detect.gaze_saccade identifies gaze shifts in the eye-tracking data
    saccade_events = detect.gaze_saccade(
        gaze, 
        min_duration=min_duration,
        max_duration=max_duration,
        min_velocity=min_velocity,
        max_velocity=max_velocity,
        threshold=threshold,
        median_filt_order=median_filt_order,
        sg_filt_length=sg_filt_length
    )
    print(f"Detected {len(saccade_events)} saccades")
    
    # Detect fixations
    print("Detecting fixations...")
    fixation_events = detect.gaze_fixation(
        gaze,
        min_duration=20,  # ms
        max_duration=300,  # ms
        threshold=50,  # deg/s
        median_filt_order=median_filt_order,
        sg_filt_length=sg_filt_length
    )
    
    print(f"Detected {len(fixation_events)} fixations")
    
    # Process Gaze for Visualization
    # Apply azimuth/elevation and median filtering
    print("\nProcessing gaze data for visualization...")
    gaze = process.add_azieli(gaze)
    gaze = process.median_filt(gaze, median_filt_order, columns=['azimuth', 'elevation'])
    
    # Compute derivative (velocity)
    gaze_velocity = process.derivative(gaze, columns=['azimuth', 'elevation'])
    
    # Convert times to seconds for plotting
    time_gaze = gaze.Data['time'].values / time_scaler
    time_vel = gaze_velocity.Data['time'].values / time_scaler
    saccade_start_times = saccade_events['start_time'].values / time_scaler
    saccade_stop_times = saccade_events['stop_time'].values / time_scaler
    fixation_start_times = fixation_events['start_time'].values / time_scaler
    fixation_stop_times = fixation_events['stop_time'].values / time_scaler
    
    # Visualize
    print("\nCreating visualizations...")
    
    # Figure 1: Gaze angles with saccade markers
    fig1, axes1 = plt.subplots(2, 1, sharex=True, figsize=(12, 8))
    fig1.suptitle('Gaze Shift Detection: Angles and Velocity', fontsize=14)
    
    # Top plot: Azimuth and Elevation angles
    axes1[0].plot(time_gaze, gaze.Data['azimuth'].values, 'k-', 
                 label='Azimuth', linewidth=1)
    axes1[0].plot(time_gaze, gaze.Data['elevation'].values, 'r-', 
                 label='Elevation', linewidth=1)
    
    # Mark saccade onsets
    for start_t in saccade_start_times:
        axes1[0].axvline(start_t, color='blue', alpha=0.5, linewidth=0.8)
    
    axes1[0].set_ylabel('Angle (deg)')
    axes1[0].legend(loc='upper right')
    axes1[0].set_ylim([-180, 180])
    axes1[0].set_yticks(np.arange(-180, 181, 60))
    axes1[0].grid(True, alpha=0.3)
    
    # Bottom plot: Rotational velocity
    axes1[1].plot(time_vel, gaze_velocity.Data['azimuth'].values, 'k-', 
                 label='Azimuth velocity', linewidth=1)
    axes1[1].plot(time_vel, gaze_velocity.Data['elevation'].values, 'r-', 
                 label='Elevation velocity', linewidth=1)
    
    # Mark saccade onsets
    for start_t in saccade_start_times:
        axes1[1].axvline(start_t, color='blue', alpha=0.5, linewidth=0.8)
    
    axes1[1].set_ylabel('Rotational Velocity (deg/s)')
    axes1[1].set_xlabel('Time (s)')
    axes1[1].set_ylim([-1000, 1000])
    axes1[1].set_yticks(np.arange(-1000, 1001, 250))
    axes1[1].grid(True, alpha=0.3)
    axes1[1].legend(loc='upper right')
    
    plt.tight_layout()
    
    # Figure 2: Gaze angles with event boxes (saccades and fixations)
    fig2, axes2 = plt.subplots(2, 1, sharex=True, figsize=(12, 8))
    fig2.suptitle('Detected Saccades and Fixations', fontsize=14)
    
    # Top plot: Angles with event boxes
    axes2[0].plot(time_gaze, gaze.Data['azimuth'].values, 'k-', 
                 label='Azimuth', linewidth=1)
    axes2[0].plot(time_gaze, gaze.Data['elevation'].values, 'r-', 
                 label='Elevation', linewidth=1)
    
    # Plot saccade event boxes (red)
    plot_event_boxes(axes2[0], saccade_start_times, saccade_stop_times, 
                    color='red', alpha=0.2)
    
    # Plot fixation event boxes (green)
    plot_event_boxes(axes2[0], fixation_start_times, fixation_stop_times, 
                    color='green', alpha=0.15)
    
    axes2[0].set_ylabel('Angle (deg)')
    axes2[0].set_ylim([-180, 180])
    axes2[0].set_yticks(np.arange(-180, 181, 60))
    axes2[0].grid(True, alpha=0.3)
    
    # Create custom legend
    from matplotlib.patches import Patch
    legend_elements = [
        plt.Line2D([0], [0], color='k', linewidth=1, label='Azimuth'),
        plt.Line2D([0], [0], color='r', linewidth=1, label='Elevation'),
        Patch(facecolor='red', alpha=0.3, label='Saccades'),
        Patch(facecolor='green', alpha=0.3, label='Fixations')
    ]
    axes2[0].legend(handles=legend_elements, loc='upper right')
    
    # Bottom plot: Velocity with event boxes
    axes2[1].plot(time_vel, gaze_velocity.Data['azimuth'].values, 'k-', 
                 label='Azimuth velocity', linewidth=1)
    axes2[1].plot(time_vel, gaze_velocity.Data['elevation'].values, 'r-', 
                 label='Elevation velocity', linewidth=1)
    
    # Plot saccade event boxes (red)
    plot_event_boxes(axes2[1], saccade_start_times, saccade_stop_times, 
                    color='red', alpha=0.2)
    
    # Plot fixation event boxes (green)
    plot_event_boxes(axes2[1], fixation_start_times, fixation_stop_times, 
                    color='green', alpha=0.15)
    
    axes2[1].set_ylabel('Rotational Velocity (deg/s)')
    axes2[1].set_xlabel('Time (s)')
    axes2[1].set_ylim([-1000, 1000])
    axes2[1].set_yticks(np.arange(-1000, 1001, 250))
    axes2[1].grid(True, alpha=0.3)
    axes2[1].legend(loc='upper right')
    
    plt.tight_layout()
    
    # Print summary statistics
    print("\n" + "="*60)
    print("SUMMARY STATISTICS")
    print("="*60)
    print(f"\nSaccades ({len(saccade_events)} detected):")
    if len(saccade_events) > 0:
        print(f"  Duration (ms):    mean={saccade_events['duration_ms'].mean():.1f}, "
              f"std={saccade_events['duration_ms'].std():.1f}")
        print(f"  Length (deg):     mean={saccade_events['length_deg'].mean():.1f}, "
              f"std={saccade_events['length_deg'].std():.1f}")
        print(f"  Max velocity:     mean={saccade_events['max_velocity'].mean():.1f}, "
              f"std={saccade_events['max_velocity'].std():.1f} deg/s")
        print(f"  Mean velocity:    mean={saccade_events['mean_velocity'].mean():.1f}, "
              f"std={saccade_events['mean_velocity'].std():.1f} deg/s")
    
    print(f"\nFixations ({len(fixation_events)} detected):")
    if len(fixation_events) > 0:
        durations = fixation_events['stop_time'] - fixation_events['start_time']
        print(f"  Duration (ms):    mean={durations.mean():.1f}, std={durations.std():.1f}")
    
    print("\n" + "="*60)
    print("Displaying plots...")
    plt.show()


if __name__ == '__main__':
    main()
