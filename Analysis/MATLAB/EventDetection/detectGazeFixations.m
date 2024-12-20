%% detectFixationInstances.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

function [startTime, stopTime, velMag] = detectGazeFixations(eyeUV, time, cfg)

% Determine Sample Rate
srate = mode(1./diff(time));

% Apply Median Filter
if cfg.applyMed
    eyeUV = medfilt1(eyeUV, 2*floor((cfg.medLength*srate)/2) + 1);
end

% Compute Rotational Velocity
eyeVel = [zeros(1,3); diff(eyeUV)./diff(time)];

% Apply Savitzky-golay filter % FIXME - check if abs is needed first
if cfg.applySG        
    eyeVel = sgolayfilt(abs(eyeVel), 2, 2*floor((cfg.sgLength*srate)/2) + 1);
end

% Compute velocity magnitude
velMag = rad2deg(vecnorm(eyeVel,2,2));

% Detect rotation events
[startTime, stopTime] = detectStationaryEvents(velMag, time, cfg.minEventDuration, cfg.maxEventDuration, cfg.velThresh);
end