%% TrackerSeries.mTrackerSeries
% TrackerSeries is a subclass of TimeSeries for STAIT timeseries data
% representing position and orientation of an actor in world coordinates. 
% TrackerSeries inherits the TimeSeries class constructor and requires a path 
% to a location containing a Parquet (.pqt) STAIT time-series file and its 
% associated STAIT metadata JSON (.json) file.
%
% TrackerSeries extends the TimeSeries Class to include methods to check for
% compliance with STAIT Gaze Data formatting requirements.
%
% Example Use:
%   myTrackerSeries = TrackerSeries.read_stait('filepath\filename');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan, Robert Smith, Thomas Dang

%% Class Definition
classdef TrackerSeries < TimeSeries

   %% Public Static Methods
   methods (Access = public, Static = true)
       % Create new TrackerSeries instance from data in split .pqt and .json
       % files
       function ts = read_stait(fpath)

           % Create a new TimeSeriesBuilder from file, build TrackerSeries
           % from it
            ts = TimeSeriesBuilder.read_stait(fpath) ...
                                  .build(@TrackerSeries);
        end
   end

   %% Public Methods
   % Accessible to this class definition, subclass definitions, user
   methods (Access = public)
       % Class Constructor
       function obj = TrackerSeries(varargin)
           % Call Superclass (TimeSeries) class constructor
           obj = obj@TimeSeries(varargin{:});
           obj.ConstructorHandle = @TrackerSeries;
       end

       function check_data(obj)
           required_fields = {'time', 'location_x','location_y','location_z','forward_x','forward_y','forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z'};
           actual_fields = obj.Data.Properties.VariableNames;
           idx_has_field = ismember(required_fields, actual_fields);
           if all(idx_has_field)
               disp('TrackerSeries contains all required fields.')
           else
               error(['TrackerSeries is missing the following required fields:', ...
                   sprintf('\n%s', required_fields{~idx_has_field})])
           end
       end

       function ts = add_quat(obj)
           % Append Quaternions to time series
           %
           % Example: 
           %    ts = obj.add_quat

           ts = copy(obj);

           struct.quat_w = sqrt(1 + ts.Data.forward_x + ts.Data.left_y +  ts.Data.up_z) ./ 2;
           struct.quat_x = (ts.Data.up_y - ts.Data.left_z) ./ (4*struct.quat_w);
           struct.quat_y = (ts.Data.forward_z - ts.Data.up_x) ./ (4*struct.quat_w);
           struct.quat_z = (ts.Data.left_x - ts.Data.forward_y) ./ (4*struct.quat_w);

           % create output table
           quat_table = struct2table(struct);
           quat_table = [ts.Data(:,'time'), quat_table];

           % create DataAttributes for new data
           DataAttributes = {'s', nan, nan, nan, nan; ...
                            'linear', 'spherical', 'spherical', 'spherical', 'spherical'; ...
                            [-inf,inf], [-inf,inf], [-inf,inf], [-inf,inf], [-inf,inf]};
           DataAttributes = cell2table(DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
               'VariableNames', quat_table.Properties.VariableNames);
           % Create a new ts to hold quat data
           ts_builder = TimeSeriesBuilder();
           ts_builder.add_Data(quat_table);
           ts_builder.add_DataAttributes(DataAttributes);
           ts_quat = ts_builder.build(@TrackerSeries);
            % FIXME - add IsMissing and IsAnomalous for quat data
           ts = TimeSeries.merge(ts, ts_quat);

           % horizontally concatenate quats
           % ts.Data = [ts.Data, quat_table];

           % Modify Object Properties
           % missing_table = array2table(repmat(ts.IsMissing.forward_x,1,width(quat_table)),"VariableNames",quat_table.Properties.VariableNames);
           % ts.IsMissing = [ts.IsMissing, missing_table];
       end

       function ts = add_euler(obj,rot_order)
           % Append euler angles to time series in a specified order
           %
           % Example: 
           %    ts = obj.add_euler
           %    ts = obj.add_euler('ZYX')
           %
           % Inputs:
           %    rot_order - Rotation order as a three character vector (default is 'XYZ')

           arguments
               obj
               rot_order {mustBeText} = 'XYZ' %default
           end

           ts = copy(obj);
           
           % Extract components of the forward, left, and up vectors
           forward_x = ts.Data.forward_x;  % Forward component (along +X)
           forward_y = ts.Data.forward_y;  % Left component (along +Y)
           forward_z = ts.Data.forward_z;  % Up component (along +Z)

           up_y = ts.Data.up_y;       % Y component of the up vector
           up_z = ts.Data.up_z;       % Z component of the up vector

           switch rot_order
               case 'XYZ'
                   % Roll (X), Pitch (Y), Yaw (Z)
                   roll = atan2(up_y, up_z); 
                   pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
                   yaw = atan2(forward_y, forward_x);

               case 'ZYX'
                   % Yaw (Z), Pitch (Y), Roll (X)
                    yaw = atan2(forward_y, forward_x);
                    pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
                    roll = atan2(up_y, up_z); 

               case 'YXZ'
                   % Pitch (Y), Roll (X), Yaw (Z)
                   pitch = atan2(forward_z, sqrt(forward_x.^2 + forward_y.^2));
                   roll = atan2(up_y, up_z); 
                   yaw = atan2(forward_y, forward_x);

               case 'XZY'
                   % Roll(X), Yaw (Z), Pitch (Y)
                   roll = atan2(up_y,up_z);
                   yaw = atan2(forward_y, sqrt(forward_x.^2+forward_z.^2));
                   pitch = atan2 (forward_z,forward_x);

               case 'ZXY'
                   % Yaw (Z), Roll(X), Pitch (Y)        
                   yaw = atan2(forward_y,forward_x);
                   roll = atan2(up_y,up_z);
                   pitch = atan2 (-forward_z,sqrt(forward_x.^2+forward_z.^2));

               otherwise
                   error('Rotation order not yet supported.');
           end

           % Set Column Order per Rotation Order and Convert to Degrees
           decode = {'X', 'roll';'Y' 'pitch';'Z' 'yaw'};
           decode_table = cell2table(decode,"VariableNames",{'cartesian','euler'});

           split_rot_order = num2cell(char(rot_order));
           [~, order_ix] = ismember(split_rot_order, decode_table.cartesian);

           for i = 1:length(order_ix)
               euler_name = decode_table.euler{order_ix(i)}; % get the corresponding euler name
               struct.(euler_name) = rad2deg(eval(euler_name)); % convert and store as degrees
           end

           % Convert to table and horizontally concatenate
           euler_table = struct2table(struct);
           % ts.Data = [ts.Data, euler_table];
           euler_table = [ts.Data(:,'time'), euler_table];

           % create DataAttributes for new data
           DataAttributes = {'s', 'radians', 'radians', 'radians'; ...
                            'linear', 'circular', 'circular', 'circular'; ...
                            [-inf,inf], [-pi,pi], [-pi,pi], [-pi,pi]};
           DataAttributes = cell2table(DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
               'VariableNames', euler_table.Properties.VariableNames);
           % Create a new ts to hold quat data
           ts_builder = TimeSeriesBuilder();
           ts_builder.add_Data(euler_table);
           ts_builder.add_DataAttributes(DataAttributes);
           ts_euler = ts_builder.build(@TrackerSeries);
            % FIXME - add IsMissing and IsAnomalous for quat data
           ts = TimeSeries.merge(ts, ts_euler);

           % Modify Object Properties
           % missing_table = array2table(repmat(ts.IsMissing.forward_x,1,width(euler_table)),"VariableNames",euler_table.Properties.VariableNames);
           % ts.IsMissing = [ts.IsMissing, missing_table];

           % ts.Metadata.EulerRotationOrder = rot_order;

       end
   end
end