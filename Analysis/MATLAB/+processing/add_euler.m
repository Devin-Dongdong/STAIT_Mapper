function new_ts = add_euler(ts, rot_order, varargin)
%% add_euler.m
% Converts orientation data from the three-vector (forward/left/up) to a
% set of three euler angles. The rotation order can be specified using the
% rot_order argument:
%   'XYZ': Roll (X), Pitch (Y), Yaw (Z)
%   'ZYX': Yaw (Z), Pitch (Y), Roll (X)
%   'YXZ': Pitch (Y), Roll (X), Yaw (Z)
%   'XZY': Roll(X), Yaw (Z), Pitch (Y)
%   'ZXY': Yaw (Z), Roll(X), Pitch (Y)  
% The new columns of data will be appended to the input Data. Note that
% this can only be applied to TrackerSeries
%
% Example 1:
%   head = add_euler(head);
%
% Example 2:
%   head = add_euler(head, 'ZYX');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

%%
    % Check if rot_order was provided, set to default 'XYZ' if not provided
    if ~exist('rot_order', 'var')
        rot_order = 'XYZ';
    end
    
    % Check that the input is a TrackerSeries
    assert(isa(ts, 'TrackerSeries'), ...
        'Input TimeSeries must be a TrackerSeries.')

    % Create a function using the processing algorithm defined in
    % core_compute_euler.m
    fn = create_processor(@core_compute_euler, ...
        'EnableColumnSelection', false, ...
        'DropInputColumns',      false, ...
        'AddToInput',            true, ...
        'InterpolateNullData',   false, ...
        'UnwrapBeforeProcess',   false, ...
        'RewrapAfterProcess',    false);

    % Merge core function input with other inputs
    varargin = [{'rot_order', rot_order}, varargin];

    % Apply the function to the input TrackerSeries
    new_ts = fn(ts, varargin);

end
