function new_ts = ts_resample(ts, new_rate)
    %% ts_resample.m
 
    % Create the resample function with the following properties:
    %   enable_col_selection: false - resampling some, but not all, columns
    %   would result in mismatch in length across columns. Addidtionally.
    %   ts.Data must only contain one .time column
    %   keep_input_col: false - original Data must be replaced with the new
    %   resampled Data
    fn = create_processor(@core_resample, 'EnableColumnSelection',  false, ...
                                          'AppendToInputData',      false, ...
                                          'InterpolateMissingData', true, ...
                                          'MaskMissingData',        true, ...
                                          'UnwrapBeforeProcess',    true, ...
                                          'RewrapAfterProcess',     true);
    
    new_ts = fn(ts, {'new_rate', new_rate});

end

