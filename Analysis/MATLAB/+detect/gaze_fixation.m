function fixation_events = gaze_fixation(gaze)
%% gaze_fixation
% Applies an adaptive velocity threshold method to GazeOriginSeries to
% detect the onset and offset Times 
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

% Detect stationary events
[start_time, stop_time, start_idx, stop_idx] = ...
    detect_stationary_events(rotational_velocity, time_s, ...
    min_duration / time_scaler, max_duration / time_scaler, ...
    threshold);

% Scale Start and Stop times back to seconds
start_time = start_time * time_scaler;
stop_time  = stop_time * time_scaler;

%% Construct Events Table
% Construct an event table to store Fixation start and stop times
n_row = length(start_time);
type = repmat({'fixation'}, n_row,1);
fixation_events = table(start_time, stop_time, type);

end