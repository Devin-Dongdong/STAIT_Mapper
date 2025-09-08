function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_compute_quat(Data, Metadata, ...
          IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% core_compute_quat.m
% Core processing algorithm that converts orientation data from a 
% forward/left/up representation to scalar-first quaternion representation. 
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = create_processor(@core_compute_quat, ...
%           'EnableColumnSelection', false, ...
%           'DropInputColumns',      false, ...
%           'AddToInput',            true, ...
%           'InterpolateNullData',   false, ...
%           'UnwrapBeforeProcess',   false, ...
%           'RewrapAfterProcess',    false);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Thomas Dang, Mike Nonte

%%
    % Check Inputs
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));
    
    required_columns = {'forward_x', 'forward_y', 'forward_z', ...
                           'left_x',    'left_y',    'left_z', ...
                             'up_x',      'up_y',      'up_z'};
    % Check that forward/left/up vectors exist
    idx_missing = ~contains(required_columns, col_names);
    
    assert(~any(idx_missing), 'Data must contain forward/left/up vectors')

    % Check that forward/left/up contain unitless vector representation
    units = DataAttributes{'Units', required_columns};
    for i = 1:length(units)
        if isnan(units{i})
            continue
        end

        if ischar(units{i})
            if ~strcmp(units{i},'')
                error('Quaternion representation can only be computed using forward/left/up orientation representation. Check that no additional operations have been applied that may have changed these columns, such as a derivative')
            end
        end
    end
    
    quat_data.quat_w = sqrt(1 + Data.forward_x + Data.left_y +  Data.up_z) ./ 2;
    quat_data.quat_x = (Data.up_y - Data.left_z) ./ (4*quat_data.quat_w);
    quat_data.quat_y = (Data.forward_z - Data.up_x) ./ (4*quat_data.quat_w);
    quat_data.quat_z = (Data.left_x - Data.forward_y) ./ (4*quat_data.quat_w);
    
    % create output table
    processed_Data = struct2table(quat_data);
    processed_Data = [Data(:,'time'), processed_Data];
    
    % create DataAttributes for new data
    processed_DataAttributes = {'s', nan, nan, nan, nan; ...
                    'linear', 'spherical', 'spherical', 'spherical', 'spherical'; ...
                    [-inf,inf], [-inf,inf], [-inf,inf], [-inf,inf], [-inf,inf]};
    processed_DataAttributes = cell2table(processed_DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
       'VariableNames', processed_Data.Properties.VariableNames);
    
    % Update IsMissing
    idx_missing = any(IsMissing{:, {'forward_x', 'forward_y', 'forward_z', ...
                                    'left_x', 'left_y', 'left_z', ...
                                    'up_x', 'up_y', 'up_z'}}, 2);
    
    processed_IsMissing = array2table(repmat(idx_missing, 1, 4), ...
        'VariableNames', fieldnames(quat_data));
    
    % Update IsAnomalous
    if istable(IsAnomalous)
        idx_anomalous = any(IsAnomalous{:, {'forward_x', 'forward_y', 'forward_z', ...
                                        'left_x', 'left_y', 'left_z', ...
                                        'up_x', 'up_y', 'up_z'}}, 2);
    
        processed_IsAnomalous = array2table(repmat(~idx_anomalous, 1, 4), ...
            'VariableNames', fieldnames(quat_data));
    else
        processed_IsAnomalous = IsAnomalous;
    end
    
    % Copy Metadata, History
    processed_Metadata = Metadata;
    processed_History = History;
        
end