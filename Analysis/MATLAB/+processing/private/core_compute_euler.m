function [processed_Data, processed_Metadata, processed_IsAnomalous, ...
          processed_IsMissing, processed_DataAttributes, ...
          processed_History] = core_compute_euler(Data, Metadata, ...
          IsAnomalous, IsMissing, DataAttributes, History, varargin)
%% add_euler.m
% Core processing algorithm that converts orientation data from a 
% forward/left/up representation to an euler angle representation. 
%
% This function is not designed to be used as a stand-alone processing 
% function in main scripts and should be used with create_processor to 
% generate a processing function that can be applied to TimeSeries.
%
% Example use:
%       fn = create_processor(@core_compute_euler, ...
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
    % Parse Rotation Order from Inputs
    p = inputParser;
    p.addParameter('rot_order', 'XYZ', @(x) isstr(x));
    p.parse(varargin{:});
    
    rot_order = p.Results.rot_order;
    
    % Check Inputs
    col_names = Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));
    required_columns = {'forward_x', 'forward_y', 'forward_z', ...
                           'left_x',    'left_y',    'left_z', ...
                             'up_x',      'up_y',      'up_z'};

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
                error('Euler representation can only be computed using forward/left/up orientation representation. Check that no additional operations have been applied that may have changed these columns, such as a derivative')
            end
        end
    end

    % Extract components of the forward, left, and up vectors
    forward_x = Data.forward_x;  % Forward component (along +X)
    forward_y = Data.forward_y;  % Left component (along +Y)
    forward_z = Data.forward_z;  % Up component (along +Z)
    
    up_y = Data.up_y;       % Y component of the up vector
    up_z = Data.up_z;       % Z component of the up vector
    
    time = Data.time;

    switch rot_order
       case 'XYZ'
           % Roll (X), Pitch (Y), Yaw (Z)
           roll = atan2(up_y, up_z); 
           pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
           yaw = atan2(forward_y, forward_x);
           processed_Data = table(time, roll, pitch, yaw);
    
       case 'ZYX'
           % Yaw (Z), Pitch (Y), Roll (X)
            yaw = atan2(forward_y, forward_x);
            pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
            roll = atan2(up_y, up_z); 
            processed_Data = table(time, yaw, pitch, roll);
    
       case 'YXZ'
           % Pitch (Y), Roll (X), Yaw (Z)
           pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
           roll = atan2(up_y, up_z); 
           yaw = atan2(forward_y, forward_x);
           processed_Data = table(time, pitch, roll, yaw);
    
       case 'XZY'
           % Roll(X), Yaw (Z), Pitch (Y)
           roll = atan2(up_y,up_z);
           yaw = atan2(forward_y, sqrt(forward_x.^2+forward_z.^2));
           pitch = atan2 (forward_z,forward_x);
           processed_Data = table(time, roll, yaw, pitch);
    
       case 'ZXY'
           % Yaw (Z), Roll(X), Pitch (Y)        
           yaw = atan2(forward_y,forward_x);
           roll = atan2(up_y,up_z);
           pitch = atan2 (-forward_z,sqrt(forward_x.^2+forward_z.^2));
           processed_Data = table(time, yaw, roll, pitch);
    
       otherwise
           error('Rotation order not yet supported.');
    end
    
    % create DataAttributes for new data
    processed_DataAttributes = {'s', 'deg', 'deg', 'deg'; ...
                    'linear', 'circular', 'circular', 'circular'; ...
                    [-inf,inf], [-180,180], [-180,180], [-180,180]};
    processed_DataAttributes = cell2table(processed_DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
       'VariableNames', processed_Data.Properties.VariableNames);

     % Update IsMissing
    col_names = processed_Data.Properties.VariableNames;
    col_names = col_names(~strcmp('time', col_names));

    idx_missing = any(IsMissing{:, {'forward_x', 'forward_y', 'forward_z', ...
                                    'left_x', 'left_y', 'left_z', ...
                                    'up_x', 'up_y', 'up_z'}}, 2);

    processed_IsMissing = array2table(repmat(idx_missing, 1, length(col_names)), ...
        'VariableNames', col_names);

    % Update IsAnomalous
    if istable(IsAnomalous)
        idx_anomalous = any(IsAnomalous{:, {'forward_x', 'forward_y', 'forward_z', ...
                                        'left_x', 'left_y', 'left_z', ...
                                        'up_x', 'up_y', 'up_z'}}, 2);

        processed_IsAnomalous = array2table(repmat(~idx_anomalous, 1, length(col_names)), ...
            'VariableNames', col_names);
    else
        processed_IsAnomalous = IsAnomalous;
    end

    % Copy Metadata, History
    processed_Metadata = Metadata;
    processed_History = History;

end