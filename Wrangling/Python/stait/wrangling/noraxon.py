"""
noraxon.py
Functions that can be used to help wrangle data from raw to level00 and from
level00 to level01. These functions are specific to Noraxon data exported 
using Noraxon data collection software.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
number W911QX21D0004

Contributors: Mike Nonte
"""

# %%
import stait.wrangling.general as swg
import pandas as pd
import numpy as np
from scipy import interpolate
import glob
import os
import re

# %%
def metadata_noraxon():
    metadata = swg.metadata_empty()
    metadata['Device Name'] = 'Noraxon Motion'
    metadata['Device Manufacturer'] = 'Noraxon'
    metadata['Timestamp Source'] = 'MR 3.8 Software'
    metadata['Data Recording Software'] = 'MR 3.8 Software'

    return metadata


def read_noraxon_csv(fpath):
    df = pd.read_csv(fpath, header=2)

    return df


# %% FIXME - This is specific to STRIKE - move to STRIKE-specific location
def get_servertime_noraxon(time_analog, signal_analog, time_digital, signal_digital, df_time_map):
    sync_analog = {'time': time_analog, 'sync': signal_analog}
    sync_digital = {'time': time_digital, 'sync': signal_digital}

    # Resample signals to the same rate
    resampleRate = 1e2
    time_digital = np.arange(round(resampleRate * sync_digital['time'].iloc[0]),
                             round(resampleRate * sync_digital['time'].iloc[-1])) / resampleRate
    data_digital = np.interp(time_digital, sync_digital['time'], sync_digital['sync'])

    time_analog = np.arange(round(resampleRate * sync_analog['time'].iloc[0]),
                            round(resampleRate * sync_analog['time'].iloc[-1])) / resampleRate
    f = interpolate.interp1d(sync_analog['time'], sync_analog['sync'], kind='previous')
    data_analog = f(time_analog)

    r = np.correlate(data_digital - np.mean(data_digital), data_analog - np.mean(data_analog), mode='full')

    lags = list(range(0, len(r)))
    lags = [x - r.size / 2 for x in lags]

    system_time = sync_analog['time'] + time_digital[0] - ((len(data_analog) - r.argmax()) / resampleRate)

    offset = np.median(df_time_map['server_time'] - df_time_map['system_timestamp'])
    # add offset and additional 450ms offset (wireless transmission time determined from testing against quest pro)
    server_time = system_time + offset + 0.45

    return server_time


# FIXME - remove addServerTime_Noraxon after integrating get_servertime_noraxon
def addServerTime_Noraxon(df_noraxon, df_xdf, df_time_map):
    # TODO - consider passing in the name of the xdf sync stream
    if 'SerialPort' in df_xdf.keys():
        sync_stream = 'SerialPort'
    elif 'arduino' in df_xdf.keys():
        sync_stream = 'arduino'
    else:
        raise Exception("Could not find sync stream in xdf")
    sync_digital = df_xdf[sync_stream]
    sync_analog = df_noraxon[['Time,s', 'Noraxon MyoMotion.Switch 2,On']]

    # Resample signals to the same rate
    resampleRate = 1e2
    time_digital = np.arange(round(resampleRate * sync_digital['time_stamps'].iloc[0]),
                             round(resampleRate * sync_digital['time_stamps'].iloc[-1])) / resampleRate
    data_digital = np.interp(time_digital, sync_digital['time_stamps'], sync_digital['Channel1'])

    time_analog = np.arange(round(resampleRate * sync_analog['Time,s'].iloc[0]),
                            round(resampleRate * sync_analog['Time,s'].iloc[-1])) / resampleRate
    f = interpolate.interp1d(df_noraxon[1], df_noraxon['Noraxon MyoMotion.Switch 2,On'], kind='previous')
    data_analog = f(time_analog)

    r = np.correlate(data_digital - np.mean(data_digital), data_analog - np.mean(data_analog), mode='full')

    lags = list(range(0, len(r)))
    lags = [x - r.size / 2 for x in lags]

    df_noraxon['system_time'] = df_noraxon['Time,s'] + time_digital[0] - (
                (len(data_analog) - r.argmax()) / resampleRate)

    offset = np.median(df_time_map['server_time'] - df_time_map['system_timestamp'])
    df_noraxon['server_time'] = df_noraxon['system_time'] + offset + 0.45

    df_noraxon.insert(0, 'time', df_noraxon['server_time'])

    return df_noraxon

