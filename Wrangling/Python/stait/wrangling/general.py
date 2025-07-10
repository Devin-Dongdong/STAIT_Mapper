"""
general.py
Functions that can be used to help wrangle data from raw to level00 and from
level00 to level01. These functions are not specific to any device.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004

Contributors: Mike Nonte
"""

# %%
import json
import os
import pandas as pd
import numpy as np
import copy
import pyxdf
import glob

# %% Default Metadata Values
def metadata_empty():
    metadata = {'Device Name': '',
                'Device Manufacturer': '',
                'Device Serial Number': '',
                'Device Software Version': '',
                'Timestamp Source': '',
                'Data Recording Software': '',
                'Data Recording Software Version': '',
                'Time Epoch': '',
                'Origin Location': '',
                'Origin Heading': '',
                'Project': '',
                'Subject': '',
                'Recording Number': '',
                'Description': '',
                'Timescaler': 1e3}
    return metadata

# %% Default DataAttributes Dictionaries
def attributes_tracker():
    data_attributes = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': np.nan},
                          'location_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                          'location_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                          'location_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                          'forward_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'forward_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'forward_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'left_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'left_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'left_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'up_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'up_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                          'up_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))}
                          }
    return data_attributes

def attributes_gaze():
    data_attributes = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                       'location_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                       'location_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                       'location_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                       'direction_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                       'direction_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                       'direction_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': list((-1, 1))},
                       }
    return data_attributes

def attributes_trace():
    data_attributes = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': np.nan},
                        'traced_actor_id': {'Units': np.nan, 'Manifold': np.nan, 'Domain': np.nan},
                        'traced_actor_name': {'Units': np.nan, 'Manifold': np.nan, 'Domain': np.nan},
                        'traced_actor_component': {'Units': np.nan, 'Manifold': np.nan, 'Domain': np.nan},
                        'traced_actor_bone': {'Units': np.nan, 'Manifold': np.nan, 'Domain': np.nan},
                        'trace_impact_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                        'trace_impact_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                        'trace_impact_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((-np.inf, np.inf))},
                        'trace_distance': {'Units': 'cm', 'Manifold': 'linear', 'Domain': list((0, np.inf))},
                        }
    return data_attributes

# %% File IO
def df_to_stait(df, fpath):
    df.to_parquet(fpath + '.pqt', index=False)
    metadata = df.attrs
    with open(fpath + '.json', "w") as outfile:
        json.dump(metadata, outfile, indent=4)
    return

def dict_to_stait(df_dict, dir_write):
    for key in df_dict.keys():
        df_to_stait(df_dict[key], os.path.join(dir_write, key))

def read_stait(fpath):
    df = pd.read_parquet(fpath + '.pqt')
    f = open(fpath + '.json')
    df.attrs = json.load(f)
    f.close()
    return df

def read_xdf(fpath='', load_streams=None):
    list_xdf = pyxdf.load_xdf(fpath)[0]

    # Get stream names to use as keys
    stream_names = [stream['info']['name'][0] for stream in list_xdf]

    # Convert list of dicts to dict of dicts
    dict_xdf = dict(zip(stream_names, list_xdf))

    if load_streams is not None:
        dict_xdf = {key: dict_xdf[key] for key in load_streams if key in dict_xdf}

    stream_names = []
    stream_data = []

    for key in dict_xdf.keys():
        stream = dict_xdf[key]
        df = xdf_dict_to_df(stream)
        stream_data.append(df)
        stream_names.append(df.attrs['name'][0])

    dict_xdf = dict(zip(stream_names, stream_data))
    return dict_xdf

def read_json(fpath):
    f = open(fpath)
    json_data = json.load(f)
    f.close()
    return json_data

def write_stait(df, fpath):
    df.to_parquet(fpath + '.pqt', index=False)
    metadata = df.attrs
    with open(fpath + '.json', "w") as outfile:
        json.dump(metadata, outfile, indent=4)
    return

# %% Data type conversions
def xdf_dict_to_df(stream):
    info = stream['info']
    desc = info['desc'][0]
    channels = desc['channels'][0]
    channels = channels['channel']
    chan_names = [chan['label'][0] for chan in channels]
    chan_names.insert(0, 'time_stamps')

    # TODO - Need to handle cases where time_stamps and time_series are not the same length
    time_stamps = np.array(stream['time_stamps'])
    time_series = np.array(stream['time_series'])
    data = np.column_stack([time_stamps, time_series])

    df = pd.DataFrame(data=data, columns=chan_names)

    for key in info.keys():
        df.attrs[key] = info[key]

    return df

