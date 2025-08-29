function new_ts = apply_resample_by_timestamp(ts, new_timestamps, varargin)
%% apply_resample_by_timestamps.m
% Resamples the data to the timestamps in new_timestamps. This uses
% the MATLAB function resample.m, which incorporates an anti-alias filter.
% Note that columns to process cannot be specified for this function, as
% this process changes the timestamps, and thus all data must be processed
% to match the new timestamps
%
% Example Use:
%   head = apply_resample_by_timestamp(head, new_timestamps);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
    % Create a function using the processing algorithm defined in
    % core_resample_by_timestamp.m
    fn = create_processor(@core_resample_by_timestamp, ...
        'EnableColumnSelection', false, ...
        'DropInputColumns',      true, ...
        'AddToInput',            false, ...
        'InterpolateNullData',   true, ...
        'UnwrapBeforeProcess',   true, ...
        'RewrapAfterProcess',    true);
    
    % Merge core function input with other inputs
    varargin = [{'new_timestamps', new_timestamps}, varargin];

    % Apply the function to the input TimeSeries
    new_ts = fn(ts, varargin);

end