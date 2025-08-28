function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
    processed_IsMissing, processed_DataAttributes, processed_History] = core_derivative(Data, ...
    Metadata, IsAnomalous, IsMissing, DataAttributes, History, varargin)

    col_names = Data.Properties.VariableNames;
    col_to_process = find(~strcmp('time', col_names));

    % Create a copy of data for processing and DataAttributes for
    % updating information
    processed_Data = Data;
    processed_Metadata = Metadata;
    processed_IsAnomalous = IsAnomalous;
    processed_IsMissing = IsMissing;
    processed_DataAttributes = DataAttributes;
    processed_History = History;

    % Perform Derivative
    processed_Data{:, col_to_process} = [zeros(1, length(col_to_process)); ...
                                         double(diff(processed_Data{:,col_to_process})) ./ ...
                                         double(diff(processed_Data.time/processed_Metadata.Timescaler))];

    % Update Units in DataAttributes
    for idx_col = 1:length(col_to_process)
        this_col = col_to_process(idx_col);
        processed_DataAttributes{'Units', this_col} = {[processed_DataAttributes{'Units', this_col}{1}, '/s']};
    end

end