"""
uetack.py
Functions that can be used to help wrangle data from raw to level00 and from
level00 to level01. These functions are specific to data that have been
collected using UETACK

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004

Contributors: Mike Nonte
"""

# %%
import stait.wrangling.general as swg
import os
import pandas as pd
import numpy as np
import re
import pathlib
from datetime import datetime as dt


# %%
def load_client_data(dir_dump='', file_name='', time_map=''):
    # FIXME - update to handle multiple clients in one dump
    # FIXME - need to detect order of dump directories using timestamps before merging
    list_dump = os.listdir(dir_dump)

    list_df = []
    for dump in list_dump:
        dir_clients = os.path.join(dir_dump, dump, 'unreal', 'clients')
        client_id = os.listdir(dir_clients)[0]
        dir_client = os.path.join(dir_clients, client_id)
        fpath = os.path.join(dir_client, file_name)
        df = pd.read_csv(fpath, delimiter='\t')
        if len(df) > 0:
            df['server_time'] = utc_to_servertime(df['utc'], time_map)
            list_df.append(df)

    df = pd.concat(list_df, axis=0, ignore_index=True)
    # FIXME - check type of each column against data in each column - columns
    # that should be numeric may have one non-numeric value that changes
    # the type of the entire column. Determine the most common type in each
    # column, enforce uniformity of that type along the column, and ensure the
    # column has that type

    # Force columns to numeric if they contain any numeric values
    for col in df.columns:
        numeric_column = pd.to_numeric(df[col], errors='coerce')

        if not numeric_column.isna().all():
            df[col] = numeric_column

    # Detect numeric columns - cast to float
    numeric_cols = df.select_dtypes(include='number').columns
    for col in numeric_cols:
        if df[col].dtype != 'float64':
            df[col] = df[col].astype('float64')
    df = df.sort_values(by='utc', ascending=True)
    return df


def load_time_map(dir_dump=''):
    # Load and combine time_map
    # FIXME - determine ORDER of time maps before combining
    # FIXME - check for duplicate entries
    list_dump = os.listdir(dir_dump)
    list_time_map = []
    start_time_utc = []

    # Load time_map from each dump
    for dump in list_dump:
        dir_clients = os.path.join(dir_dump, dump, 'unreal', 'clients')
        client_id = os.listdir(dir_clients)[0]
        dir_client = os.path.join(dir_clients, client_id)
        fpath_time = os.path.join(dir_client, 'time.tsv')
        df_time = pd.read_csv(fpath_time, delimiter='\t')
        df_time['system_timestamp'] /= 1e9  # ns to s

        start_time_utc.append(np.min(df_time['utc']))
        list_time_map.append(df_time)

    idx_sort = np.argsort(start_time_utc)
    list_time_map_sorted = []
    for i in idx_sort:
        list_time_map_sorted.append(list_time_map[i])

    # Combine time_maps
    for i, this_map in enumerate(list_time_map_sorted):
        if i == 0:
            # Compute the difference between system and server time for the first dataset
            offset = np.median(this_map['system_timestamp'] - this_map['server_time'])
        else:
            # Compute the difference between system and server time for this dataset
            new_offset = np.median(this_map['system_timestamp'] - this_map['server_time'])
            # new_offset - offset gives the time since the beginning of recording and can be added to server_time to give the correct time value relative to recording start
            this_map['server_time'] = this_map['server_time'] + (new_offset - offset)
        list_time_map.append(this_map)

    time_map = pd.concat(list_time_map_sorted, axis=0, ignore_index=True)
    time_map['posix_time'] = swg.utc_to_posix(time_map['utc'])

    return time_map


