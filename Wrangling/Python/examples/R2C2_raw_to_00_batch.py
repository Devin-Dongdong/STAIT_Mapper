'''
HL2_raw_to_00_batch.py
Example script that uses hololens2 tools from STAIT.wrangling to process
multiple runs from a R2C2 data collection

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
number W911QX21D0004

Contributors: Mike Nonte
'''

# %%
import os
from STAIT.wrangling import hololens2 as hl
from STAIT.wrangling.general import dict_to_stait

# %% Set Paths to raw and level01 data
dir_raw = '/raw/'
dir_00 = '/level00/'

# %% metadata and time_scaler settings
# Create metadata dict
metadata = hl.metadata_hololens()
metadata['Project'] = 'R2C2 Dyads'
metadata['Description'] = 'Test dyadic HL2 runs at R2C2'

time_scaler = 1e3

# %% Loop through runs, convert to level00, save to level00 dir
# Get list of runs
list_run = next(os.walk(dir_raw))[1]

for run in list_run:
    dir_run = os.path.join(dir_raw, run)
    
    metadata['Recording Number'] = run

    df_level00 = hl.wrangle_dyad(dir_run, metadata, time_scaler)
    
    # Write wrangled data to .pqt and .json files
    for sub in df_level00.keys():
        dir_sub = os.path.join(dir_00, run, sub)
        if not os.path.exists(dir_sub):
            os.makedirs(dir_sub)
        
        dict_to_stait(df_level00[sub], dir_sub)
    