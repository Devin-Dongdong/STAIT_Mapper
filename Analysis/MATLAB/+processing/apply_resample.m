function new_ts = apply_resample(ts, new_rate, varargin)
%% apply_resample.m
% Resamples the data to the rate (in Hz) specified by new_rate. This uses
% the MATLAB function resample.m, which incorporates an anti-alias filter.
% Note that columns to process cannot be specified for this function, as
% this process changes the timestamps, and thus all data must be processed
% to match the new timestamps
%
% Example 1:
%   head = apply_resample(head, 200);
%
% Example 2:
%   head = TrackerSeries.read_stait('/path/to/head').pipe(apply_resample,
%   200);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
    % Create a function using the processing algorithm defined in
    % core_resample.m
    fn = create_processor(@core_resample, ...
        'EnableColumnSelection', false, ...
        'DropInputColumns',      true, ...
        'AddToInput',            false, ...
        'InterpolateNullData',   true, ...
        'UnwrapBeforeProcess',   true, ...
        'RewrapAfterProcess',    true);
    
    % Merge core function input with other inputs
    varargin = [{'new_rate', new_rate}, varargin];

    % Apply the function to the input TimeSeries
    new_ts = fn(ts, varargin);

end

