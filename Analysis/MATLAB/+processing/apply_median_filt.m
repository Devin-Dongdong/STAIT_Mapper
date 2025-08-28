function new_ts = apply_median_filt(ts, filt_ord, varargin)
    %% ts_median_filt.m
 
    % Create the median filter function with the following properties:

    % TODO - could parse for these settings while setting these as their
    % default values - would offer more flexibility to user
    fn = create_processor(@core_median_filt, 'EnableColumnSelection', true, ...
                                             'DropInputColumns',      true, ...
                                             'AddToInput',            true, ...
                                             'InterpolateNullData',   true, ...
                                             'UnwrapBeforeProcess',   true, ...
                                             'RewrapAfterProcess',    true);
    
    % Merge core function input with other inputs
    varargin = [{'filt_ord', filt_ord}, varargin];

    new_ts = fn(ts, varargin);

end

