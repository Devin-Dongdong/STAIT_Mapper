%% Example_ProcessData.m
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

%% Running a data processing method
% TimeSeries objects have methods that simplify data processing. Every
% TimeSeries data processing method will return a new TimeSeries instance
% containing the processed data.

% Load Head Tracking Data from file:
head_orig = TrackerData.read_stait(fname_head);

% Create a new copy of head_orig that has been resampled to 200Hz:
head_resampled = head_orig.resample(200);

% Plot the same column of both timeseries to visualize equivalence:
figure
plot(head_orig.Data.time, head_orig.Data.location_x, 'k')
hold on
plot(head_resampled.Data.time, head_resampled.Data.location_x, 'r--')
hold off
grid on
xlabel('Experiment Time (ms)')
ylabel('X Location (cm)')
legend({'Original Data', 'Resampled Data'})

%% Running multiple data processing methods - Create multiple copies
% Since Processing methods return a new TimeSeries instance, the new
% instance can run additional processing on the data. Notice that in the
% following code, a new copy of the data is generated with each step. This
% can be useful while developing a processing pipeline because it enables
% you to compare different copies of the data after each step is performed.
% It should be noted that when a processing pipeline is finalized, this
% practice is not recommended as it uses up more memory than is necessary
% to store copies of the data that may not be re-used in the rest of the
% script. The next example will demonstrate a more memory-efficient and
% preferred method for applying multiple processing steps to the same
% dataset.

% Load Head Tracking Data from file:
head_orig = TrackerData.read_stait(fname_head);

% Create a new copy of head_orig that has been resampled to 200Hz:
head_resampled = head_orig.resample(200);

% Create a new copy of head_resampled that contains the derivative of head
% data
head_resampled_derivative = head_orig.derivative();

%% Running multiple data processing methods - Chaining
% TimeSeries data processing methods always return a new TimeSeries object.
% This allows for "chaining" of methods as new methods can be run on the
% returned object:

% Load Head Tracking Data from file:
head_orig = TrackerData.read_stait(fname_head);

% Create a new copy of head_orig, remove location columns, resample
% remaining data to 200Hz, and compute the first time derivative
head_proc = head_orig.drop({'location_x', 'location_y', 'location_z'}).resample(200).derivative();

%%
% When many methods are applied, readibility can be improved by adding each
% method on a new line:
head_proc = head_orig.drop({'location_x', 'location_y', 'location_z'}) ...
                     .resample(200) ...
                     .derivative();

