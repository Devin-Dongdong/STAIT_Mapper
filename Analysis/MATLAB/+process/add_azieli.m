function new_ts = add_azieli(ts, varargin)
%% add_azieli.m
% Converts direction data from a 3D vector to a 2D horizontal coordinate
% representation. This can be useful when comparing head tracking with gaze
% or in cases where roll of an object is minimal. This can be applied to
% TrackerSeries or GazeOriginSeries.
%
% Example 1:
%   head = add_azieli(head);
%
% Example 2:
%   gaze = add_azieli(gaze);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

%%
    % Check taht the input TimeSeries is either a TrackerSeries or a
    % GazeOriginSeries
    assert(isa(ts, 'TrackerSeries') | isa(ts, 'GazeOriginSeries'), ...
        'Input TimeSeries must be a TrackerSeries or GazeOriginSeries.')

    % Create a function using th eprocessing algorithm defined in
    % core_compute_horizontal_coordinates.m
    fn = create_processor(@core_compute_horizontal_coordinates, ...
        'EnableColumnSelection', false, ...
        'DropInputColumns',      false, ...
        'AddToInput',            true, ...
        'InterpolateNullData',   false, ...
        'UnwrapBeforeProcess',   false, ...
        'RewrapAfterProcess',    false);

    % Apply the function to the input TimeSeries
    new_ts = fn(ts, varargin);

end
