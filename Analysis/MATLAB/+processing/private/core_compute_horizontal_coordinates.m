function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_compute_horizontal_coordinates(Data, ...
          Metadata, IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% core_compute_horizontal_coordinates.m
% Core processing algorithm that converts direction data 
% representation to a horizontal coordinate representation. 
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = create_processor(@core_compute_horizontal_coordinates, ...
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
    % Get Column Names
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    % Check for direction vector or forward vector
    has_direction = all(ismember({'direction_x', 'direction_y', 'direction_z'}, col_names));
    has_forward = all(ismember({'forward_x', 'forward_y', 'forward_z'}, col_names));

    % Extract components
    if has_direction
        x = Data.direction_x; % FORWARD
        y = Data.direction_y; % LEFT
        z = Data.direction_z; % UP

        source_col = {'direction_x', 'direction_y', 'direction_z'};
    elseif has_forward
        x = Data.forward_x; % FORWARD
        y = Data.forward_y; % LEFT
        z = Data.forward_z; % UP

        source_col = {'forward_x', 'forward_y', 'forward_z'};
    else
        error('To compute azimuth and elevation, a forward vector or direction vector must be contained in Data')
    end
    
    % Compute azimuth (angle in XY-plane from FORWARD)
    horizon.azimuth = atan2d(y, x); % Angle in Radians
    
    % Compute elevation (angle above XY-plane)
    horizon.elevation = atan2d(z, sqrt(x.^2 + y.^2)); % Angle in Radians 
    
    % Convert struct to table and horizontally concatenate
    processed_Data = struct2table(horizon);
    processed_Data = [Data(:,'time'), processed_Data];
    
    % Create DataAttributes for new data
    processed_DataAttributes = {'s', 'deg', 'deg'; ...
        'linear', 'circular', 'circular'; ...
        [-inf,inf], [-180,180], [-180,180]};
    processed_DataAttributes = cell2table(processed_DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
        'VariableNames', processed_Data.Properties.VariableNames);

    % Update IsMissing
    col_names = processed_Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    idx_missing = any(IsMissing{:, source_col}, 2);

    processed_IsMissing = array2table(repmat(~idx_missing, 1, length(col_names)), ...
        'VariableNames', col_names);

    % Update IsAnomalous
    if istable(IsAnomalous)
        idx_anomalous = any(IsAnomalous{:, source_col}, 2);

        processed_IsAnomalous = array2table(repmat(~idx_anomalous, 1, length(col_names)), ...
            'VariableNames', col_names);
    else
        processed_IsAnomalous = IsAnomalous;
    end

    % Copy Metadata, History
    processed_Metadata = Metadata;
    processed_History = History;

end