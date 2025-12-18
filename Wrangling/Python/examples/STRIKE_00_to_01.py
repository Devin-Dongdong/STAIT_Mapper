# %%
# Add ClassDefinitions to path for imports
import os
import sys
sys.path.insert(0, r'C:\Software\STAIT1.0\stait-core\Wrangling\Python')


import stait.wrangling.general as swg

# %%
dir_level00 = r'C:\Users\russell.c.cohen\OneDrive - US Army\Desktop\Russell\Experiments\DIESL\EyeTracking Toolbox\GITSTAIT\Data\STAIT_Strike_Example_Data\level00'
dir_level01 = r'C:\Users\russell.c.cohen\OneDrive - US Army\Desktop\Russell\Experiments\DIESL\EyeTracking Toolbox\GITSTAIT\Data\STAIT_Strike_Example_Data\level01'

resample_rate = 1e3
time_scaler = 1e3

list_sub = next(os.walk(dir_level00))[1]
#list_sub = ['HWT02']

# %% Loop through subjects, process
for sub in list_sub:
    # Set dir for this subject
    dir_sub_00 = os.path.join(dir_level00, sub)
    dir_sub_01 = os.path.join(dir_level01, sub)

    # Convert data to level01 and exclude level00 files that have data types not supported
    # such as boolean and string. This data should be converted to events with start and stop times
    # which other STAIT tools can then use for analysis.
    df_level01 = swg.level00_to_level01_batch(dir_sub_00, resample_rate, time_scaler, dir_sub_01, exclude=['vr_trace', 'imu_foot_contact'])