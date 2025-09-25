"""
hololens2.py
Functions that can be used to help wrangle data from raw to level00 and from
level00 to level01. These functions are specific to HL2 data exported using
HoloLensCaptureExporter.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004

Contributors: Mike Nonte
"""

# %%
import stait.wrangling.general as swg
import pandas as pd
import numpy as np
import os
import glob
from datetime import datetime as dt

# %% HoloLens 2 Wrangling Functions
def metadata_hololens():
    metadata = swg.metadata_empty()
    metadata['Device Name'] = 'HoloLens 2'
    metadata['Device Manufacturer'] = 'Microsoft'
    metadata['Timestamp Source'] = 'Device'
    metadata['Data Recording Software'] = 'HoloLensCaptureExporter'

    return metadata


def wrangle_video_timing(file_path, metadata, time_scaler):
    df = pd.read_csv(file_path, delimiter='\t',
                     names=['frame_number', 'time'])

    # https://github.com/microsoft/psi/tree/master/Sources/MixedReality/HoloLensCapture/HoloLensCaptureExporter#timestamps
    df['time'] *= (100e-9 * time_scaler)  # HL2 time increments are 100ns

    df = df[['time', 'frame_number']]

    # Create data_attributes dict
    data_attributes = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                      'frame_number': {'Units': 'frame', 'Manifold': 'linear', 'Domain': list((0, np.inf))}}

    # Add metadata as attrs
    df.attrs = metadata
    df.attrs['Timescaler'] = time_scaler
    df.attrs['DataAttributes'] = data_attributes

    dt = np.diff(df['time'] / time_scaler)
    dt = dt[dt > 0]
    if len(dt) > 0:
        df.attrs['RawSampleRate'] = np.median(1 / dt)
    else:
        df.attrs['RawSampleRate'] = np.nan

    df = swg.check_level00(df)

    return df


def wrangle_pose(file_path, metadata, time_scaler):
    # https://github.com/microsoft/psi/tree/master/Sources/MixedReality/HoloLensCapture/HoloLensCaptureExporter#Head
    # https://github.com/microsoft/psi/tree/master/Sources/MixedReality/HoloLensCapture/HoloLensCaptureExporter#camera-pose
    # https://github.com/microsoft/psi/wiki/Mixed-Reality-Overview#CoordinateSystems

    names = ['time', 'left_x', 'up_x', 'forward_x', 'location_x',
             'left_y', 'up_y', 'forward_y', 'location_y',
             'left_z', 'up_z', 'forward_z', 'location_z',
             'm13', 'm14', 'm15', 'm16']

    df = pd.read_csv(file_path, delimiter='\t', names=names)
    df = df.drop(['m13', 'm14', 'm15', 'm16'], axis='columns')

    df['time'] *= (100e-9 * time_scaler)  # HL2 time increments are 100ns

    # Set column order
    df = df[['time', 'location_x', 'location_y', 'location_z',
             'forward_x', 'forward_y', 'forward_z',
             'left_x', 'left_y', 'left_z',
             'up_x', 'up_y', 'up_z']]

    # Convert location units from m to cm
    df['location_x'] *= 100
    df['location_y'] *= 100
    df['location_z'] *= 100

    # Create DataAttributes dict
    DataAttributes = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}}
    for key in ['location_x', 'location_y', 'location_z']:
        DataAttributes[key] = {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}
    for key in ['forward_x', 'forward_y', 'forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z']:
        DataAttributes[key] = {'Units': '', 'Manifold': 'linear', 'Domain': list((-1, 1))}

    # Add metadata as attrs
    df.attrs = metadata
    df.attrs['Timescaler'] = time_scaler
    df.attrs['DataAttributes'] = DataAttributes

    dt = np.diff(df['time'] / time_scaler)
    dt = dt[dt > 0]
    if len(dt) > 0:
        df.attrs['RawSampleRate'] = np.median(1 / dt)
    else:
        df.attrs['RawSampleRate'] = np.nan

    df = swg.check_level00(df)

    return df


