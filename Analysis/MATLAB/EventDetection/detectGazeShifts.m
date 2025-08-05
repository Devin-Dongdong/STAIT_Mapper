%% detectGazeShifts.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte  

function [startTime, stopTime, velMag] = detectGazeShifts(eyeUV, time, cfg)

%%
% Determine Sample Rate
srate = mode(1./diff(time));

% Apply Median Filter
if cfg.applyMed
    eyeUV = medfilt1(eyeUV, 2*floor((cfg.medLength*srate)/2) + 1);
end

% Compute change in angle
delta_omega = real(acosd(dot(eyeUV(1:end-1,:), eyeUV(2:end,:),2)));

% Compute rotational velocity
% eyeVel = [zeros(1,3); diff(eyeUV)./diff(time)];
eyeVel = [0; delta_omega./diff(time)];

velMag = abs(eyeVel);

% Apply Savitzky-golay filter % FIXME - check if abs is needed first
if cfg.applySG        
    velMag = sgolayfilt(velMag, 2, 2*floor((cfg.sgLength*srate)/2) + 1);
end

% Compute velocity magnitude
% velMag = NaN(length(eyeVel),1);
% for i = 1:length(eyeVel)
    % velMag(i) = norm(eyeVel(i,:));
% end

% Compute velocity magnitude
% velMag = rad2deg(velMag);

% Detect rotation events
[startTime, stopTime] = detectVelocityEvents(velMag, time, cfg.minEventDuration, cfg.maxEventDuration, cfg.velThresh);

end
