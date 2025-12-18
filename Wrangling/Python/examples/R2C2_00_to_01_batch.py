'''
HL2_00_to_01_batch.py
Example script that uses hololens2 tools from STAIT.wrangling to convert 
level00 data to level01

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
number W911QX21D0004

Contributors: Mike Nonte
'''

# %%
import os
import sys
wrangle_path= r'C:\Software\STAIT1.0\stait-core\Wrangling\Python'

if wrangle_path not in sys.path:
    sys.path.insert(0, wrangle_path)
    
from stait.wrangling import hololens2 as hl
from stait.wrangling.general import dict_to_stait

# %%
dir_level00 = 'E:/scratch/2-24/level00/'
dir_level01 = 'E:/scratch/2-24/level01/'

resample_rate = 1e3
time_scaler = 1e3

# %% Loop through runs, process dyad
list_run = next(os.walk(dir_level00))[1]

for run in list_run:
    # dir for this run
    dir_run = os.path.join(dir_level00, run)
    
    # Convert data to level01
    df_level01 = hl.level00_to_level01_dyad(dir_run, resample_rate, time_scaler, exclude=['hands_left','hands_right'])
    
    # Write wrangled data to .pqt and .json files
    for sub in df_level01.keys():
        dir_sub = os.path.join(dir_level01, run, sub)
        if not os.path.exists(dir_sub):
            os.makedirs(dir_sub)
        
        dict_to_stait(df_level01[sub], dir_sub)