def split_noraxon_ultium_full(df_raw):
    # %%
    df = df_raw.copy()
    time = df['time'].copy()

    # Clean up column names
    def rename_right_left(col_name):
        if 'left' in col_name:
            match = re.search(r"([^-]+) left", col_name)
            if match is not None:
                col_name = col_name.replace(match.group(1) + " left", "left " + match.group(1))
        elif 'right' in col_name:
            match = re.search(r"([^-]+) right", col_name)
            if match is not None:
                col_name = col_name.replace(match.group(1) + " right", "right " + match.group(1))

        return col_name

    df.rename(columns=lambda x: x.replace('LT','left'), inplace=True)
    df.rename(columns=lambda x: x.replace('RT','right'), inplace=True)
    df.rename(columns=str.lower, inplace=True)
    df.rename(columns=lambda x: x.replace('noraxon myomotion-',''), inplace=True)
    df.rename(columns=lambda x: x.replace(' (mg)', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' (mgauss)', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' (deg/s)', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' (deg)', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' (mm)', ''), inplace=True)
    df.columns = df.columns.map(rename_right_left)
    df.rename(columns=lambda x: x.replace(' ', '_'), inplace=True)

    # Correct naming mismatch
    df.rename(columns=lambda x: x.replace('pelvic_course', 'pelvis_course'), inplace=True)
    df.rename(columns=lambda x: x.replace('pelvic_pitch', 'pelvis_pitch'), inplace=True)
    df.rename(columns=lambda x: x.replace('pelvic_roll', 'pelvis_roll'), inplace=True)

    # %% Segments
    # Select Columns from the 'Segments' category
    df_segments = df.filter(regex='segments').copy()
    df.drop(columns=df_segments.columns, inplace=True)

    # Get the names of segments in this dataset (ex Head, Foot LT, etc.)
    col_segments = df_segments.columns
    list_segments = [re.search(r"-([^-]+)-", x).group(1) for x in col_segments]
    list_segments = list(set(list_segments))

    # Create a DataAttributes Dict for segment data
    attributes_segment = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'orientation_x': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_y': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_z': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_w': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'acceleration_x': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'acceleration_y': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'acceleration_z': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'gyroscope_x': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]},
                          'gyroscope_y': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]},
                          'gyroscope_z': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]},
                          'magnetometer_x': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-180, 180]},
                          'magnetometer_y': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-180, 180]},
                          'magnetometer_z': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]}
                          }

    # Split data for each segment into a separate dataframe - use dict to organize them by segment name
    dict_segments = dict()
    for segment in list_segments:
        # Split data for this segment and drop from df_segments
        dict_segments['imu_local_'+segment] = df_segments.filter(regex=segment).copy()
        df_segments.drop(columns=dict_segments['imu_local_'+segment].columns, inplace=True)

        # Clean up column names to standard imu column names
        dict_segments['imu_local_'+segment].rename(columns=lambda x: x.replace('segments-',''), inplace=True)
        dict_segments['imu_local_'+segment].rename(columns=lambda x: x.replace(segment + '-',''), inplace=True)
        dict_segments['imu_local_'+segment].rename(columns=lambda x: x.replace('-', '_'), inplace=True)
        dict_segments['imu_local_'+segment].rename(columns=str.lower, inplace=True)

        # Append time column
        dict_segments['imu_local_'+segment].insert(0, 'time', time)

        # Add DataAttributes to attrs (Metadata)
        dict_segments['imu_local_'+segment].attrs['DataAttributes'] = attributes_segment

    # %% Foot Contact
    df_foot_contact = df.filter(regex='contact').copy()
    df.drop(columns=df_foot_contact.columns, inplace=True)
    df_foot_contact.insert(0, 'time', time)

    attributes_foot_contact = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'left_contact': {'Units': np.nan, 'Manifold': 'boolean', 'Domain': [0, 1]},
                          'right_contact': {'Units': np.nan, 'Manifold': 'boolean', 'Domain': [0, 1]},
                          }
    df_foot_contact.attrs['DataAttributes'] = attributes_foot_contact

    # %% Trajectories
    df_trajectories = df.filter(regex='trajectories').copy()
    df.drop(columns=df_trajectories.columns, inplace=True)
    df_trajectories.rename(columns=lambda x: x.replace('trajectories-',''), inplace=True)
    df_trajectories.rename(columns=lambda x: x.replace('-', '_'), inplace=True)
    df_trajectories.insert(0, 'time', time)

    # Create and add DataAttributes for trajectories
    attributes_trajectories = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]}}
    col_names = df_trajectories.columns[df_trajectories.columns != 'time']

    for col in col_names:
        attributes_trajectories[col] = {'Units': 'mm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]}

    df_trajectories.attrs['DataAttributes'] = attributes_trajectories

    # %% Joints
    strmatch_joints = 'joints|tilt|rotation|axial|radial|adduction|abduction|flexion|supination|inversion'
    df_joints = df.filter(regex=strmatch_joints).copy()
    df.drop(columns=df_joints.columns, inplace=True)
    df_joints.rename(columns=lambda x: x.replace('joints-',''), inplace=True)
    df_joints.insert(0, 'time', time)

    # Create and add DataAttributes for Joints
    attributes_joints = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]}}
    col_names = df_joints.columns[df_joints.columns != 'time']

    for col in col_names:
        attributes_joints[col] = {'Units': 'deg', 'Manifold': 'circular', 'Domain': [-180, 180]}

    df_joints.attrs['DataAttributes'] = attributes_joints

    # %% Body Orientation
    df_body_orientation = df.filter(regex='body_orientation').copy()
    df.drop(columns=df_body_orientation.columns, inplace=True)
    df_body_orientation.rename(columns=lambda x: x.replace('body_',''), inplace=True)
    df_body_orientation.rename(columns=lambda x: x.replace('-', '_'), inplace=True)
    df_body_orientation.insert(0, 'time', time)

    attributes_orientation = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'orientation_x': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_y': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_z': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]},
                          'orientation_w': {'Units': np.nan, 'Manifold': 'spherical', 'Domain': [-1, 1]}}

    df_body_orientation.attrs['DataAttributes'] = attributes_orientation

    # %% Measures from individual sensors in world-coordinates
    df_imu_world = df.filter(regex='.+accel_sensor.+|.+course|.+pitch|.+roll').copy()
    df.drop(columns=df_imu_world.columns, inplace=True)

    # Split data for each sensor into a separate dataframe
    col_imu_world = df_imu_world.filter(regex='.+accel_sensor_x').columns
    list_imu = [re.search(r"([^-]+)_accel_sensor_x", x).group(1) for x in col_imu_world]

    attributes_imu_world = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'acceleration_x': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'acceleration_y': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'acceleration_z': {'Units': 'mG', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'course': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]},
                          'pitch': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]},
                          'roll': {'Units': 'deg/s', 'Manifold': 'circular', 'Domain': [-180, 180]}
                          }

    dict_imu_world = dict()
    for imu in list_imu:
        dict_imu_world['imu_world_'+imu] = df_imu_world.filter(regex=imu).copy()
        df_imu_world.drop(columns=dict_imu_world['imu_world_'+imu].columns, inplace=True)

        dict_imu_world['imu_world_'+imu].rename(columns=lambda x: x.replace(imu+'_', ''), inplace=True)
        dict_imu_world['imu_world_'+imu].rename(columns=lambda x: x.replace('accel_sensor','acceleration'), inplace=True)
        # dict_imu_world[imu].rename(columns=lambda x: x.replace(' ', '_'), inplace=True)

        dict_imu_world['imu_world_'+imu].insert(0, 'time', time)

        dict_imu_world['imu_world_'+imu].attrs['DataAttributes'] = attributes_imu_world

    # Combine and return all dataframes
    dict_noraxon_data = dict_imu_world | dict_segments
    dict_noraxon_data['body_orientation'] = df_body_orientation
    dict_noraxon_data['foot_contact'] = df_foot_contact
    dict_noraxon_data['joints'] = df_joints

    return dict_noraxon_data

