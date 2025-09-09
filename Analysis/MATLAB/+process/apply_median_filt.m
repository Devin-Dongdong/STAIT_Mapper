function new_ts = apply_median_filt(ts, filt_ord, varargin)
%% apply_median_filt.m
% Applies a median filter (see medfilt1.m documentation) with a filter
% length defined by filt_ord. By default, all columns of Data (except time)
% are filtered. To select specific variables for filtering, use the
% 'ColumnsToProcess' argument.
%
% Example 1:
%   head = apply_median_filt(head, 15);
%
% Example 2:
%   head = apply_median_filt(head, 15, 'ColumnsToProcess', {'location_x',
%   'location_y', 'location_z'};
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
    % Create a function using the processing algorithm defined in
    % core_median_filt.m
    fn = create_processor(@core_median_filt, ...
        'EnableColumnSelection', true, ...
        'DropInputColumns',      true, ...
        'AddToInput',            true, ...
        'InterpolateNullData',   true, ...
        'UnwrapBeforeProcess',   true, ...
        'RewrapAfterProcess',    true);
    
    % Merge core function input with other inputs
    varargin = [{'filt_ord', filt_ord}, varargin];

    % Apply the function to the input TimeSeries
    new_ts = fn(ts, varargin);

end

