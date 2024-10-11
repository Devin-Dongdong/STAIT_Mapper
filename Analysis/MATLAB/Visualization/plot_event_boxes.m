%% plot_event_boxes.m
% Plots (optionally) transparent boxes indicating the beginning and end of 
% 
% Example Usage:
%   gaze = GazeData(fname);
%   [start_times, stop_times] = gaze.detectGazeShifts;
%   figure
%   plot_event_boxes(start_times, stop_times, 'r', 0.5);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

function obj_patch = plot_event_boxes(startTimes, stopTimes, lineSpec, alpha)
    n = length(startTimes);
    % Query current y limits to ensure boxes stretch from bottom to top of
    % plot
    y_limits = get(gca, 'ylim');

    % Set X and Y bounds of each box
    X = [startTimes, startTimes, stopTimes, stopTimes]';
    Y = [y_limits(1)*ones(n,1), y_limits(2)*ones(n,1), ...
         y_limits(2)*ones(n,1), y_limits(1)*ones(n,1)]';
    
    obj_patch = patch(X,Y, lineSpec, 'FaceAlpha', alpha);
    set(obj_patch, 'EdgeColor', lineSpec)
    
end