function new_ts = add_quat(ts, varargin)
%% add_quat.m
% Converts orientation data from the three-vector (forward/left/up) to a
% scalar-first (w,x,y,z) quaternion represenation. The new quaternion data
% are appended to the existing data columns. Note that this can only be
% applied to TrackerSeries.
%
% Example 1:
%   head = add_quat(head);
%
% Example 2:
%   head = head.pipe(@add_quat);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

    % Check that the input TimeSeries is a TrackerSeries
    assert(isa(ts, 'TrackerSeries'), 'Input TimeSeries must be a TrackerSeries.')

    % Create a function using the processing algorithm defined in
    % core_compute_quat.m
    fn = create_processor(@core_compute_quat, ...
        'EnableColumnSelection', false, ...
        'DropInputColumns',      false, ...
        'AddToInput',            true, ...
        'InterpolateNullData',   false, ...
        'UnwrapBeforeProcess',   false, ...
        'RewrapAfterProcess',    false);

    % Apply the function to the input TrackerSeries
    new_ts = fn(ts, varargin);

end
