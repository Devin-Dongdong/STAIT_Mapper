"""Example_Process.py

Demonstrate processing of gaze data using the Python `process` module and
event detection with the `detect` module. Loads gaze (vr_gaze_main) from
Strike level01, resamples, computes azimuth/elevation, computes velocity,
detects saccades and fixations, and visualizes with event boxes.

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
from matplotlib.patches import Rectangle, Patch

# Import TimeSeries and local modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ClassDefinitions'))
from TimeSeries import TimeSeries
from GazeOriginSeries import GazeOriginSeries
import process
import detect


def plot_event_boxes(ax, start_times, stop_times, color='red', alpha=0.25):
    y_limits = ax.get_ylim()
    for start, stop in zip(start_times, stop_times):
        width = stop - start
        rect = Rectangle((start, y_limits[0]), width, y_limits[1] - y_limits[0],
                         facecolor=color, edgecolor=color, alpha=alpha)
        ax.add_patch(rect)


def main():
    # Data path (update if needed)
    path_gaze = r'C:\Software\stait-exampledata\Strike\level01\HWT02\vr_gaze_main'

    # Load
    print('Loading gaze TimeSeries...')
    #gaze = TimeSeries.read_stait(path_gaze)
    gaze = GazeOriginSeries.read_stait(path_gaze)

    # Slice a compact window for faster demo (30s), then resample
    tscale = gaze.Metadata.get('Timescaler', 1000.0)
    start_sec = 400.0
    duration_sec = 30.0
    start_t = start_sec * tscale
    stop_t = (start_sec + duration_sec) * tscale
    data_min = float(gaze.Data['time'].min())
    data_max = float(gaze.Data['time'].max())
    start_t = max(start_t, data_min)
    stop_t = min(stop_t, data_max)
    if stop_t <= start_t:
        stop_t = min(start_t + duration_sec * tscale, data_max)
        start_t = max(stop_t - duration_sec * tscale, data_min)
    print(f'Slicing to {start_t/tscale:.1f}-{stop_t/tscale:.1f}s')
    gaze = gaze.slice_time(start_t, stop_t)

    print('Resampling to 200 Hz...')
    gaze = process.resample(gaze, 200)

    # Processing: azimuth/elevation, median filter, derivative
    print('Computing azimuth/elevation and velocity...')
    gaze = process.add_azieli(gaze)
    #print(gaze.DataAttributes)
    gaze = process.unwrap_angles(gaze, columns=['azimuth', 'elevation'])
    gaze_sm = process.median_filt(gaze, 101, columns=['azimuth', 'elevation'])
    gaze_vel = process.derivative(gaze_sm, columns=['azimuth', 'elevation'])

    if False:
        # DEBUG: Check epoch for valid data (e.g. missing samples) before detecting events
        fig1, axes1 = plt.subplots(2, 1, sharex=True, figsize=(12, 8))
        fig1.suptitle('Gaze Data Raw', fontsize=14)
        axes1[0].plot(gaze.Data['time'], gaze.Data['azimuth'], 'g-', label='Azimuth')
        axes1[0].set_ylabel('Angle (deg)'),  axes1[0].legend(loc='upper right')
        axes1[1].plot(gaze.Data['time'], gaze.Data['elevation'], 'b-', label='Elevation')
        axes1[1].set_ylabel('Angle (deg)'),  axes1[1].legend(loc='upper right')
        plt.show()

    # Detect events
    print('Detecting saccades and fixations...')
    gaze = GazeOriginSeries(Data=gaze.Data, Metadata=gaze.Metadata,
                            IsAnomalous=gaze.IsAnomalous,
                            IsMissing=gaze.IsMissing,
                            DataAttributes=gaze.DataAttributes,
                            History=gaze.History)
    saccades = detect.gaze_saccade(gaze, max_duration=100, threshold=50, median_filt_order=101)
    fixations = detect.gaze_fixation(gaze, min_duration=20, max_duration=300, threshold=50, median_filt_order=101)
    print(f'Detected {len(saccades)} saccades and {len(fixations)} fixations.')


    # Prep times for plotting
    time_gaze = gaze_sm.Data['time'].to_numpy(dtype=float) / tscale
    time_vel = gaze_vel.Data['time'].to_numpy(dtype=float) / tscale
    s_start = (saccades['start_time'].to_numpy(dtype=float) / tscale) if len(saccades) else np.array([])
    s_stop = (saccades['stop_time'].to_numpy(dtype=float) / tscale) if len(saccades) else np.array([])
    f_start = (fixations['start_time'].to_numpy(dtype=float) / tscale) if len(fixations) else np.array([])
    f_stop = (fixations['stop_time'].to_numpy(dtype=float) / tscale) if len(fixations) else np.array([])

    # Plot 1: Angles + velocity with saccade lines
    fig1, axes1 = plt.subplots(2, 1, sharex=True, figsize=(12, 8))
    fig1.suptitle('Processing Demo: Angles and Velocity', fontsize=14)
    axes1[0].plot(time_gaze, gaze_sm.Data['azimuth'], 'k-', label='Azimuth')
    axes1[0].plot(time_gaze, gaze_sm.Data['elevation'], 'r-', label='Elevation')
    for st in s_start:
        axes1[0].axvline(st, color='blue', alpha=0.4, linewidth=0.8)
    axes1[0].set_ylabel('Angle (deg)')
    axes1[0].set_ylim([-270, 270])
    axes1[0].grid(True, alpha=0.3)
    axes1[0].legend(loc='upper right')

    axes1[1].plot(time_vel, gaze_vel.Data['azimuth'], 'k-', label='Azimuth vel')
    axes1[1].plot(time_vel, gaze_vel.Data['elevation'], 'r-', label='Elevation vel')
    for st in s_start:
        axes1[1].axvline(st, color='blue', alpha=0.4, linewidth=0.8)
    axes1[1].set_ylabel('Rotational Velocity (deg/s)')
    axes1[1].set_xlabel('Time (s)')
    axes1[1].set_ylim([-1000, 1000])
    axes1[1].grid(True, alpha=0.3)
    axes1[1].legend(loc='upper right')

    plt.tight_layout()

    # Plot 2: Event boxes for saccades (red) and fixations (green)
    fig2, axes2 = plt.subplots(2, 1, sharex=True, figsize=(12, 8))
    fig2.suptitle('Detected Saccades and Fixations', fontsize=14)
    axes2[0].plot(time_gaze, gaze_sm.Data['azimuth'], 'k-', label='Azimuth')
    axes2[0].plot(time_gaze, gaze_sm.Data['elevation'], 'r-', label='Elevation')
    plot_event_boxes(axes2[0], s_start, s_stop, color='red', alpha=0.2)
    plot_event_boxes(axes2[0], f_start, f_stop, color='green', alpha=0.15)
    axes2[0].set_ylabel('Angle (deg)')
    axes2[0].set_ylim([-270, 270])
    axes2[0].grid(True, alpha=0.3)
    axes2[0].legend(handles=[
        plt.Line2D([0], [0], color='k', label='Azimuth'),
        plt.Line2D([0], [0], color='r', label='Elevation'),
        Patch(facecolor='red', alpha=0.3, label='Saccades'),
        Patch(facecolor='green', alpha=0.3, label='Fixations')
    ], loc='upper right')

    axes2[1].plot(time_vel, gaze_vel.Data['azimuth'], 'k-', label='Azimuth vel')
    axes2[1].plot(time_vel, gaze_vel.Data['elevation'], 'r-', label='Elevation vel')
    plot_event_boxes(axes2[1], s_start, s_stop, color='red', alpha=0.2)
    plot_event_boxes(axes2[1], f_start, f_stop, color='green', alpha=0.15)
    axes2[1].set_ylabel('Rotational Velocity (deg/s)')
    axes2[1].set_xlabel('Time (s)')
    axes2[1].set_ylim([-1000, 1000])
    axes2[1].grid(True, alpha=0.3)
    axes2[1].legend(loc='upper right')

    plt.tight_layout()
    print(f"Saccades detected: {len(saccades)} | Fixations detected: {len(fixations)}")
    plt.show()


if __name__ == '__main__':
    main()
