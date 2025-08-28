function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_median_filt(Data, Metadata, ...
          IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% core_median_filt.m
% Core processing algorithm that performs median filtering on columns of
% Data
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = core_derivative(@apply_median_filt, ...
%           'EnableColumnSelection', true, ...
%           'DropInputColumns',      true, ...
%           'AddToInput',            true, ...
%           'InterpolateNullData',   true, ...
%           'UnwrapBeforeProcess',   true, ...
%           'RewrapAfterProcess',    true);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

%%    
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