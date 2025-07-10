"""
meta_quest.py
Functions that can be used to help wrangle data from raw to level00 and from
level00 to level01. These functions are specific to Meta Quest data exported
using UETack.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004

Contributors: Mike Nonte
"""

# %%
import stait.wrangling.general as swg
from stait.wrangling import uetack
import pandas as pd
import numpy as np
from scipy.spatial.transform import Rotation


# %%
def metadata_quest():
    metadata = swg.metadata_empty()
    metadata['Device Name'] = 'Quest Pro'
    metadata['Device Manufacturer'] = 'Meta'
    metadata['Timestamp Source'] = 'UETack'
    metadata['Data Recording Software'] = 'UETack'
    metadata['Horizontal FOV'] = 106
    metadata['Vertical FOV'] = 96

    return metadata


# %%
def wrangle_head(dir_dump='', time_map='', metadata=''):
    # Load and optionally combine raw head tracking data from
    raw_head = uetack.load_client_data(dir_dump=dir_dump, file_name='camera_positions.tsv', time_map=time_map)

    # Apply level00 rotations and formatting
    level00_head = raw_to_level00_head(raw_head, metadata)
    return level00_head


def wrangle_controllers(dir_dump='', time_map='', metadata=''):
    # Load raw controller data - this includes left and right controller data
    raw_controllers = uetack.load_client_data(dir_dump, 'client_xr_motion_controller.tsv', time_map)

    # Load pawn data - controller location and orientation are recorded relative
    # to pawn position, so it is necessary to use pawn position to compute controller
    # world coordinates
    raw_pawn = uetack.load_client_data(dir_dump, 'pawn_positions.tsv', time_map)

    # Apply level00 rotations and formatting
    level00_controller_left, level00_controller_right = raw_to_level00_controllers(raw_controllers, raw_pawn, time_map,
                                                                                   metadata)

    return level00_controller_left, level00_controller_right


def wrangle_gaze(dir_dump='', time_map='', metadata=''):
    # Load raw gaze data
    raw_main = uetack.load_client_data(dir_dump, 'traces_main.tsv', time_map)
    raw_left = uetack.load_client_data(dir_dump, 'traces_left.tsv', time_map)
    raw_right = uetack.load_client_data(dir_dump, 'traces_right.tsv', time_map)

    # Apply level00 rotations and formatting
    level00_main = raw_to_level00_gaze(raw_main, metadata)
    level00_left = raw_to_level00_gaze(raw_left, metadata)
    level00_right = raw_to_level00_gaze(raw_right, metadata)

    return level00_main, level00_left, level00_right


def wrangle_trace(dir_dump='', time_map='', metadata=''):
    # Load raw gaze raw
    raw_trace = uetack.load_client_data(dir_dump, 'traces_main.tsv', time_map)

    level00_trace = raw_to_level00_trace(raw_trace, metadata)

    return level00_trace


# %%
def raw_to_level00_head(raw=None, metadata=None):
    time_scaler = metadata['Timescaler']
    level00 = pd.DataFrame()
    level00['time'] = time_scaler * raw['server_time']
    level00['location_x'] = raw['location_x']
    level00['location_y'] = -raw['location_y']
    level00['location_z'] = raw['location_z']

    # Convert Quat orientation to forward/left/up
    quat = np.array(
        [raw['quat_w'].values, raw['quat_x'].values, raw['quat_y'].values, raw['quat_z'].values]).transpose()
    [forward, left, up] = meta_quest_quat_to_matrix(quat)

    level00['forward_x'] = forward[:, 0]
    level00['forward_y'] = forward[:, 1]
    level00['forward_z'] = forward[:, 2]

    level00['left_x'] = left[:, 0]
    level00['left_y'] = left[:, 1]
    level00['left_z'] = left[:, 2]

    level00['up_x'] = up[:, 0]
    level00['up_y'] = up[:, 1]
    level00['up_z'] = up[:, 2]

    attributes_tracker = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'forward_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'forward_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'forward_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]}
                          }

    level00.attrs = metadata
    level00.attrs['OriginalSampleRate'] = np.median(1 / np.diff(level00['time'] / time_scaler))
    level00.attrs['DataAttributes'] = attributes_tracker

    return level00


def raw_to_level00_gaze(raw=None, metadata=None):
    time_scaler = metadata['Timescaler']
    level00 = pd.DataFrame()

    level00['time'] = raw['server_time'] * time_scaler

    level00['location_x'] = raw['trace_start_x']
    level00['location_y'] = -raw['trace_start_y']
    level00['location_z'] = raw['trace_start_z']

    # FIXME - ensure these are imported as floats
    raw['trace_distance'] = raw['trace_distance'].astype(float)
    raw['trace_impact_x'] = raw['trace_impact_x'].astype(float)
    raw['trace_impact_y'] = raw['trace_impact_y'].astype(float)
    raw['trace_impact_z'] = raw['trace_impact_z'].astype(float)

    level00['direction_x'] = (raw['trace_impact_x'] - raw['trace_start_x']) / raw['trace_distance']
    level00['direction_y'] = -(raw['trace_impact_y'] - raw['trace_start_y']) / raw['trace_distance']
    level00['direction_z'] = (raw['trace_impact_z'] - raw['trace_start_z']) / raw['trace_distance']

    attributes_gaze = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                       'location_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                       'location_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                       'location_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                       'direction_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                       'direction_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                       'direction_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                       }

    level00.attrs = metadata
    level00.attrs['OriginalSampleRate'] = np.median(1 / np.diff(level00['time'] / time_scaler))
    level00.attrs['DataAttributes'] = attributes_gaze

    return level00


