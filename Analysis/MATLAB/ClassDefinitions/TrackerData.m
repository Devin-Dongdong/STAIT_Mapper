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
% Contributors: Mike Nonte, Jon Touryan 

%% Class Definition
classdef TrackerData < TimeSeries
   %% Public Properties
   % Accessible to this class definition, subclass definitions, user
   properties (Access = public)
       % Call Superclass (TimeSeries) class constructor
       obj = obj@TimeSeries();
   end
   
   %%
   methods (Access = public, Static = true)
       function obj = read_stait(fpath)
            % FIXME - This implementation allows for loading new TimeSeries
            % from a loaded TimeSeries. This is an unintended use of
            % .from_file and should not be allowed. 

            % Intialize object: read both Parquet and JSON data files
            [Data, IsMissing] = TimeSeries.read_data([fpath, '.pqt']);
            Metadata = TimeSeries.read_json([fpath, '.json']);
            [Metadata, DataAttributes] = TimeSeries.split_meta_attributes(Metadata);

            obj = TrackerData(Data, Metadata, nan, IsMissing, DataAttributes, nan);
        end
   end

   %% Public Methods
   % Accessible to this class definition, subclass definitions, user
   methods (Access = public)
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
   end
end