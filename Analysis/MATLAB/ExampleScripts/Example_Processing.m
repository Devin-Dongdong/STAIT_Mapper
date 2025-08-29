%% Example_Processing.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Add STAIT to path if not already on path
path_stait = 'C:\Users\mnonte\Documents\MATLAB\STAIT\';
addpath(genpath(path_stait))

%% NEW - The following line add the 'processing' namespace to the path. To
% do this, the parent folder of '+processing' must be on the path. Note
% that you cannot add subfolders of a namespace folder such as processing
% to the path. The '.*' following 'processing' indicates that all functions
% contained within processing will be added to the namespace.
% The use of namespaces helps avoid conflicts/collisions in function names.

import processing.*

%% Load Data
path_level01 = 'C:\Users\mnonte\data\STRIKE\Study\level01\S00';
head = TrackerSeries.read_stait(fullfile(path_level01, 'vr_head'));

%% Apply the 'apply_resample' function to the data. All functions in the
% Processing namespace will use a format: TimeSeries and arguments in,
% TimeSeries out. here we are using the 'head' TrackerSeries and providing
% a new sample rate argument.
head_resampled = apply_resample(head, 200);

%% Chain functions with .pipe
% The .pipe method can be used when several functions must be applied to
% data.

head_resampled = head.pipe(@apply_resample, 200) ...
                     .pipe(@add_azieli);

