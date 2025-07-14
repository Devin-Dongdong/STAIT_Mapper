function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
    processed_IsMissing, processed_DataAttributes, processed_History] = core_median_filt(Data, ...
    Metadata, IsAnomalous, IsMissing, DataAttributes, History, varargin)
    
    % Parse Filter Order from Inputs
    p = inputParser;
    % p.KeepUnmatched = true;
    p.addParameter('filt_ord', [], @(x) isnumeric(x) && (x>0));
    p.parse(varargin{:});
    
    filt_ord = p.Results.filt_ord;

    % TODO Check that filter order is an odd number, force to nearest odd
    % number

    % Get column names that aren't 'time'
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    % Process the data 
    data_to_process = Data{:,col_names};
    processed_data = medfilt1(data_to_process, filt_ord);
    processed_Data = array2table([Data.time, processed_data], ...
        "VariableNames", Data.Properties.VariableNames);

    % TODO - Update history
    processed_History = History;

    % No other changes to TimeSeries Properties necessary here
    processed_Metadata = Metadata;
    processed_IsAnomalous = IsAnomalous;
    processed_IsMissing = IsMissing;
    processed_DataAttributes = DataAttributes;

end