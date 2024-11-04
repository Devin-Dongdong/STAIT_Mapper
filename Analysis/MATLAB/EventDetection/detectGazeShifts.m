%% detectGazeShifts.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte  

function [startTime, stopTime] = detectGazeShifts(eyeUV, time, cfg)
%% DEBUG ONLY
warning('detectGazeShifts is under development and should be used for testing purposes only.')

%%
% Determine Sample Rate
srate = mode(1./diff(time));

% Apply Median Filter
if cfg.applyMed
    eyeUV = medfilt1(eyeUV, 2*floor((cfg.medLength*srate)/2) + 1);
end

% Compute rotational velocity
eyeVel = [zeros(1,3); diff(eyeUV)./diff(time)];

% Apply Savitzky-golay filter % FIXME - check if abs is needed first
if cfg.applySG        
    eyeVel = sgolayfilt(abs(eyeVel), 2, 2*floor((cfg.sgLength*srate)/2) + 1);
end

% Apply win sinc filter
if cfg.applySinc
    addpath(genpath('C:\Users\tdang\Documents\Projects\DIESL\Toolbox\STAIT - Development\Analysis\MATLAB\Filters\'));
    eyeVel = win_sinc(abs(eyeVel),srate,cfg.sincFC,2*floor((cfg.sincLength*srate)/2)+1);
end

% Compute velocity magnitude
velMag = NaN(length(eyeVel),1);
for i = 1:length(eyeVel)
    velMag(i) = norm(eyeVel(i,:));
end

% Detect rotation events
[startTime, stopTime] = detectVelocityEvents(velMag, time, cfg.minEventDuration, cfg.maxEventDuration, cfg.velThresh);

end