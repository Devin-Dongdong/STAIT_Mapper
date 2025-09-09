function saccade_events = gaze_saccade(gaze, min_duration, max_duration, ...
    threshold, median_filt_order, sg_filt_length)
%% gaze_saccade
% Applies an adaptive velocity threshold method to GazeOriginSeries to
% detect the onset and offset times of saccades
% Inputs:
%   gaze: GazeOriginSeries containing gaze direction unit vector
%   min_duration: Minimum duration (in ms) allowed for a saccade - detected
%       saccades below this threshold will be removed (default: 20ms)
%   max_duration: Maximum duration (in ms) allowed for a saccade - detected
%       saccades above this threshold will be removed (default: 300ms)
%   threshold: Optional initial threshold to use in adaptive threshold 
%       saccade detection. (default: 50deg/s)
%   median_filt_order: Specifies order for an optiomal median filter. This 
%       is applied to the gaze direction data prior to computation of the 
%       gaze velocity. If no value is provided or if [] is provided, the 
%       median filter will not be applied.
%   sg_filt_length: Specifies length (in samples) of an optional
%       second-order Savitsky-Golay filter. This is applied to the gaze
%       velocity data to smooth peaks. If no value is provided or if [] is
%       provided, the Savitsky-Golay filter will not be applied.
%
%   Example 1:
%       saccade_events = detect.gaze_saccade(gaze);
%
%   Example 2:
%       saccade_events = detect.gaze_saccade(gaze, [], [], [], 501, 101);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte

%% Parse Inputs
if ~exist('min_duration', 'var') || isempty(min_duration)
    min_duration = 20;
end

if ~exist('max_duration', 'var') || isempty(max_duration)
    max_duration = 300;
end

if ~exist('threshold', 'var') || isempty(threshold)
    threshold = 50;
end

if ~exist('median_filt_order')
    median_filt_order = [];
end

if ~exist('sg_filt_length')
    sg_filt_length = [];
end

%% Run Core Detection Algorithm to Obtain Start/Stop Times
gaze_direction = [gaze.Data.direction_x, ...
                  gaze.Data.direction_y, ...
                  gaze.Data.direction_z];

time_scaler = gaze.Metadata.Timescaler;
time = gaze.Data.time;

[start_time, stop_time, start_idx, stop_idx, rotational_velocity] = ...
    core_detect_gaze_shifts(gaze_direction, time ./ time_scaler, ...
    min_duration ./ time_scaler, max_duration ./ time_scaler, threshold, ...
    median_filt_order, sg_filt_length);

start_time = start_time * time_scaler;
stop_time  = stop_time * time_scaler;

%% Compute Standard Saccade Measures
% Duration
duration = stop_time - start_time;

% Saccade Length in Deg
start_direction = gaze_direction(start_idx,:);
stop_direction = gaze_direction(stop_idx,:);

saccade_length = abs(acosd(dot(start_direction, stop_direction,2)));

% Velocity Measures
max_velocity = nan(length(start_idx),1);
median_velocity = nan(length(start_idx),1);
for i = 1:length(start_idx)
    vel_slice = rotational_velocity(start_idx(i):stop_idx(i));
    max_velocity(i) = max(vel_slice);
    median_velocity(i) = nanmedian(vel_slice);
end

%% Construct Events Table
    type = repmat({'saccade'}, length(start_time),1);
    saccade_events = table(start_time, stop_time, type, duration, ...
        saccade_length, max_velocity, median_velocity);
end