def split_noraxon_ultium(df_raw):
    df = df_raw.copy()

    # Keep a copy of time to append to new dfs
    time = df['time'].copy()

    # Clean up column names
    df.rename(columns=lambda x: x.replace(',deg', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(',mG', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(',', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' ', '_'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_spine', 'UpperSpine'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_arm', 'UpperArm'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_Spine', 'UpperSpine'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_Arm', 'UpperArm'), inplace=True)
    df.rename(columns=lambda x: x.replace('Pelvic_Course', 'Pelvis_Course'), inplace=True)
    df.rename(columns=lambda x: x.replace('Pelvic_Pitch', 'Pelvis_Pitch'), inplace=True)
    df.rename(columns=lambda x: x.replace('Pelvic_Roll', 'Pelvis_Roll'), inplace=True)

    # Create new dataframe with only joint measures
    re_joint = 'Tilt|Flexion|Lateral|Axial|Radial|Abduction|Adduction|Rotation|Dorsiflexion|Inversion|Extension|Supination'
    level00_joint = df.filter(regex=re_joint)
    col_joint = level00_joint.columns
    level00_joint.insert(0, 'time', time)
    attributes_joint = {'time': {'Units': 'ms', 'Manifold': 'circular', 'Domain': list((-180, 180))}}
    col_names = level00_joint.columns[level00_joint.columns != 'time']

    for col in col_names:
        attributes_joint[col] = {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))}
    level00_joint.attrs['DataAttributes'] = attributes_joint

    # Split non-joint measures into new dataframe
    level00_sensor = df.drop(col_joint, axis=1)

    # Make RT, LT label location (begining vs end) consistent
    level00_sensor.rename(columns=lambda x: x.replace('LT_', 'Left'), inplace=True)
    level00_sensor.rename(columns=lambda x: x.replace('RT_', 'Right'), inplace=True)
    level00_sensor.rename(columns=lambda x: 'Left' + x.replace('_LT', '') if '_LT' in x else x, inplace=True)
    level00_sensor.rename(columns=lambda x: 'Right' + x.replace('_RT', '') if '_RT' in x else x, inplace=True)

    # Create a list of sensor locations    
    list_sensor = []
    for sensor in level00_sensor.columns:
        if '_Course' in sensor:
            list_sensor.append(sensor.split('_Course')[0])

    attr = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'course': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'pitch': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'roll': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'accel_x': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'accel_y': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'accel_z': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'rot_x': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))},
            'rot_y': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))},
            'rot_z': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))}
            }
    NoraxonDict = dict()
    for sensor in list_sensor:
        new_df = level00_sensor.filter(regex='time|' + sensor)
        new_df.rename(columns={sensor + '_Course': 'course', sensor + '_Pitch': 'pitch',
                               sensor + '_Roll': 'roll', sensor + '_Accel_Sensor_X': 'accel_x',
                               sensor + '_Accel_Sensor_Y': 'accel_y', sensor + '_Accel_Sensor_Z': 'accel_z',
                               sensor + '_Rot_X': 'rot_x', sensor + '_Rot_Y': 'rot_y',
                               sensor + '_Rot_Z': 'rot_z'}, inplace=True)
        new_df.attrs['DataAttributes'] = attr
        if not 'time' in new_df:
            new_df.insert(0, 'time', time)
        NoraxonDict[sensor] = new_df

    NoraxonDict['Joints'] = level00_joint

    return NoraxonDict


