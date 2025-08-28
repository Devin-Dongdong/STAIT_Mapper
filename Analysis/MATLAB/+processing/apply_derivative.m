function new_ts = apply_derivative(ts, varargin)
%% apply_derivative.m
% Applies a first-order time derivatimve to every column of Data (except
% time). The time-derivative column replaces the original column of Data.
% The argument 'ColumnsToProcess' can be used to select which columns to
% process.
%
% Example 1:
%   head = apply_derivative(head);
%
% Example 2:
%   head = apply_derivative(head, 'ColumnsToProcess', {'pitch'}};
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
    % Create a function using th eprocessing algorithm defined in
    % core_derivative.m
    fn = create_processor(@core_derivative, ...
        'EnableColumnSelection', true, ...
        'DropInputColumns',      true, ...
        'AddToInput',            true, ...
        'InterpolateNullData',   false, ...
        'UnwrapBeforeProcess',   true, ...
        'RewrapAfterProcess',    false);

    % Apply the function to the input TimeSeries
    new_ts = fn(ts, varargin);

end
