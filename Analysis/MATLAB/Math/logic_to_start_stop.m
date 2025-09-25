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

function [start_idx, stop_idx] = logic_to_start_stop(idx)
    idx_padded = [0; idx; 0];
    start_idx = find(diff(idx_padded) == 1); % First Missing value in each chunk
    stop_idx = find(diff(idx_padded) == -1)-1; % Last Missing value in each chunk
end