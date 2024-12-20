%% detectFixationEvents.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

function [startTimes, stopTimes] = detectStationaryEvents(velMag, time, minEventDuration, maxEventDuration,velThresh)

%% detectStationaryEvents
% Inputs:
%   velMag - magnitude of velocity waveform
%   time - corresponding timestamps
%   velThresh - velocity threshold below which we consider it a fixation
%   minEventDuration - minimum duration (in s) of a valid fixation
%   maxEventDuration - maximum duration (in s) of a valid fixation
%
% Outputs:
%   startTimes - start times of detected fixation events
%   stopTimes  - stop times of detected fixation events
%   eventOnsetIdx - indices in 'time' where fixations start
%   eventOffsetIdx - indices in 'time' where fixations end

%% Identify intervals below threshold (possible fixation intervals)
idxBelowThresh = velMag <= velThresh;

% Detect transitions into and out of low velocity (fixation) states
% Onset: transition from not-fixation (0) to fixation (1)
% Offset: transition from fixation (1) to not-fixation (0)
idxOnset  = find([0; diff(idxBelowThresh)] == 1);
idxOffset = find([0; diff(idxBelowThresh)] == -1);

eventOnsetIdx = [];
eventOffsetIdx = [];
startTimes = [];
stopTimes = [];

if ~isempty(idxOnset) && ~isempty(idxOffset)
    % Ensure pairs of onsets and offsets match properly
    if idxOffset(1) < idxOnset(1)
        idxOffset(1) = [];
    end
    if ~isempty(idxOnset) && ~isempty(idxOffset) && idxOnset(end) > idxOffset(end)
        idxOnset(end) = [];
    end
    
    % If still no valid pairs, return
    if isempty(idxOnset) || isempty(idxOffset)
        return;
    end
    
    %% For each event, refine onset and offset
    nEvents = length(idxOnset);
    eventOnsetIdx = nan(1, nEvents);
    eventOffsetIdx = nan(1, nEvents);
    eventDur = nan(1, nEvents);
    invalidIdx = false(1, nEvents);
    
    for i = 1:nEvents
        % Refine the event onset and offset points
        eventOnsetIdx(i) = getFixationOnset(velMag, idxOnset(i), velThresh);
        eventOffsetIdx(i) = getFixationOffset(velMag, idxOffset(i), velThresh);
        
        % Check durations and validity
        if ~(isnan(eventOnsetIdx(i)) || isnan(eventOffsetIdx(i)))
            eventDur(i) = time(eventOffsetIdx(i)) - time(eventOnsetIdx(i));
            if (eventDur(i) < minEventDuration) || (eventDur(i) > maxEventDuration)
                invalidIdx(i) = true;
            end
        else
            invalidIdx(i) = true;
        end
    end
    
    % Remove invalid events
    eventOnsetIdx(invalidIdx) = [];
    eventOffsetIdx(invalidIdx) = [];
    eventDur(invalidIdx) = [];
    
    % Compute start/stop times
    startTimes = time(eventOnsetIdx);
    stopTimes = time(eventOffsetIdx);
    
end
end

%% Functions
function eventOnset = getFixationOnset(velAmp, startIdx, fixationThresh)
    % getFixationOnset:
    % Starting from the point where we first dipped below threshold, 
    % move left until we are sure we are at a minimal stable low-velocity point.
    
    if startIdx == 1
        eventOnset = NaN;
        return
    end
    
    % Move left until above the fixation threshold no longer holds 
    % (i.e., find where it first went below threshold)
    tempI = startIdx;
    while (velAmp(tempI) < fixationThresh) && (tempI > 2)
        tempI = tempI - 1;
    end
    
    % Now move right to find a minimum point that is below threshold
    % This ensures we pick a local minimum within the low-velocity period.
    tempI = tempI + 1; % step forward since we might have gone one step too far
    minFound = false;
    
    while ~minFound
        if tempI <= 2 || tempI >= length(velAmp)-1
            eventOnset = NaN;
            minFound = true;
        else
            prevVal = velAmp(tempI-1);
            thisVal = velAmp(tempI);
            nextVal = velAmp(tempI+1);

            if (prevVal >= thisVal) && (thisVal <= nextVal)
                eventOnset = tempI;
                minFound = true;
            else
                tempI = tempI + 1;
            end
        end
    end
end

function eventOffset = getFixationOffset(velAmp, startIdx, fixationThresh)
    % getFixationOffset:
    % Starting from the point where we rose above the threshold (ending fixation),
    % move right until we find a stable low-velocity minimum just before that boundary.
    
    if startIdx == length(velAmp)
        eventOffset = NaN;
        return
    end
    
    % Move right until we're out of the below-threshold region
    tempI = startIdx;
    while (velAmp(tempI) < fixationThresh) && (tempI < length(velAmp)-1)
        tempI = tempI + 1;
    end
    
    % Move left to find a local minimum still below threshold
    tempI = tempI - 1;
    minFound = false;
    
    while ~minFound
        if tempI <= 2 || tempI >= length(velAmp)-1
            eventOffset = NaN;
            minFound = true;
        else
            prevVal = velAmp(tempI-1);
            thisVal = velAmp(tempI);
            nextVal = velAmp(tempI+1);
            
            if (prevVal >= thisVal) && (thisVal <= nextVal) && (thisVal < fixationThresh)
                eventOffset = tempI;
                minFound = true;
            else
                tempI = tempI - 1;
            end
        end
    end
end