def wrangle_eyes(file_path, metadata, time_scaler):
    names = ['time', 'location_x', 'location_y', 'location_z',
             'direction_x', 'direction_y', 'direction_z']
    df = pd.read_csv(file_path, delimiter='\t', names=names)

    df['time'] *= (100e-9 * time_scaler)  # HL2 time increments are 100ns

    # Set column order
    df = df[['time', 'location_x', 'location_y', 'location_z',
             'direction_x', 'direction_y', 'direction_z']]

    # Convert location units from m to cm
    df['location_x'] *= 100
    df['location_y'] *= 100
    df['location_z'] *= 100

    # Create DataAttributes dict
    DataAttributes = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}}
    for key in ['location_x', 'location_y', 'location_z']:
        DataAttributes[key] = {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}
    for key in ['direction_x', 'direction_y', 'direction_z']:
        DataAttributes[key] = {'Units': '', 'Manifold': 'linear', 'Domain': list((-1, 1))}

    # Add metadata as attrs
    df.attrs = metadata
    df.attrs['Timescaler'] = time_scaler
    df.attrs['DataAttributes'] = DataAttributes

    dt = np.diff(df['time'] / time_scaler)
    dt = dt[dt > 0]
    if len(dt) > 0:
        df.attrs['RawSampleRate'] = np.median(1 / dt)
    else:
        df.attrs['RawSampleRate'] = np.nan

    df = swg.check_level00(df)

    return df


def wrangle_hand(file_path, metadata, time_scaler):
    # https://github.com/microsoft/psi/tree/master/Sources/MixedReality/HoloLensCapture/HoloLensCaptureExporter#hands
    names_joint = ['Palm', 'Wrist', 'ThumbMetacarpal', 'ThumbProximal',
                   'ThumbDistal', 'ThumbTip', 'IndexMetacarpal', 'IndexProximal',
                   'IndexIntermediate', 'IndexDistal', 'IndexTip',
                   'MiddleMetacarpal', 'MiddleProximal', 'MiddleIntermediate',
                   'MiddleDistal', 'MiddleTip', 'RingMetacarpal', 'RighProximal',
                   'RingIntermediate', 'RingDistal', 'RingTip', 'PinkyMetacarpal',
                   'PinkyProximal', 'PinkyIntermediate', 'PinkyDistal', 'PinkyTip']

    names_quat = ['forward_x', 'left_x', 'up_x', 'location_x',
                  'forward_y', 'left_y', 'up_y', 'location_y',
                  'forward_z', 'left_z', 'up_z', 'location_z',
                  'Scale01', 'Scale02', 'Scale03', 'Scale04']

    names = ['time', 'active']

    for joint in names_joint:
        for quat in names_quat:
            names.append(joint + '_' + quat)

    for joint in names_joint:
        names.append(joint + '_Valid')

    for joint in names_joint:
        names.append(joint + '_Tracked')

    df = pd.read_csv(file_path, delimiter='\t', names=names)

    df['time'] *= (100e-9 * time_scaler)  # HL2 time increments are 100ns

    # Drop scale columns
    df = df.drop(columns=[col for col in df.columns if 'Scale' in col])

    # Set column order
    names_order = ['time', 'active']
    names_fields = ['Valid', 'Tracked', 'location_x', 'location_y', 'location_z',
                    'forward_x', 'forward_y', 'forward_z',
                    'left_x', 'left_y', 'left_z',
                    'up_x', 'up_y', 'up_z']
    for joint in names_joint:
        for field in names_fields:
            names_order.append(joint + '_' + field)

    df = df[names_order]

    # Convert location units from m to cm
    for joint in names_joint:
        for key in ['location_x', 'location_y', 'location_z']:
            df[joint + '_' + key] *= 100

    # Create DataAttributes
    DataAttributes = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                      'active': {'Units': 'boolean', 'Manifold': 'binary', 'Domain': list((0, 1))}}

    for joint in names_joint:
        for key in ['Valid', 'Tracked']:
            DataAttributes[joint + '_' + key] = {'Units': 'boolean', 'Manifold': 'binary', 'Domain': list((0, 1))}
        for key in ['location_x', 'location_y', 'location_z']:
            DataAttributes[joint + '_' + key] = {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}
        for key in ['forward_x', 'forward_y', 'forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z']:
            DataAttributes[joint + '_' + key] = {'Units': '', 'Manifold': 'linear', 'Domain': list((-1, 1))}

    # Add metadata as attrs
    df.attrs = metadata
    df.attrs['Timescaler'] = time_scaler
    df.attrs['DataAttributes'] = DataAttributes

    dt = np.diff(df['time'] / time_scaler)
    dt = dt[dt > 0]
    if len(dt) > 0:
        df.attrs['RawSampleRate'] = np.median(1 / dt)
    else:
        df.attrs['RawSampleRate'] = np.nan

    df = swg.check_level00(df)

    return df


