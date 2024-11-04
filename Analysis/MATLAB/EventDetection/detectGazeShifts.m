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

function filtered_data = win_sinc(data,fs,fc,N)

if nargin<3
    % Parameters
    fs = 1000;               % Sampling frequency in Hz
    fc = 100;                % Cut-off frequency in Hz
    N = 101;                 % Filter length (order + 1), choose odd for symmetry
end

%windowed sinc filter
n = (-(N-1)/2 : (N-1)/2); % Symmetric index around zero
h = sinc(2 * fc / fs * n); % Ideal sinc filter impulse response
window = hamming(N)';      % Hamming window 
h = h .* window;           % Apply window to the sinc function
h = h / sum(h);            % Normalize filter to have unity gain (no gain on output)

% Check and handle NaN or Inf values
if any(~isfinite(data))
    data(~isfinite(data)) = 0; % Replace NaNs/Infs with zeros
end

filtered_data = filtfilt(h, 1, data);

end