def split_noraxon(df_raw):
    df = df_raw.copy()
    df.rename(columns=lambda x: x.replace(',deg', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(',mG', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(',', ''), inplace=True)
    df.rename(columns=lambda x: x.replace(' - ', '_'), inplace=True)
    df.rename(columns=lambda x: x.replace(' ', '_'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_spine', 'UpperSpine'), inplace=True)
    df.rename(columns=lambda x: x.replace('Upper_arm', 'UpperArm'), inplace=True)
    df.rename(columns=lambda x: x.replace('Noraxon_MyoMotion.', ''), inplace=True)

    jointData = df.filter(
        regex='time|Flexion|Lateral|Axial|Radial|Abduction|Rotation|Dorsiflexion|Inversion|Extension|Supination')
    attributes_joint = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))}}
    col_names = jointData.columns[jointData.columns != 'time']

    for col in col_names:
        attributes_joint[col] = {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))}
    jointData.attrs['DataAttributes'] = attributes_joint

    sensorData = df.filter(regex='time|Head|UpperArm|Forearm|Hand|Pelvis|Thigh|Shank|Weapon|Foot|UpperSpine')
    sensorData.rename(columns=lambda x: x.replace('LT_', 'Left'), inplace=True)
    sensorData.rename(columns=lambda x: x.replace('RT_', 'Right'), inplace=True)
    sensorData.rename(columns=lambda x: 'Left' + x.replace('_LT', '') if '_LT' in x else x, inplace=True)
    sensorData.rename(columns=lambda x: 'Right' + x.replace('_RT', '') if '_RT' in x else x, inplace=True)

    limb_list = []
    for col in sensorData.columns:
        if '_course' in col:
            limb_list.append(col.split('_')[0])
        elif '_Rot' in col:
            limb_list.append(col.split('_')[0])

    attr = {'time': {'Units': 'ms', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'course': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'pitch': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'roll': {'Units': 'deg', 'Manifold': 'circular', 'Domain': list((-180, 180))},
            'accel_x': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'accel_y': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'accel_z': {'Units': 'mG', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
            'rot_x': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))},
            'rot_y': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))},
            'rot_z': {'Units': 'unit_vector', 'Manifold': 'linear', 'Domain': list((-1, 1))}
            }

    NoraxonDict = dict()
    for limb in limb_list:
        new_df = sensorData.filter(regex='time|' + limb)
        new_df.rename(columns={limb + '_course': 'course', limb + '_pitch': 'pitch',
                               limb + '_roll': 'roll', limb + '_Accel_Sensor_X': 'accel_x',
                               limb + '_Accel_Sensor_Y': 'accel_y', limb + '_Accel_Sensor_Z': 'accel_z',
                               limb + '_Rot_X': 'rot_x', limb + '_Rot_Y': 'rot_y',
                               limb + '_Rot_Z': 'rot_z'}, inplace=True)
        new_df.attrs['DataAttributes'] = attr
        NoraxonDict[limb] = new_df

    NoraxonDict['Joints'] = jointData

    return NoraxonDict


