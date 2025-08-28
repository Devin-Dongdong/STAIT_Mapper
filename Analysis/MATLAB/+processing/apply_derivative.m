function new_ts = apply_derivative(ts, varargin)
    %% apply_derivative.m
 
    % Create the median filter function with the following properties:

    % TODO - could parse for these settings while setting these as their
    % default values - would offer more flexibility to user
    fn = create_processor(@core_derivative, 'EnableColumnSelection', true, ...
                                            'DropInputColumns',      true, ...
                                            'AddToInput',            true, ...
                                            'InterpolateNullData',   false, ...
                                            'UnwrapBeforeProcess',   true, ...
                                            'RewrapAfterProcess',    false);

    new_ts = fn(ts, varargin);

end
