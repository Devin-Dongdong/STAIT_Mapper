# %%
import os
import stait.wrangling.general as swg

# %%
dir_level00 = 'C:/Users/mnonte/data/STRIKE/Hardware_Testing/stress_test/level00_test/'
dir_level01 = 'C:/Users/mnonte/data/STRIKE/Hardware_Testing/stress_test/level01_test/'

resample_rate = 1e3
time_scaler = 1e3

list_sub = next(os.walk(dir_level00))[1]

# %% Loop through subjects, process
for sub in list_sub:
    # Set dir for this subject
    dir_sub_00 = os.path.join(dir_level00, sub)
    dir_sub_01 = os.path.join(dir_level01, sub)

    # Convert data to level01
    df_level01 = swg.level00_to_level01_batch(dir_sub_00, resample_rate, time_scaler, dir_sub_01, exclude=['vr_trace'])