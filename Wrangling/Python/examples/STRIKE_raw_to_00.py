import os
from stait.wrangling import meta_quest, noraxon, uetack
import stait.wrangling.general as swg

# %% Pilot
# dir_raw = 'E:/Strike-Runthrough-4-4/raw/'
# dir_level00 = 'E:/Strike-Runthrough-4-4/level00/'

# sync_chan_imu = 'Noraxon MyoMotion.Switch 2,On'
# time_chan_imu = 'Time,s'
# sync_stream_xdf = 'SerialPort'

# %% Study
# dir_raw = 'C:/Users/mnonte/data/STRIKE/Hardware_Testing/stress_test/raw/'
# dir_level00 = 'C:/Users/mnonte/data/STRIKE/Hardware_Testing/stress_test/level00_test/'
#
# sync_chan_imu = 'Ultium Motion.Switch 1,On'
# time_chan_imu = 'Time,s'
# sync_stream_xdf = 'arduino'

# %% Study
dir_root = 'C:/Users/mnonte/data/STRIKE/Study'
dir_raw = os.path.join(dir_root, 'raw')
dir_level00 = os.path.join(dir_root, 'level00')
sync_chan_imu = 'Ultium Motion.Switch 1 (On)'
time_chan_imu = 'time'
sync_stream_xdf = 'arduino'

# %%
list_sub = next(os.walk(dir_raw))[1]
time_scaler = 1e3

# %% Set up metadata for this data collection
metadata_quest = meta_quest.metadata_quest()
metadata_quest['Device Software Version'] = '67.0.0.649.356.621314310'
metadata_quest['Origin Location'] = '39' + chr(176) + '27\'35\"N 76' + chr(176) + '6\'15\"W'
metadata_quest['Origin Heading'] = '17' + chr(176) + 'N'
metadata_quest['Project'] = 'Rooftop STRIKE'
metadata_quest['Description'] = 'Rooftop STRIKE stress test'
metadata_quest['Timescalerr'] = time_scaler

metadata_noraxon = noraxon.metadata_noraxon()
metadata_noraxon['Device Software Version'] = ''
metadata_noraxon['Origin Location'] = '39' + chr(176) + '27\'35\"N 76' + chr(176) + '6\'15\"W'
metadata_noraxon['Origin Heading'] = '17' + chr(176) + 'N'
metadata_noraxon['Project'] = 'Rooftop STRIKE'
metadata_noraxon['Description'] = 'Rooftop STRIKE stress test'
metadata_noraxon['Timescaler'] = time_scaler

# %%
for sub in list_sub:
    # Set path to this subject and its individual modalities
    dir_sub = os.path.join(dir_raw, sub)
    dir_imu = os.path.join(dir_sub, 'noraxon')
    dir_xdf = os.path.join(dir_sub, 'xdf')
    dir_dump = os.path.join(dir_sub, 'dump')
    dir_save = os.path.join(dir_level00, sub)

    if not os.path.exists(dir_save):
        os.makedirs(dir_save)

    # Update metadata to include subject number
    metadata_quest['Subject'] = sub
    metadata_noraxon['Subject'] = sub

    # Load and combine time maps
    time_map = uetack.load_time_map(dir_dump=dir_dump)

    # Load IMU data, use xdf files to sync to server time
    level00_imu = noraxon.sync_imu_xdf(dir_imu, sync_chan_imu, time_chan_imu, dir_xdf, sync_stream_xdf, time_map,
                                       metadata_noraxon)

    # Split IMU data into joint and sensor measures - store in dict
    # dict_level00_imu = noraxon.split_noraxon(level00_imu)
    dict_level00_imu = noraxon.split_noraxon_ultium_full(level00_imu)

    # Wrangle Head Tracking Data
    level00_head = meta_quest.wrangle_head(dir_dump=dir_dump, time_map=time_map, metadata=metadata_quest)

    # Wrangle Gaze Data
    level00_gaze_main, level00_gaze_left, level00_gaze_right = meta_quest.wrangle_gaze(dir_dump=dir_dump,
                                                                                       time_map=time_map,
                                                                                       metadata=metadata_quest)

    # Wrangle raw trace data
    level00_trace = meta_quest.wrangle_trace(dir_dump=dir_dump, time_map=time_map, metadata=metadata_quest)

    # Wrangle Controller Data
    level00_controller_left, level00_controller_right = meta_quest.wrangle_controllers(dir_dump=dir_dump,
                                                                                       time_map=time_map,
                                                                                       metadata=metadata_quest)

    # Wrangle all JSON dump files
    dict_level00_json = uetack.load_json_dump(dir_dump, time_map, time_scaler)

    # Wrangle actors.json and combine with actor_lifetimes.tsv to add despawn time
    actors = uetack.load_actors_dump(dir_dump, time_map, time_scaler)

    # Find earliest timepoint, set as time epoch, correct timestamps where present
    list_data = [level00_head, level00_gaze_main, level00_gaze_left,
                 level00_gaze_right, level00_controller_left,
                 level00_controller_right, actors] + list(dict_level00_imu.values()) + list(dict_level00_json.values())

    # list_data = [level00_head, level00_controller_left,
    #              level00_controller_right] + list(dict_level00_imu.values()) + list(dict_level00_json.values())

    t0 = level00_head['time'][0]
    uetack.align_epoch(list_data, time_map, time_scaler)
    t1 = level00_head['time'][0]
    offset = t0 - t1
    time_map['stait_time'] = time_map['server_time'] * time_scaler - offset

    # Convert actors dataframe into STAIT ActorCollection
    actor_collection = uetack.actors_dump_to_ActorCollection(actors)

    # Write ActorCollection to file
    actor_collection.write_expanded(os.path.join(dir_save, 'Actors'))

    # Save Data
    swg.write_stait(level00_head, os.path.join(dir_save, 'vr_head'))
    swg.write_stait(level00_gaze_main, os.path.join(dir_save, 'vr_gaze_main'))
    swg.write_stait(level00_gaze_left, os.path.join(dir_save, 'vr_gaze_left'))
    swg.write_stait(level00_gaze_right, os.path.join(dir_save, 'vr_gaze_right'))
    swg.write_stait(level00_trace, os.path.join(dir_save, 'vr_trace'))
    swg.write_stait(level00_controller_left, os.path.join(dir_save, 'vr_controller_left'))
    swg.write_stait(level00_controller_right, os.path.join(dir_save, 'vr_controller_right'))

    time_map.to_parquet(os.path.join(dir_save, 'time_map.pqt'))

    for key in dict_level00_imu.keys():
        swg.write_stait(dict_level00_imu[key], os.path.join(dir_save, 'imu_' + key))

    for key in dict_level00_json.keys():
        dict_level00_json[key].to_parquet(os.path.join(dir_save, key + '.pqt'))