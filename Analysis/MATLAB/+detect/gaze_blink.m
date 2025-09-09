function blink_events = gaze_blink(gaze, min_duration, max_duration)
%% gaze_blink
% Detects blinks by identifying the start and stop times of missing gaze 
% data.
% Inputs:
%   gaze: GazeOriginSeries containing gaze direction unit vector
%   min_duration: Minimum duration (in ms) allowed for a saccade - detected
%       saccades below this threshold will be removed (default: 10ms)
%   max_duration: Maximum duration (in ms) allowed for a saccade - detected
%       saccades above this threshold will be removed (default: 3000ms)
%
% Example 1:
%   blink_events = detect.gaze_blink(gaze);
% 
% Example 2:
%   blink_events = detect.gaze_blink(gaze, [], 1000);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

%% Check Inputs
if ~isa(gaze, 'GazeOriginSeries')
    error('gaze input must be a GazeOriginSeries')
end

if ~istable(gaze.IsMissing) 
    error('gaze input must contain a valid IsMissing table')
else
    if ~all(ismember({'location_x', 'location_y', 'location_z', 'direction_x', 'direction_y', 'direction_z'}, gaze.IsMissing.Properties.VariableNames))
        error('Location and Direction data are missing from GazeOriginSeries.IsMissing')
    end
end

if ~exist('min_duration', 'var') || isempty(min_duration)
    min_duration = 10;
end

if ~exist('max_duration', 'var') || isempty(max_duration)
    max_duration = 3e3;
end

%% Perform Blink Detection
time_ms = double(gaze.time);

% Get indices for non-missing data and compute time gaps (blinks)
gaze_missing_ix = (~gaze.IsMissing.location_x & ~gaze.IsMissing.location_y & ~gaze.IsMissing.location_z) & ...
                  (gaze.IsMissing.direction_x & gaze.IsMissing.direction_y & gaze.IsMissing.direction_z);

% Obtain start and stop times
[idx_start, idx_stop] = logic_to_start_stop(gaze_missing_ix);
start_time = time_ms(idx_start,1);
stop_time  = time_ms(idx_stop,1);

% Remove blinks that are too short or too long
duration = stop_time-start_time;
idx_remove = (duration < min_duration) | (duration > max_duration);
start_time(idx_remove,:) = [];
stop_time(idx_remove,:) = [];

% Construct Event Table
n_row = length(start_time);
type = repmat({'blink'}, n_row,1);
blink_events = table(start_time, stop_time, type);

end