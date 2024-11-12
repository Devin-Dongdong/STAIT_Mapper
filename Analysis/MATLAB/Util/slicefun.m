function array_out = slicefun(ts, start_times, stop_times, fn, varargin)
    % TODO determine type of output and if it can fit in a regular array
    array_out = [];
    for idx_slice = 1:length(start_times)
        slice = ts.slice_time(start_times(idx_slice), stop_times(idx_slice));
        array_out(end+1,:) = fn(slice, varargin{:});
    end
end