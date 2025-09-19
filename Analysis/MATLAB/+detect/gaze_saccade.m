function saccade_events = gaze_saccade(gaze, min_duration, max_duration, ...
    min_velocity, max_velocity, threshold, median_filt_order, sg_filt_length)
%% gaze_saccade
% Applies an adaptive velocity threshold method to GazeOriginSeries to
% detect the onset and offset times of saccades
% Inputs:
%   gaze: GazeOriginSeries containing gaze direction unit vector
%   min_duration: Minimum duration (in ms) allowed for a saccade - detected
%       saccades below this threshold will be removed (default: 20ms)
%   max_duration: Maximum duration (in ms) allowed for a saccade - detected
%       saccades above this threshold will be removed (default: 300ms)
%   min_velocity: Minimum velocity threshold - after saccade detection is
%       performed, saccades with a max velocity below this threshold will
%       be removed (default: 50deg/s)
%   max_velocity: maximum velocity threshold - after saccade detection is
%       performed, saccades with a max velocity above this threshold will
%       be removed (default: 300deg/s)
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

%% Check Inputs
if ~isa(gaze, 'GazeOriginSeries')
    error('gaze input must be a GazeOriginSeries')
end

if ~exist('min_duration', 'var') || isempty(min_duration)
    min_duration = 20;
end

if ~exist('max_duration', 'var') || isempty(max_duration)
    max_duration = 300;
end

if ~exist('min_velocity', 'var') || isempty(min_velocity)
    min_velocity = 50;
end

if ~exist('max_velocity', 'var') || isempty(max_velocity)
    max_velocity = 700;
end

if ~exist('threshold', 'var') || isempty(threshold)
    threshold = 50;
end

if ~exist('median_filt_order')
    median_filt_order = [];
end

if ~exist('sg_filt_length')
    sg_filt_length = [];
else
    if ~license('test', 'signal_toolbox')
        warning('Signal Processing Toolbox not detected. Disabling Savitsky-Golay filter.')
        sg_filt_length = [];
    end
end

%% Run Core Detection Algorithm to Obtain Start/Stop Times
% Get required data from GazeOriginSeries
gaze_direction = [gaze.Data.direction_x, ...
                  gaze.Data.direction_y, ...
                  gaze.Data.direction_z];

time_scaler = gaze.Metadata.Timescaler;
time_s = gaze.Data.time / time_scaler;

% Apply Median Filter
if ~isempty(median_filt_order)
    gaze_direction = medfilt1(gaze_direction, median_filt_order);
end

% Ensure gaze_direction is still a unit vector
gaze_direction = gaze_direction./vecnorm(gaze_direction,2,2);

% Compute change in angle
delta_omega = real(acosd(dot(gaze_direction(1:end-1,:), gaze_direction(2:end,:),2)));

% Compute rotational velocity
% eyeVel = [zeros(1,3); diff(eyeUV)./diff(time)];
rotational_velocity = [nan; delta_omega./diff(time_s)];

rotational_velocity = abs(rotational_velocity);

% Optional Savitzky-golay
if ~isempty(sg_filt_length)     
    rotational_velocity = sgolayfilt(rotational_velocity, 2, sg_filt_length);
end

% Detect rotation events
[start_time, stop_time, start_idx, stop_idx] = ...
    detect_parabolic_events(rotational_velocity, time_s, ...
    min_duration / time_scaler, max_duration / time_scaler, ...
    threshold);

% Scale Start and Stop times back to seconds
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
max_vel = nan(length(start_idx),1);
median_velocity = nan(length(start_idx),1);
for i = 1:length(start_idx)
    vel_slice = rotational_velocity(start_idx(i):stop_idx(i));
    max_vel(i) = max(abs(vel_slice));
    median_velocity(i) = nanmedian(vel_slice);
end 

mean_velocity = saccade_length ./ (duration/time_scaler);

%% Construct Events Table
type = repmat({'saccade'}, length(start_time),1);
saccade_events = table(start_time, stop_time, type, duration, ...
    saccade_length, max_vel, mean_velocity, median_velocity);

% Remove invalid saccades based on velocity threshold
idx_invalid = (saccade_events.max_vel < min_velocity) | ...
              (saccade_events.max_vel > max_velocity);

saccade_events(idx_invalid,:) = [];

% Rename Columns
saccade_events = renamevars(saccade_events, {'duration', ...
    'saccade_length', 'max_vel'}, {'duration_ms', 'length_deg', ...
    'max_velocity'});

end