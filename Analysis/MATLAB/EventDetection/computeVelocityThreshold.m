%% computeVelocityThreshold.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte

%%
function peakVelocityThreshold = computeVelocityThreshold(gazeVelocity, initialThreshold, minIterativeDiff)
%{
Uses methods described in 
(NH) Nyström, M., & Holmqvist, K. (2010). An adaptive algorithm for fixation, saccade, and glissade detection in eyetracking data. Behavior research methods, 42(1), 188-204.
to iterarively determine the velocity threshold for a saccade in gaze data
INPUTS
    gazeVelocity: (1xN double array, preferably in degrees/second, adjust oiptional inputs for alternate units) velocity of the eye
Optional Inputs *unless gazeVelocity is not in degrees/sec then the below values are crucial to change*
    'initialThreshold': (default 200 degrees/s, set somewhere in range 100 - 300) the initial velocity threshold to start at, (choice is not critical so long as there are saccades with peak velocities reaching this threshold)
    'minIterativeDiff': (default 1 degree/s) minimum difference between peak velocity thresholds calculated at each iteration (this determines when to stop iterating)
OUTPUTS
    peakVelocityThreshold: average +6sigma of all velocities lower than this value TODO: figure out a description for this... 
    
%}
    %% Set optional inputs if not provided
    if nargin < 3
        minIterativeDiff = 1;
        if nargin < 2
            initialThreshold = 200;
        end
    end

    %% Iteratively Determine Velocity Threshold        
    prevThresh = initialThreshold + 10;%set this greater than thisThresh just so we enter the while loop
    thisThresh = initialThreshold;
    
    while abs(prevThresh-thisThresh) >= minIterativeDiff
        
        prevThresh=thisThresh;
        
        %update threshold using methods described by NH
        notPkPts = gazeVelocity(gazeVelocity < thisThresh);
%         avg = mean(notPkPts,'omitnan');
%         sigma = std(notPkPts,'omitnan');
        avg = nanmedian(notPkPts);
        sigma = iqr(notPkPts)/2;
        
        thisThresh = avg + 6*sigma;
                
    end
    
    peakVelocityThreshold = thisThresh;
    
end