# %% STAIT_local Formatting Checks
def check_level00(df):
    ts = copy.deepcopy(df)

    # Check datatypes
    for col in ts.columns:
        if ts[col].dtype != 'float64':
            ts[col] = pd.to_numeric(ts[col], errors='coerce')

    return ts

# %% Timestamp format manipulation
def utc_to_posix(time_series):
    time_series = pd.to_datetime(time_series, format='ISO8601')
    time_series = time_series.apply(lambda x: x.timestamp())

    return time_series

# %% Processing functions
def resample_by_timestamp_df(df, col_time, new_time):
    # FIXME - add upsampling of string columns
    list_col = df.columns
    # Create a new dataframe to hold the resampled data
    df_resampled = pd.DataFrame(columns=list_col)

    df_resampled[col_time] = new_time

    list_resample = [col for col in list_col if col != 'time']

    for col in list_resample:
        df_resampled[col] = np.interp(x=new_time, xp=df[col_time], fp=df[col], left=np.nan, right=np.nan)

    return df_resampled

# %% Level00 to level01 functions
def level00_to_level01_batch(dir_level00, resample_rate, time_scaler, dir_level01, exclude=[], include=[]):
    if len(include) > 0:
        list_ts = include
    else:

        # Create list of level00 timeseries to process
        list_pqt = glob.glob(pathname='*.pqt', root_dir=dir_level00)
        list_pqt = [os.path.splitext(ts)[0] for ts in list_pqt]

        list_json = glob.glob(pathname='*.json', root_dir=dir_level00)
        list_json = [os.path.splitext(ts)[0] for ts in list_json]

        list_ts = [ts for ts in list_pqt if ts in list_json]

        # Remove timeseries specified in exclude
        if len(exclude) > 0:
            list_ts = [ts for ts in list_ts if ts not in exclude]

    # Load all level00 data into dict
    dict_level00 = dict()
    for ts in list_ts:
        dict_level00[ts] = read_stait(os.path.join(dir_level00, ts))

    # Create level01 timestamps
    # Find last timestamp - use this as last timestamp in all timeseries
    max_times = [np.max(dict_level00[chan]['time']) for chan in dict_level00.keys()]
    time_stop = np.nanmax(max_times)
    time_start = 0.0
    time_stop = time_scaler * np.floor(resample_rate * (time_stop / time_scaler)) / resample_rate
    times_level01 = np.arange(time_start, time_stop, time_scaler / resample_rate)
    dict_level00 = dict()

    # Upsample to create level01 data
    # dict_level01 = dict()
    if not os.path.exists(dir_level01):
        os.makedirs(dir_level01)
    for ts in list_ts:
        df_00 = read_stait(os.path.join(dir_level00, ts))
        df_01 = resample_by_timestamp_df(df_00, 'time', times_level01)

        # Identify and label missing data
        list_col = df_01.columns
        list_resample = list_col.delete(list_col == 'time')

        index_is_missing = label_missing_data(df_00, df_01)
        colname_is_missing = ['is_missing_' + name for name in list_resample]
        df_is_missing = pd.DataFrame(data=np.zeros((df_01.shape[0], len(colname_is_missing)), dtype=bool),
                                     columns=colname_is_missing)
        df_01 = pd.concat([df_01, df_is_missing], axis=1)
        for i in range(len(list_resample)):
            is_missing = np.append(index_is_missing, np.where(np.isnan(df_01[list_resample[i]]))[0])
            df_01.loc[is_missing, colname_is_missing[i]] = True
            df_01.loc[is_missing, list_resample[i]] = np.nan

        df_01.attrs = df_00.attrs
        write_stait(df_01, os.path.join(dir_level01, ts))

def detect_missing_data(time):
    dt = np.diff(time)

    period_threshold = 3 * np.median(dt)

    start_index = np.where(dt > period_threshold)[0]
    stop_index = start_index + 1

    # FIXME - This removes last good sample before missing and first bad sample after missing
    # FIXME - insert 0 to first value in time, last time value to max time value (before, after this timeseries starts,ends)
    start_time = time[start_index]
    stop_time = time[stop_index]

    return [start_time, stop_time]

def label_missing_data(df_level00, df_level01):
    time = df_level00['time'].values
    [start_time, stop_time] = detect_missing_data(time)

    time = df_level01['time'].values
    index_is_missing = np.array([])
    for i in range(len(start_time)):
        is_missing = np.where((time > start_time[i]) & (time < stop_time[i]))[0]
        index_is_missing = np.append(index_is_missing, is_missing)

    return index_is_missing