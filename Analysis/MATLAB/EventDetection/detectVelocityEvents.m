%% detectVelocityEvents.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte

%%
function [startTimes, stopTimes, eventOnsetIdx, eventOffsetIdx] = detectVelocityEvents(velMag, time, minEventDuration, maxEventDuration, velThresh)
%% detectVelocityEvents.m
% Inputs
% velMag - magnitude of velocity waveform
% times - timestamps
% velThresh - option to set initial velocity threshold
% minEventDuration - minimum time (in s) between event onset and offset -
% used to throw out false positives

%% Get initial estimate of event onset, offset
idxOnset = [];
idxOffset = [];
eventOnsetIdx = [];
eventOffsetIdx = [];
idxAboveThresh = velMag >= velThresh; 
idxOnset  = find([0; diff(idxAboveThresh)] == 1);
idxOffset = find([0; diff(idxAboveThresh)] == -1);

if ~isempty(idxOnset) && ~isempty(idxOffset)
% Discard improper matches due to starting above thresh or ending above
% thresh
if idxOffset(1) < idxOnset(1)
    idxOffset(1) = [];
end
if idxOnset(end) > idxOffset(end)
    idxOnset(end) = [];
end

%% Get exact onsets for each possible onset    
eventOnsetIdx  = nan(1, length(idxOnset));
eventOffsetIdx = nan(1, length(idxOffset));
eventDur       = nan(1, length(idxOffset));
invalidIdx     = false(1, length(idxOffset));

for i = 1:length(idxOnset)
    eventOnsetIdx(i)  = getEventOnset(velMag, idxOnset(i), velThresh);
    eventOffsetIdx(i) = getEventOffset(velMag, idxOffset(i), velThresh);
    if ~(isnan(eventOnsetIdx(i)) || isnan(eventOffsetIdx(i)))
        % Check if event is too short
        eventDur(i) = time(eventOffsetIdx(i)) - time(eventOnsetIdx(i));
        if (eventDur(i) < minEventDuration) || (eventDur(i) > maxEventDuration)
            invalidIdx(i) = true;
        end
    else
        invalidIdx(i) = true;
    end
end

eventOnsetIdx(invalidIdx) = [];
eventOffsetIdx(invalidIdx) = [];
eventDur(invalidIdx) = [];

startTimes = time(eventOnsetIdx);
stopTimes = time(eventOffsetIdx);

end

end

%% Functions
function eventOnset = getEventOnset(velAmp,startIdx,saccadeOnsetThresh)
    % If first point is a possible saccade, there is no way to determine if
    % this is truly the start of a saccade
    if startIdx == 1
        eventOnset = NaN;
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
            eventOnset = tempI;
            minFound = true;
        elseif tempI <= 2
            eventOnset = NaN;
            minFound= true;
        else
            tempI = tempI-1;
        end    
    end    
end

function eventOffset = getEventOffset(velAmp,startIdx,saccadeOffsetThresh)
    % If last point is a possible saccade offset, there is no way to determine if
    % this is truly the end of a saccade
    if startIdx == length(velAmp)
        eventOffset = NaN;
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
            eventOffset=tempI;
            minFound = true; %should probably change this to return as well
        elseif isnan(prevVal) || isnan(thisVal) || tempI==length(velAmp)-1
            eventOffset = NaN;
            minFound = true;
        else
            tempI = tempI+1;
        end    
    end
end  