function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
    processed_IsMissing, processed_DataAttributes, ...
    processed_History] = core_resample(Data, Metadata, IsAnomalous, ...
    IsMissing, DataAttributes, History, varargin)
%% core_resample.m
% Core processing algorithm that resamples Data based on input sample rate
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
    % Parse new Sample Rate
    p = inputParser;
    p.KeepUnmatched = false;
    p.addParameter('new_rate', [], @(x) isnumeric(x));
    p.parse(varargin{:});
    
    new_rate = p.Results.new_rate;

    % Get column names that aren't 'time'
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    % Resample Data
    resampled_Data = Data{:, col_names};
    time = Data.time;
    [new_data, new_time] = resample(resampled_Data, time/Metadata.Timescaler, new_rate);
    new_time = new_time * Metadata.Timescaler;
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