def raw_to_level00_controllers(raw_controllers=None, raw_pawn=None, time_map=None, metadata=None):
    # Controller data only has utc time - convert to server_time
    raw_controllers['server_time'] = uetack.utc_to_servertime((raw_controllers['utc']), time_map)

    # Split right and left controller data
    raw_left = raw_controllers[raw_controllers['motion_source'].str.match('Left')]
    raw_right = raw_controllers[raw_controllers['motion_source'].str.match('Right')]

    # Convert data from each controller to level00
    level00_left = raw_to_level00_one_controller(raw_left, raw_pawn, metadata)
    level00_right = raw_to_level00_one_controller(raw_right, raw_pawn, metadata)

    return level00_left, level00_right


def raw_to_level00_one_controller(raw_controller, df_pawn, metadata):
    time_scaler = metadata['Timescaler']

    # Drop non-numeric columns before resampling pawn data
    nonnumeric_cols = df_pawn.select_dtypes(exclude='number').columns
    # FIXME - create a copy of df_pawn
    df_pawn = df_pawn.drop(nonnumeric_cols, axis=1)

    # Resample pawn data to the same timepoints as controller - this will enable
    # computation of controller in world coordinates rather than coordinates
    # relative to pawn
    df_pawn_resampled = swg.resample_by_timestamp_df(df_pawn, 'server_time', raw_controller['server_time'].values)

    # Remove rows with nan values
    idx_nan = np.any(np.isnan(df_pawn_resampled.values), axis=1) | np.any(np.isnan(
        raw_controller[['location_x', 'location_y', 'location_z', 'quat_x', 'quat_y', 'quat_z', 'quat_w']].values),
                                                                          axis=1)
    raw_controller = raw_controller[~idx_nan]
    df_pawn_resampled = df_pawn_resampled[~idx_nan]

    # Create Controller level00 DataFrame
    level00_controller = pd.DataFrame()
    level00_controller['time'] = time_scaler * raw_controller['server_time']

    # Convert controller location from coordinates relative to pawn location to
    # world coordinates
    level00_controller['location_x'] = raw_controller['location_x']
    level00_controller['location_y'] = -raw_controller[
        'location_y']  # FIXME - it seems x and y do not need pawn offset - confirm with dev team
    level00_controller['location_z'] = raw_controller[
                                           'location_z'] + 905  # FIXME - determine why pawn z location incorrect

    # Apply controller quaternion rotation to pawn orientation data to obtain
    # controller orientation in world coordinates
    pawn_right = np.array(
        [df_pawn_resampled['right_x'], df_pawn_resampled['right_y'], df_pawn_resampled['right_z']]).transpose()
    pawn_forward = np.array(
        [df_pawn_resampled['forward_x'], df_pawn_resampled['forward_y'], df_pawn_resampled['forward_z']]).transpose()
    pawn_up = np.array([df_pawn_resampled['up_x'], df_pawn_resampled['up_y'], df_pawn_resampled['up_z']]).transpose()

    controller_quat = np.array([raw_controller['quat_x'].astype(float),
                                raw_controller['quat_y'].astype(float),
                                raw_controller['quat_z'].astype(float),
                                raw_controller['quat_w'].astype(float)]).transpose()

    controller_rotation = Rotation.from_quat(quat=controller_quat, scalar_first=False)

    controller_right = controller_rotation.apply(pawn_right)
    controller_forward = controller_rotation.apply(pawn_forward)
    controller_up = controller_rotation.apply(pawn_up)

    level00_controller['forward_x'] = controller_forward[:, 0]
    level00_controller['forward_y'] = -controller_forward[:, 1]
    level00_controller['forward_z'] = controller_forward[:, 2]
    level00_controller['left_x'] = controller_right[:, 0]
    level00_controller['left_y'] = -controller_right[:, 1]
    level00_controller['left_z'] = controller_right[:, 2]
    level00_controller['up_x'] = controller_up[:, 0]
    level00_controller['up_y'] = -controller_up[:, 1]
    level00_controller['up_z'] = controller_up[:, 2]

    attributes_tracker = {'time': {'Units': 's', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_x': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_y': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'location_z': {'Units': 'cm', 'Manifold': 'linear', 'Domain': [-np.inf, np.inf]},
                          'forward_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'forward_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'forward_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'left_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_x': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_y': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]},
                          'up_z': {'Units': np.nan, 'Manifold': 'linear', 'Domain': [-1, 1]}
                          }

    level00_controller.attrs = metadata
    level00_controller.attrs['DataAttributes'] = attributes_tracker
    level00_controller.attrs['OriginalSampleRate'] = np.median(1 / np.diff(level00_controller.time/metadata['Timescaler']))

    return level00_controller


def raw_to_level00_trace(raw_trace, metadata):
    level00_trace = raw_trace.copy()

    time_scaler = metadata['Timescaler']
    level00_trace['time'] = level00_trace['server_time'] * time_scaler

    level00_trace['trace_start_y'] *= -1
    level00_trace['trace_impact_y'] *= -1
    level00_trace['trace_end_y'] *= -1

    level00_trace.attrs = metadata
    level00_trace.attrs['OriginalSampleRate'] = np.median(1 / np.diff(level00_trace['time'] / time_scaler))

    return level00_trace


# %%
def meta_quest_quat_to_matrix(quat):
    r = Rotation.from_quat(quat, scalar_first=True)
    forward = np.array([1, 0, 0])
    left = np.array([0, -1, 0])
    up = np.array([0, 0, 1])

    forward = r.apply(forward) * np.array([1, -1, 1])
    left = r.apply(left) * np.array([1, -1, 1])
    up = r.apply(up) * np.array([1, -1, 1])

    return [forward, left, up]