def load_json_dump(dir_dump, time_map, time_scaler):
    print('combining dump data')
    list_dump_dir = os.listdir(dir_dump)

    json_list = []

    for dump in list_dump_dir:

        dir_current_dump = os.path.join(dir_dump, dump)

        list_generic = os.listdir(os.path.join(dir_current_dump, 'generic'))  # File names to use when loading files
        fnames_generic = [re.findall('(.*).json', s)[0].replace('.', '_') for s in
                          list_generic]  # Names to use when generating dict
        list_path_generic = [os.path.join(dir_current_dump, 'generic', file_name) for file_name in list_generic]

        list_unreal = os.listdir(os.path.join(dir_current_dump, 'unreal'))  # File names to use when loading files
        list_unreal = list(pathlib.Path(dir_current_dump + r'/unreal/').glob('*.json'))
        list_unreal = [str(file_path.name) for file_path in list_unreal]
        fnames_unreal = [re.findall('(.*).json', s)[0].replace('.', '_') for s in
                         list_unreal]  # Names to use when generating dict
        list_path_unreal = [dir_current_dump + r'/unreal/' + file_name for file_name in list_unreal]

        # FIXME - use rglob to find all json files in dump directory
        jsonPathList = np.append(list_path_generic, list_path_unreal)
        jsonFileNames = np.append(fnames_generic, fnames_unreal)
        jsonDataList = []

        for fpath in jsonPathList:
            jsonData = swg.read_json(fpath)
            df = expand_json_dump(jsonData)
            df.columns = df.columns.str.replace('ServerWorldTime', 'time')
            df.columns = df.columns.str.replace('ServerWorldTIme', 'time')
            jsonDataList.append(df)

        json_list.append(dict(zip(jsonFileNames, jsonDataList)))

    jsonDict = dict()

    for this_dict in json_list:
        keys_current = jsonDict.keys()
        keys_new = this_dict.keys()

        for key in keys_new:
            if key in keys_current:
                jsonDict[key] = pd.concat([jsonDict[key], this_dict[key]], axis=0, ignore_index=True)
            else:
                jsonDict[key] = this_dict[key]

    for key in jsonDict.keys():
        if 'utc' in jsonDict[key].columns:
            jsonDict[key]['time'] = utc_to_servertime(jsonDict[key]['utc'], time_map) * time_scaler

    return jsonDict


def expand_json_dump(jsonData):
    exDict = [expand_dict(d) for d in jsonData]
    df = pd.DataFrame.from_dict(exDict)
    return df


def expand_dict(hDict):
    allKeys = []
    allValues = []
    for key in hDict.keys():
        if isinstance(hDict[key], dict):
            newDict = expand_dict(hDict[key])
            newKeys = [key + '_' + oldKey for oldKey in newDict.keys()]
            allKeys = allKeys + newKeys
            allValues = allValues + list(newDict.values())
        else:
            allKeys.append(key)
            allValues.append(hDict[key])

    expandedDict = dict(zip(allKeys, allValues))

    return expandedDict


def align_epoch(list_data, time_map, time_scalar):
    time_epoch = float('inf')
    for data in list_data:
        if 'time' in data.columns:
            time_epoch = np.min([time_epoch, np.min(data['time'])])

    # Convert minTime to UTC to store in metadata
    time_epoch_posix = np.interp(time_epoch / time_scalar, time_map['server_time'], time_map['posix_time'])

    # time_epoch = dt.utcfromtimestamp(minTime_posix).strftime("%Y-%m-%d %H:%M:%S")
    time_epoch_utc = dt.utcfromtimestamp(time_epoch_posix).isoformat()

    for data in list_data:
        if 'time' in data.columns:
            data['time'] = data['time'] - time_epoch
            data.attrs['Original Sample Rate'] = 1 / np.median(np.diff(data.time.astype(float) / time_scalar))
            data.attrs['Time Epoch'] = time_epoch_utc


# %%
def utc_to_servertime(time_utc, time_map):
    time_datetime = pd.to_datetime(time_utc, format='ISO8601')


    # timeStamp = timeSeries.apply(lambda x: x.timestamp())
    time_posix = time_datetime.apply(lambda x: x.timestamp() if not pd.isnull(x) else 0)

    time_server = np.interp(time_posix, time_map['posix_time'], time_map['server_time'])
    # FIXME - Keep null value consistent across all data
    time_server[pd.isnull(time_utc)] = np.nan
    time_server[time_utc=='NAN'] = np.nan
    return time_server