def sync_imu_xdf(dir_imu, sync_chan_imu, time_chan_imu, dir_xdf, sync_stream_xdf, df_time_map, metadata):
    # Get names of imu data and xdf sync files
    list_imu_file = glob.glob(os.path.join(dir_imu, '*.csv'))
    list_imu_rec = [os.path.splitext(os.path.basename(file_path))[0] for file_path in list_imu_file]

    list_xdf_file = glob.glob(os.path.join(dir_xdf, '*.xdf'))
    list_xdf_rec = [os.path.splitext(os.path.basename(file_path))[0] for file_path in list_xdf_file]

    # Compare names of imu data and xdf sync files to find matching sets if the 
    # sets do not match, create a list of imu files that have a matching sync file
    if list_imu_rec == list_xdf_rec:
        list_matched_rec = list_imu_rec
    else:
        list_matched_rec = []
        for rec in list_imu_rec:
            if rec in list_xdf_rec:
                list_matched_rec.append(rec)

    df_imu = []
    for rec in list_matched_rec:
        fpath_xdf = os.path.join(dir_xdf, rec + '.xdf')
        df_xdf = swg.read_xdf(fpath=fpath_xdf, load_streams=[sync_stream_xdf])
        # If xdf sync channel is empty, skip to next recording
        # FIXME - implement this check in get_servertime_noraxon, return an error that is handled by skipping recording
        if len(df_xdf[sync_stream_xdf]) == 0:
            continue

        sync_digital = df_xdf[sync_stream_xdf]
        time_digital = sync_digital['time_stamps']
        signal_digital = sync_digital['Channel1']

        fpath_imu = os.path.join(dir_imu, rec + '.csv')
        df_noraxon = read_noraxon_csv(fpath_imu)

        sync_analog = df_noraxon[[sync_chan_imu, time_chan_imu]]
        time_analog = sync_analog[time_chan_imu]
        signal_analog = sync_analog[sync_chan_imu]

        # noraxonData = addServerTime_Noraxon(sync_analog, sync_digital, df_time_map)
        df_noraxon['time'] = get_servertime_noraxon(time_analog, signal_analog, time_digital, signal_digital,
                                                    df_time_map)
        df_noraxon.attrs = metadata
        df_imu.append(df_noraxon)

    df_imu = pd.concat(df_imu, ignore_index=True)
    df_imu['time'] = df_imu['time'] * metadata['Timescaler']
    df_imu.attrs['OriginalSampleRate'] = np.median(1 / np.diff(df_imu['time']/metadata['Timescaler']))
    df_imu = df_imu.sort_values(by='time', ascending=True)

    return df_imu