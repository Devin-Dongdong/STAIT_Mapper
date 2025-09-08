function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_derivative(Data, Metadata, ...
          IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% core_compute_quat.m
% Core processing algorithm that performs a first-order time-derivative on
% columns of Data.
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = core_derivative(@core_compute_quat, ...
%           'EnableColumnSelection', true, ...
%           'DropInputColumns',      true, ...
%           'AddToInput',            true, ...
%           'InterpolateNullData',   false, ...
%           'UnwrapBeforeProcess',   true, ...
%           'RewrapAfterProcess',    false);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%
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
    processed_Data{:, col_to_process} = [nan(1, length(col_to_process)); ...
                                         double(diff(processed_Data{:,col_to_process})) ./ ...
                                         double(diff(processed_Data.time/processed_Metadata.Timescaler))];
    % Update first sample of IsMissing
    processed_IsMissing{1,:} = deal(true);
    % Update Units in DataAttributes
    for idx_col = 1:length(col_to_process)
        this_col = col_to_process(idx_col);
        processed_DataAttributes{'Units', this_col} = {[processed_DataAttributes{'Units', this_col}{1}, '/s']};
    end

end