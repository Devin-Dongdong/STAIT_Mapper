function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_resample_by_timestamp(Data, ...
          Metadata, IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% core_resample_by_timestamp.m
% Core processing algorithm that resamples Data to the input timestamps
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = core_derivative(@core_resample, ...
%           'EnableColumnSelection', false, ...
%           'DropInputColumns',      true, ...
%           'AddToInput',            false, ...
%           'InterpolateNullData',   true, ...
%           'UnwrapBeforeProcess',   true, ...
%           'RewrapAfterProcess',    true);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
    % Parse new Sample Times
    p = inputParser;
    p.KeepUnmatched = false;
    p.addParameter('new_timestamps', [], @(x) isnumeric(x));
    p.parse(varargin{:});

    new_timestamps = p.Results.new_timestamps;

    % Check inputs
    assert(isnumeric(new_timestamps), 'timestamps must be numeric');
    assert(~any(isnan(new_timestamps)), 'timestamps cannot be NaN');

    if size(new_timestamps,2) > size(new_timestamps,1)
        new_timestamps = new_timestamps';
    end

    if size(new_timestamps,2) > 1
        error('new_timestamps must be a 1-D numeric vector')
    end

    % Get column names that aren't 'time'
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    % Estimate new sample rate
    new_rate = round(mode(1./diff(new_timestamps/Metadata.Timescaler)));

    % Resample Data
    resampled_Data = Data{:, col_names};
    time = Data.time;
    % Resample to new rate
    [new_data, new_time] = resample(resampled_Data, time/Metadata.Timescaler, new_rate);
    new_time = new_time * Metadata.Timescaler;
    
    % Interpolate to new_timestamps
    new_data = interp1(new_time, new_data, new_timestamps);
    new_time = new_timestamps;

    processed_Data = array2table([new_time, new_data], 'VariableNames', Data.Properties.VariableNames);
    processed_Metadata = Metadata;
    processed_Metadata.SampleRate = new_rate;

    % Resample .IsMissing
    if istable(IsMissing)
        is_missing = double(IsMissing{:,:}); % Convert to double to use interp1
        processed_IsMissing = interp1(time, is_missing, new_time,'nearest');
        processed_IsMissing = fillmissing(processed_IsMissing, 'nearest');
        processed_IsMissing = logical(processed_IsMissing);
        processed_IsMissing = array2table(processed_IsMissing, ...
            'VariableNames', IsMissing.Properties.VariableNames); 
    else
        processed_IsMissing = IsMissing;
    end
    
    % Resample .IsAnomalous
    if istable(IsAnomalous)
        isanomalous = double(IsAnomalous{:,:}); % Convert to double to use interp1
        processed_IsAnomalous = interp1(time, isanomalous, new_time,'nearest');
        processed_IsAnomalous = fillmissing(processed_IsAnomalous, 'nearest');
        processed_IsAnomalous = logical(processed_IsAnomalous);
        processed_IsAnomalous = array2table(processed_IsAnomalous, ...
            'VariableNames', IsAnomalous.Properties.VariableNames); 
    else
        processed_IsAnomalous = IsAnomalous;
    end

    % Copy DataAttributes and History
    processed_DataAttributes = DataAttributes;
    processed_History = History;

    
end

