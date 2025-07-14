function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
    processed_IsMissing, processed_DataAttributes, ...
    processed_History] = core_resample(Data, Metadata, IsAnomalous, ...
    IsMissing, DataAttributes, History, varargin)
    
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
        processed_IsMissing = logical(interp1(time, is_missing, new_time,...
            'nearest'));
        processed_IsMissing = array2table(processed_IsMissing, ...
            'VariableNames', IsMissing.Properties.VariableNames); 
    else
        processed_IsMissing = IsMissing;
    end
    
    % Resample .IsAnomalous
    if istable(IsAnomalous)
        IsAnomalous = double(IsAnomalous{:,:}); % Convert to double to use interp1
        processed_IsAnomalous = logical(interp1(time, IsAnomalous, new_time,...
            'nearest'));
        processed_IsAnomalous = array2table(processed_IsAnomalous, ...
            'VariableNames', IsAnomalous.Properties.VariableNames); 
    else
        processed_IsAnomalous = IsAnomalous;
    end

    % Copy DataAttributes and History
    processed_DataAttributes = DataAttributes;
    processed_History = History;
    
end

