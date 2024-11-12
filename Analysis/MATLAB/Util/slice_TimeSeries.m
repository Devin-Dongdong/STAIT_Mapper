%% slice_TimeSeries.m
%   Function that slices TimeSeries objects into segments based on times
%   provided in start_times and stop_times. Creates a TimeSeriesCollection
%   to store the sliced TimeSeries. Note that if the goal of slicing data
%   is to compute a measure on the data slices without further modification
%   or need to keep slices, slicefun can apply a measure function to
%   segments of a TimeSeries object without the need to create an
%   intermediate TimeSeriesCollection.
%
%   tsc = Slicer(ts, start_times, stop_times);
%
%   See also slicefun
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

function tsc = slice_TimeSeries(ts, start_times, stop_times)
    % Add checks on start, stop times
    tsc = TimeSeriesCollection();

    Data = ts.Data;
    IsMissing = ts.IsMissing;
    IsAnomalous = ts.IsAnomalous;

    for idx_slice = 1:length(start_times)
        % idx_time = (ts.Data.time >= start_times(idx_slice)) & (ts.Data.time <= stop_times(idx_slice));
        
        slice = ts.slice_time(start_times(idx_slice), stop_times(idx_slice));
        tsc.add(slice);

        % slice = TimeSeriesBuilder;
        % slice.add_Data(Data(idx_time,:));
        % 
        % if istable(IsMissing)
        %     slice.add_IsMissing(IsMissing(idx_time,:));
        % end
        % 
        % if istable(IsAnomalous)
        %     slice.add_IsAnomalous(IsAnomalous(idx_time,:));
        % end
        % 
        % slice.add_DataAttributes(ts.DataAttributes);
        % slice.add_Metadata(ts.Metadata);
        % slice.add_ConstructorHandle(ts.ConstructorHandle);
        % tsc.add(slice.build(ts.ConstructorHandle));

    end
end