%% detectGazeShifts.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte  

function [start_time, stop_time, start_idx, stop_idx, rotational_velocity] = core_detect_gaze_shifts(gaze_direction, time, min_event_duration, max_event_duration, initial_threshold, median_filt_order, sg_filt_order)

%% Check for optional inputs, set to default values if not specified
if ~exist('min_event_duration', 'var')
    min_event_duration = 0.020;
end

if ~exist('max_event_duration', 'var')
    max_event_duration = 0.300;
end

if ~exist('median_filt_order', 'var')
    median_filt_order = [];
end

if ~exist('sg_filt_order', 'var')
    sg_filt_order = [];
end

%%
% Determine Sample Rate
sample_rate = mode(1./diff(time));

% Apply Median Filter
if ~isempty(median_filt_order)
    gaze_direction = medfilt1(gaze_direction, 2*floor((cfg.medLength*sample_rate)/2) + 1);
end

% Compute change in angle
delta_omega = real(acosd(dot(gaze_direction(1:end-1,:), gaze_direction(2:end,:),2)));

% Compute rotational velocity
% eyeVel = [zeros(1,3); diff(eyeUV)./diff(time)];
rotational_velocity = [0; delta_omega./diff(time)];

rotational_velocity = abs(rotational_velocity);

% Apply Savitzky-golay filter % FIXME - check if abs is needed first
if ~isempty(sg_filt_order)     
    rotational_velocity = sgolayfilt(rotational_velocity, 2, 2*floor((cfg.sgLength*sample_rate)/2) + 1);
end

% Detect rotation events
[start_time, stop_time, start_idx, stop_idx] = detect_parabolic_events(rotational_velocity, time, min_event_duration, max_event_duration, initial_threshold);

end
