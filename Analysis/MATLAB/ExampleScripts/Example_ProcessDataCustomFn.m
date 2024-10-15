%% Example_ProcessDataCustomFn.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Clear Workspace
close all
clear
clc

%% Set Paths
% Set path the STAIT Analysis
path_stait = '';

% Add STAIT Analysis and its subfolders to the MATLAB path. This will allow
% MATLAB to use all STAIT Analysis code.
addpath(genpath(path_stait))

path_level01 = '';

fname_head = [path_level01, 'headData'];

%% Running a user-defined function on data
% When testing new time-series data processing methods, it is possible to
% apply user-defined functions to TimeSeries. Using .pipe allows for
% user-defined functions to be chained similar to built-in methods.

% Load Head Tracking Data from file:
head_orig = TimeSeries.read_stait(fname_head);

% Process data with a combination of built-in and user-defined functions
head_proc = head_orig.resample(200) ...
                     .derivative() ...
                     .pipe(@smooth_vel, 51) ...
                     .derivative();

%%
function new_ts = smooth_vel(ts, win_length)
    % Select Data to process
    col_names = ts.Data.Properties.VariableNames;
    col_names(strcmp(col_names, 'time')) = [];
    Data = ts.Data;
    
    % Process Data
    smooth_data = Data{:,col_names};
    smooth_data = abs(smooth_data);
    smooth_data = sgolayfilt(smooth_data, 2, win_length);
    Data{:,col_names} = smooth_data;

    % Copy ts into a new TimeSeriesBuilder, replace .Data with processed
    % data, build new TrackerData
    new_ts = TimeSeriesBuilder.copy(ts) ...
                              .add_Data(Data) ...
                              .build(@TrackerData);

end

