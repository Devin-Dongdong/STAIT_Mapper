%% Example_DetectGazeShift.m
% In this example, we demonstrate how to use the gaze_saccade function from
% the Detect namespace to detect saccade events
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte

%% Add STAIT to path if not already on path
path_stait = 'C:\Users\mnonte\Documents\MATLAB\STAIT\';
addpath(genpath(path_stait))

%% Clean Up Workspace
close all
clear
clc

%% Set path to example data
path_gaze = 'C:\Users\mnonte\data\STAIT\example_data\Strike\level01\vr_gaze_main';

%% Load Gaze Data
% Load gaze data as a GazeOriginSeries object. Use pipe to chain the
% resample process with the load operation. Here we will resample to 200Hz
% to reduce processing time.

gaze = GazeOriginSeries.read_stait(path_gaze) ...
                       .pipe(@process.resample, 200);

%% (Optional) Slice Data to Region of Interest
% Visualizing saccade events in long recordings can be difficult due to the
% high number of saccades that need to be drawn on plots. For this example
% we will just look at a segment of data. If you are using the STRIKE
% example data, the window of time has a region with easy to visualize gaze
% shifts. If you are using a different dataset - you may want to comment
% out this line first, identify a region you want to analyze, update the
% time boundaries, and re-run the script.
time_win = [170, 185] * gaze.Metadata.Timescaler;
gaze = gaze.slice_time(time_win(1), time_win(2));

%% Detect Gaze Events
% Functions in the detect namespace follow a common pattern: they receive
% one or more TimeSeries as input, and return a table containing a set of
% events. All event tables will contain columns for start_time, stop_time,
% and type (string or numeric label for each event). In the future, STAIT
% may implement an Event Class that implements common methods for analyzing
% event data and enforces the event table structure.
% 
% We will use the detect function 'gaze_saccade' to identify gaze shifts in
% the loaded eye-tracking data. Check the comment block at the top of that
% function for full information on parameter units and default values
min_duration = []; % use default min duration
max_duration = 100; % ms
min_velocity = -inf; % set no limit on velocity
max_velocity = inf; % set no limit on velocity
threshold = 50; % deg/s

median_filt_order = 101; % samples
sg_filt_length = []; % do not use sg filt

% Functions in the detect namespace will accept one or more TimeSeries
% objects, followed by any input parameters implemented in the detection
% algorithm
gaze_shift_events = detect.gaze_saccade(gaze, min_duration, ...
    max_duration, min_velocity, max_velocity, threshold, ...
    median_filt_order, sg_filt_length);

%% Process Gaze for Visualization
% The saccade detection algorithm performs additional processing steps on
% the gaze data to help identify gaze shifts. Since these copies of the
% data only exist in the scope of the detection function, we will not see
% those changes reflected in the original data. To aid in visualization, we
% apply some basic processing steps here:
gaze = gaze.pipe(@process.add_azieli) ...
           .pipe(@process.median_filt, median_filt_order, ...
                 'ColumnsToProcess', {'azimuth', 'elevation'});
gaze_p = gaze.pipe(@process.derivative, 'ColumnsToProcess', {'azimuth', ...
                 'elevation'});

%% Visualize
figure
tiledlayout(2,1,'TileSpacing', 'tight')
nexttile
plot(gaze.Data.time / gaze.Metadata.Timescaler, ...
     gaze.Data.azimuth, 'k');
hold on
plot(gaze.Data.time / gaze.Metadata.Timescaler, ...
     gaze.Data.elevation, 'r');
xline(gaze_shift_events.start_time / gaze.Metadata.Timescaler, 'b')
ylabel('Angle (deg)')
legend({'Azimuth', 'Elevation'})
ylim([-180 180])
set(gca, 'ytick', -180:60:180, 'xtick', [])
hold off
grid on

nexttile
plot(gaze_p.Data.time / gaze_p.Metadata.Timescaler, ...
     gaze_p.Data.azimuth, 'k');
hold on
plot(gaze_p.Data.time / gaze_p.Metadata.Timescaler, ...
     gaze_p.Data.elevation, 'r');
xline(gaze_shift_events.start_time / gaze_p.Metadata.Timescaler, 'b')
ylabel('Rotational Velocity (deg/s)')
hold off
grid on
xlabel('Time (s)')
ylim([-1000 1000])
set(gca, 'ytick', -1000:250:1000)
