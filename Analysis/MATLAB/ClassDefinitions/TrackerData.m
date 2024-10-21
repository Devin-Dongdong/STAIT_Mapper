%% TrackerData.m
% TrackerData is a subclass of TimeSeries for STAIT timeseries data
% representing position and orientation of an actor in world coordinates. 
% TrackerData inherits the TimeSeries class constructor and requires a path 
% to a location containing a Parquet (.pqt) STAIT time-series file and its 
% associated STAIT metadata JSON (.json) file.
%
% TrackerData extends the TimeSeries Class to include methods to check for
% compliance with STAIT Gaze Data formatting requirements.
%
% Example Use:
%   myTrackerData = TrackerData.read_stait('filepath\filename');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan, Robert Smith, Thomas Dang

%% Class Definition
classdef TrackerData < TimeSeries

   %% Public Static Methods
   methods (Access = public, Static = true)
       % Create new TrackerData instance from data in split .pqt and .json
       % files
       function ts = read_stait(fpath)

           % Create a new TimeSeriesBuilder from file, build TrackerData
           % from it
            ts = TimeSeriesBuilder.read_stait(fpath) ...
                                  .build(@TrackerData);
        end
   end

   %% Public Methods
   % Accessible to this class definition, subclass definitions, user
   methods (Access = public)
       % Class Constructor
       function obj = TrackerData(varargin)
           % Call Superclass (TimeSeries) class constructor
           obj = obj@TimeSeries(varargin{:});
       end

       function check_data(obj)
           required_fields = {'time', 'location_x','location_y','location_z','forward_x','forward_y','forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z'};
           actual_fields = obj.Data.Properties.VariableNames;
           idx_has_field = ismember(required_fields, actual_fields);
           if all(idx_has_field)
               disp('HeadData contains all required fields.')
           else
               error(['HeadData is missing the following required fields:', ...
                   sprintf('\n%s', required_fields{~idx_has_field})])
           end
       end

       function ts = add_quat(obj)

           ts = copy(obj);

           struct.quat_w = sqrt(1 + ts.Data.forward_x + ts.Data.left_y +  ts.Data.up_z) ./ 2;
           struct.quat_x = (ts.Data.up_y - ts.Data.left_z) ./ (4*struct.quat_w);
           struct.quat_y = (ts.Data.forward_z - ts.Data.up_x) ./ (4*struct.quat_w);
           struct.quat_z = (ts.Data.left_x - ts.Data.forward_y) ./ (4*struct.quat_w);

           % create output table
           quat_table = struct2table(struct);

           % horizontally concatenate quats
           ts.Data = [ts.Data, quat_table];

           % Modify Object Properties
           missing_table = array2table(repmat(ts.IsMissing.forward_x,1,width(quat_table)),"VariableNames",quat_table.Properties.VariableNames);
           ts.IsMissing = [ts.IsMissing, missing_table];
       end

       function ts = add_euler(obj)
           
           ts = copy(obj);
           
           % Extract components of the forward, left, and up vectors
           f_x = ts.Data.forward_x;  % Forward component (along +X)
           f_y = ts.Data.forward_y;  % Left component (along +Y)
           f_z = ts.Data.forward_z;  % Up component (along +Z)

           u_y = ts.Data.up_y;       % Y component of the up vector
           u_z = ts.Data.up_z;       % Z component of the up vector

           % Compute yaw (rotation around Z-axis, which is "up")
           yaw = atan2(f_y, f_x);

           % Compute pitch (rotation around Y-axis, which is "left")
           pitch = atan2(f_z, sqrt(f_x.^2 + f_y.^2));

           % Compute roll (rotation around X-axis, which is "forward")
           roll = atan2(u_y, u_z);

           % Convert angles to degrees
           struct.yaw = rad2deg(yaw);
           struct.pitch = rad2deg(pitch);
           struct.roll = rad2deg(roll);

           % Convert to table and horizontally concatenate
           euler_table = struct2table(struct);
           ts.Data = [ts.Data, euler_table];

           % Modify Object Properties
           missing_table = array2table(repmat(ts.IsMissing.forward_x,1,width(euler_table)),"VariableNames",euler_table.Properties.VariableNames);
           ts.IsMissing = [ts.IsMissing, missing_table];
       end
   end
end