def wrangle_export(dir_export, metadata, time_scaler):
    df = dict()

    # Load Head Data
    fpath_head = os.path.join(dir_export, 'Head/Head.txt')
    if os.path.exists(fpath_head):
        df['head'] = wrangle_pose(fpath_head, metadata, time_scaler)

    # Load Gaze Data
    fpath_gaze = os.path.join(dir_export, 'Eyes/Eyes.txt')
    if os.path.exists(fpath_gaze):
        df['gaze'] = wrangle_eyes(fpath_gaze, metadata, time_scaler)

    # Load Left Hand Data
    fpath_hands_left = os.path.join(dir_export, 'Hands/Left.txt')
    if os.path.exists(fpath_hands_left):
        df['hands_left'] = wrangle_hand(fpath_hands_left, metadata, time_scaler)

    # Load Right Hand Data
    fpath_hands_right = os.path.join(dir_export, 'Hands/Left.txt')
    if os.path.exists(fpath_hands_right):
        df['hands_right'] = wrangle_hand(fpath_hands_right, metadata, time_scaler)

    # Load Video Timing
    fpath_video_timing = os.path.join(dir_export, 'Video/Timing.txt')
    if os.path.exists(fpath_video_timing):
        df['video_timing'] = wrangle_video_timing(fpath_video_timing, metadata, time_scaler)

    # Load Video Pose
    fpath_video_pose = os.path.join(dir_export, 'Video/Pose.txt')
    if os.path.exists(fpath_video_pose):
        df['video_pose'] = wrangle_pose(fpath_video_pose, metadata, time_scaler)

    return df


def wrangle_dyad(dir_dyad, metadata, time_scaler):
    # Get names of each participant directory
    list_sub = next(os.walk(dir_dyad))[1]

    # Create a new dict to store data for this dyad
    df_level00 = dict()

    for sub in list_sub:
        # Set path to this subject
        dir_sub = os.path.join(dir_dyad, sub, 'export')

        # Copy and update metadata
        sub_metadata = metadata.copy()
        sub_metadata['Subject'] = sub

        # Wrangle all timeseries data in the export directory
        df_level00[sub] = wrangle_export(dir_sub, sub_metadata, time_scaler)

    # Determine earliest time stamp - use as time epoch
    min_times = [np.min(df_level00[sub][chan]['time']) for sub in df_level00.keys() for chan in df_level00[sub].keys()]
    time_epoch = np.nanmin(min_times)

    # Subtract time epoch from all timestamps to create experiment time, save data
    for sub in df_level00.keys():
        for chan in df_level00[sub].keys():
            df_level00[sub][chan]['time'] -= time_epoch

            # https://github.com/microsoft/psi/tree/master/Sources/MixedReality/HoloLensCapture/HoloLensCaptureExporter#timestamps
            # HoloLens time is relative to 0:00:00 (midnight), January 1, 0001 (C.E.)
            # 62135579038 is the number of seconds from that time to Jan 1 1970
            unix_epoch = time_epoch / time_scaler - 62135579038
            df_level00[sub][chan].attrs['Time Epoch'] = dt.utcfromtimestamp(unix_epoch).isoformat()

    return df_level00


