function [start_times, stop_times, idx_onset, idx_offset] = detect_parabolic_events(x, time, min_event_duration, max_event_duration, initial_thresh)
%% detect_parabolic_events.m
% Function designed to detect the onset and offset of events characterized
% by a parabolic increase/decrease in value. This can be used to detect
% movements when the input is a velocity magnitude. This uses an adaptive
% threshold method. A preliminary threshold is used to first identivy
% potential parabolic events. For each event, the algorithms steps backward
% from the first point and forward from the last point to identify the
% inflection point. This is used to determine the onset/offset of each
% event. It is recommended that data be smoothed prior to use of this
% function as noise can interfere with detection of the inflection point.
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte
%
% Inputs
% x - 1d time-series data under analysis
% time - timestamps - units are up to the user, but must match units for
% min_event_duration, max_event_duration
% velThresh - option to set initial velocity threshold
% min_event_duration - minimum time between event onset and offset -
% used to throw out false positives - Unit of measure must match what is
% used in time
% max_event_duration - maximum time between event onset and offset -
% Unit of measure must match what is used in time

%% Handle Inputs


%% Get initial estimate of event onset, offset
idx_onset = [];
idx_offset = [];
idx_above_thresh = x >= initial_thresh; 
initial_idx_onset  = find([0; diff(idx_above_thresh)] == 1);
initial_idx_offset = find([0; diff(idx_above_thresh)] == -1);

if ~isempty(initial_idx_onset) && ~isempty(initial_idx_offset)
% Discard improper matches due to starting above thresh or ending above
% thresh
if initial_idx_offset(1) < initial_idx_onset(1)
    initial_idx_offset(1) = [];
end
if initial_idx_onset(end) > initial_idx_offset(end)
    initial_idx_onset(end) = [];
end

%% Get exact onsets for each possible onset    
idx_onset  = nan(1, length(initial_idx_onset));
idx_offset = nan(1, length(initial_idx_offset));
event_duration  = nan(1, length(initial_idx_offset));
idx_invalid     = false(1, length(initial_idx_offset));

for i = 1:length(initial_idx_onset)
    idx_onset(i)  = get_event_onset(x, initial_idx_onset(i), initial_thresh);
    idx_offset(i) = get_event_offset(x, initial_idx_offset(i), initial_thresh);
    if ~(isnan(idx_onset(i)) || isnan(idx_offset(i)))
        % Check if event is too short
        event_duration(i) = time(idx_offset(i)) - time(idx_onset(i));
        if (event_duration(i) < min_event_duration) || (event_duration(i) > max_event_duration)
            idx_invalid(i) = true;
        end
    else
        idx_invalid(i) = true;
    end
end

idx_onset(idx_invalid) = [];
idx_offset(idx_invalid) = [];
event_duration(idx_invalid) = [];

start_times = time(idx_onset);
stop_times = time(idx_offset);

end

end

%% Functions
function event_onset = get_event_onset(velAmp,startIdx,saccadeOnsetThresh)
    % If first point is a possible saccade, there is no way to determine if
    % this is truly the start of a saccade
    if startIdx == 1
        event_onset = NaN;
        return
    end
    
    % Move left until below saccadeOnsetThreshold (or you hit a Nan)
    tempI=startIdx;
    while (velAmp(tempI) < saccadeOnsetThresh) && (tempI > 2)  
        tempI = tempI-1;
    end

    % Move left until you are at a minimum that is also below the saccadeOnsetThreshold
    minFound= false;

    while ~minFound
        prevVal = velAmp(tempI-1);
        thisVal = velAmp(tempI);
        nextVal=velAmp(tempI+1);
        
        if (prevVal >= thisVal) && (thisVal < nextVal)
            event_onset = tempI;
            minFound = true;
        elseif tempI <= 2
            event_onset = NaN;
            minFound= true;
        else
            tempI = tempI-1;
        end    
    end    
end

function event_offset = get_event_offset(velAmp,startIdx,saccadeOffsetThresh)
    % If last point is a possible saccade offset, there is no way to determine if
    % this is truly the end of a saccade
    if startIdx == length(velAmp)
        event_offset = NaN;
        return
    end
    
    % Move right until below saccadeOnsetThreshold
    tempI=startIdx;
    while (velAmp(tempI) >= saccadeOffsetThresh) && (tempI < length(velAmp)-1)  
        tempI=tempI+1;
    end
    
    % Move right until minimum reached
    minFound= false;
    while ~minFound
        prevVal=velAmp(tempI-1);
        thisVal=velAmp(tempI);
        nextVal=velAmp(tempI+1);
        
        if (prevVal >= thisVal) && (thisVal < nextVal) %&& velAmp(tempI)<saccadeOffsetThresh
            event_offset=tempI;
            minFound = true; %should probably change this to return as well
        elseif isnan(prevVal) || isnan(thisVal) || tempI==length(velAmp)-1
            event_offset = NaN;
            minFound = true;
        else
            tempI = tempI+1;
        end    
    end
end  