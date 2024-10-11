%% logic_to_start_stop.m
% Converts a sequence of boolean values to indicies of the beginning and 
% end of each sequence of True values.
%
% Example Usage:
%   head = TrackerData(fpath);
%   [start_index, stop_index] = logic_to_start_stop(head.is_missing_Location_x)
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

function [startIndex, stopIndex] = logic_to_start_stop(idx)
    is_missing = [0; idx; 0];
    startIndex = find(diff(is_missing) == 1); % First Missing value in each chunk
    stopIndex = find(diff(is_missing) == -1)-1; % Last Missing value in each chunk
end