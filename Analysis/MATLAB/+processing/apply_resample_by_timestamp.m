function new_ts = apply_resample_by_timestamp(ts, new_timestamps, varargin)
    %% ts_resample.m
 
    % Create the resample function with the following properties:
    %   enable_col_selection: false - resampling some, but not all, columns
    %   would result in mismatch in length across columns. Addidtionally.
    %   ts.Data must only contain one .time column
    %   keep_input_col: false - original Data must be replaced with the new
    %   resampled Data
    fn = create_processor(@core_resample_by_timestamp, 'EnableColumnSelection', false, ...
                                                       'DropInputColumns',      true, ...
                                                       'AddToInput',            false, ...
                                                       'InterpolateNullData',   true, ...
                                                       'UnwrapBeforeProcess',   true, ...
                                                       'RewrapAfterProcess',    true);
    
    % Merge core function input with other inputs
    varargin = [{'new_timestamps', new_timestamps}, varargin];
    new_ts = fn(ts, varargin);

end