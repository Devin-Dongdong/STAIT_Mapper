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
path_gaze = 'C:\Users\mnonte\data\STRIKE\Study\level01\S07\vr_gaze_main';

%% Load Gaze Data
gaze = GazeOriginSeries.read_stait(path_gaze) ...
                       .pipe(@process.resample, 200);

%% (Optional) Slice Data to Region of Interest
time_win = [1500, 1560] * gaze.Metadata.Timescaler;
gaze = gaze.slice_time(time_win(1), time_win(2));

%% Detect Gaze Events
min_duration = [];
max_duration = 100;
min_velocity = -inf;
max_velocity = inf;
threshold = 50;

median_filt_order = 101;
sg_filt_length = 21;

gaze_shift_events = detect.gaze_saccade(gaze, min_duration, ...
    max_duration, min_velocity, max_velocity, threshold, ...
    median_filt_order, sg_filt_length);

%% Add the Derivative of Horizon Angles for Visualization
gaze = gaze.pipe(@add_gaze_shift_mag) ...
           .pipe(@process.add_azieli) ...
           .pipe(@process.median_filt, median_filt_order, ...
                 'ColumnsToProcess', {'azimuth', 'elevation'}) ...
           .pipe(@process.derivative, 'ColumnsToProcess', {'azimuth', ...
                 'elevation'});

%% Visualize
figure
plot(gaze.Data.time / gaze.Metadata.Timescaler, ...
     gaze.Data.azimuth, 'k');
hold on
plot(gaze.Data.time / gaze.Metadata.Timescaler, ...
     gaze.Data.elevation, 'r');
xline(gaze_shift_events.start_time / gaze.Metadata.Timescaler, 'b')
hold off
grid on

%% Visualize
figure
plot(gaze.Data.time / gaze.Metadata.Timescaler, ...
     abs(gaze.Data.gaze_shift_rate), 'k');
hold on
xline(gaze_shift_events.start_time / gaze.Metadata.Timescaler, 'r')
hold off
grid on

%% Functions
function ts_processed = add_gaze_shift_mag(ts)
    Data = ts.Data;
    gaze_dir = [Data.direction_x, Data.direction_y, Data.direction_z];
    idx_nan = any(isnan(gaze_dir),2);
    gaze_dir(idx_nan,:) = interp1(Data.time(~idx_nan), gaze_dir(~idx_nan,:), Data.time(idx_nan));
    gaze_dir = fillmissing(gaze_dir, 'previous');

    gaze_dir = gaze_dir./vecnorm(gaze_dir,2, 2);
    delta_theta = acosd(dot(gaze_dir(1:end-1,:), gaze_dir(2:end,:),2));
    gaze_shift_rate = [nan; delta_theta ./ diff(Data.time / ts.Metadata.Timescaler)];
    gaze_shift_rate(idx_nan,:) = nan;
    Data.gaze_shift_rate = gaze_shift_rate;

    DataAttributes = ts.DataAttributes;
    IsMissing = ts.IsMissing;
    IsAnomalous = ts.IsAnomalous;

    DataAttributes.gaze_shift_rate = {'deg/s'; 'linear'; [-inf inf]};
    IsMissing.gaze_shift_rate = idx_nan;
    IsAnomalous.gaze_shift_rate = false(height(IsAnomalous),1);

    ts_builder = TimeSeriesBuilder.copy(ts);
    ts_builder = ts_builder.add_Data(Data);
    ts_builder = ts_builder.add_DataAttributes(DataAttributes);
    ts_builder = ts_builder.add_IsMissing(IsMissing);
    ts_builder = ts_builder.add_IsAnomalous(IsAnomalous);

    ts_processed = ts_builder.build();
end