def level00_to_level01_dyad(dir_dyad, resample_rate, time_scaler):
    # Get names of each participant directory
    list_sub = next(os.walk(dir_dyad))[1]

    # Load all data for both subjects of the dyad
    df_level00 = dict()

    for sub in list_sub:
        # root for this subject on this run
        dir_sub = os.path.join(dir_dyad, sub)

        # Create dict for this subject to store all timeseries df
        df_level00[sub] = dict()

        # Get timeseries names
        list_ts = glob.glob(pathname='*.pqt', root_dir=dir_sub)
        list_ts = [os.path.splitext(ts)[0] for ts in list_ts]

        # Load each ts into dict
        for ts in list_ts:
            # Check if ts is empty before adding to dict
            ts_new = swg.read_stait(os.path.join(dir_sub, ts))
            if len(ts_new) > 0:
                df_level00[sub][ts] = ts_new

    # Create level01 timestamps
    # Find last timestamp - use this as last timestamp in all timeseries
    max_times = [np.max(df_level00[sub][chan]['time']) for sub in df_level00.keys() for chan in df_level00[sub].keys()]
    time_stop = np.nanmax(max_times)
    time_start = 0.0

    # quantize time_stop to an integer multiple of the new sample rate
    time_stop = time_scaler * np.floor(resample_rate * (time_stop / time_scaler)) / resample_rate

    times_level01 = np.arange(time_start, time_stop, time_scaler / resample_rate)

    # Create level01 data
    df_level01 = dict()

    for sub in df_level00.keys():
        df_level01[sub] = dict()
        for ts in df_level00[sub].keys():
            df_00 = df_level00[sub][ts]
            if len(df_00) > 0:
                list_col = df_00.columns

                # Create new DataFrame for Level01 data, add level01 times - FIXME - test if it's more efficient to create and append to that instead of df
                df_01 = pd.DataFrame(data=np.zeros((len(times_level01), len(list_col)), dtype=float), columns=list_col)
                df_01['time'] = times_level01

                # Resample level00 data to resample_rate and store in level01
                list_resample = list_col.delete(list_col == 'time')
                for col in list_resample:
                    df_01[col] = np.interp(df_01['time'], df_00['time'], df_00[col], left=np.nan,
                                           right=np.nan)  # FIXME - check if np.interp can run on matrices - do all resampling at once

                # Check upsampled data against level00 data, identify time gaps, label missing data
                index_is_missing = swg.label_missing_data(df_00, df_01)
                colname_is_missing = ['is_missing_' + name for name in list_resample]
                df_is_missing = pd.DataFrame(data=np.zeros((df_01.shape[0], len(colname_is_missing)), dtype=bool),
                                             columns=colname_is_missing)

                df_01 = pd.concat([df_01, df_is_missing], axis=1)

                for i in range(len(list_resample)):
                    is_missing = np.append(index_is_missing, np.where(np.isnan(df_01[list_resample[i]]))[0])
                    df_01.loc[is_missing, colname_is_missing[i]] = True
                    df_01.loc[is_missing, list_resample[i]] = np.nan

                df_01.attrs = df_00.attrs

                df_level01[sub][ts] = df_01

    # Add frustrum
    for sub in df_level01.keys():
        list_ts = df_level01[sub].keys()
        if ('video_pose' in list_ts) and ('video_timing' in list_ts):
            df_frustrum = df_level01[sub]['video_pose']
            df_frustrum['frame_number'] = df_level01[sub]['video_timing']['frame_number']
            df_frustrum['is_missing_frame_number'] = df_level01[sub]['video_timing']['is_missing_frame_number']
            df_frustrum.attrs['DataAttributes']['frame_number'] = \
            df_level01[sub]['video_timing'].attrs['DataAttributes']['frame_number']
            df_level01[sub]['frustrum'] = df_frustrum

    return df_level01
