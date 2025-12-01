"""Example_ReadData.py

Python port of MATLAB Example_ReadData.m demonstrating how to load
STAIT data using TimeSeries, TrackerSeries, and GazeOriginSeries.

Note: update the paths below to point to example .pqt/.json pairs on disk.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
# Add ClassDefinitions to path for imports
import sys
sys.path.insert(0, r'C:\Software\stait-core\Analysis\Python\ClassDefinitions')


from TimeSeries import TimeSeries
from TrackerSeries import TrackerSeries
from GazeOriginSeries import GazeOriginSeries

def main():
    # Update these to point at your local STAIT .pqt/.json files (without extension)
    path_root = r'C:\Software\stait-exampledata\Strike\level01\HWT02'
    path_head = path_root + r'\vr_head'
    path_controller_right = path_root + r'\vr_controller_right'
    path_gaze = path_root + r'\vr_gaze_main'
    path_imu  = path_root + r'\imu_local_head'

    # Load tracker series
    head_tracker = TrackerSeries.read_stait(path_head)
    head_tracker.check_standard()
    controller_right = TrackerSeries.read_stait(path_controller_right)
    controller_right.check_standard()
    print('Loaded TrackerSeries head with columns:', list(head_tracker.Data.columns))
    print()

    # Load gaze series
    gaze = GazeOriginSeries.read_stait(path_gaze)
    gaze.check_standard()
    print('Loaded GazeOriginSeries with columns:', list(gaze.Data.columns))
    print()

    # Load generic timeseries
    head_imu = TimeSeries.read_stait(path_imu)
    print('Loaded TimeSeries IMU with columns:', list(head_imu.Data.columns))
    #print(type(head_imu))

if __name__ == '__main__':
    main()
