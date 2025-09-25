%% GazeOriginSeries.m
% GazeOriginSeries is a subclass of TimeSeries for STAIT timeseries data
% representing gaze of an actor. GazeOriginSeries inherits the TimeSeries class
% constructor and requires a path to a location containing a Parquet
% (.pqt) STAIT time-series file and its associated STAIT metadata JSON
% (.json) file.
%
% GazeOriginSeries extends the TimeSeries Class to include methods to check for
% compliance with STAIT Gaze Data formatting requirements and methods
% specific to the analysis of gaze data, such as the detection of gaze
% shifts.
%
% Example Use:
%   myGazeOriginSeries = GazeOriginSeries.read_stait('filepath\filename');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan, Thomas Dang

%% Class Definition
classdef GazeOriginSeries < TimeSeries
    %% Public Properties
    % Accessible to this class definition, subclass definitions, user
   properties (Access = public)

   end
   %% Protected Methods
   methods (Access = protected)
       
   end

   %% Public Static Methods
     methods (Access = public, Static = true)
         function ts = read_stait(fpath)
            ts = TimeSeriesBuilder.read_stait(fpath) ...
                                  .build(@GazeOriginSeries);
        end
   end
    %% Public Methods
    % Accessible to this class definition, subclass definitions, user
   methods (Access = public)
      function obj = GazeOriginSeries(varargin)
          % Call Superclass (TimeSeries) class constructor
          obj = obj@TimeSeries(varargin{:});
          obj.ConstructorHandle = @GazeOriginSeries;
      end

      function is_valid = check_standard(obj)
          %check data fields for required variable names
          requiredFields = {'time','location_x','location_y','location_z', ...
            'direction_x', 'direction_y','direction_z'};
          actualFields = obj.Data.Properties.VariableNames;

          for ix = 1:length(requiredFields)
              TF(ix,:) = strcmp(actualFields,requiredFields(ix));
          end
          
          if sum(sum(TF)) == length(requiredFields)
            is_valid = true;
          else
              is_valid = false;
              missingIx = ~find(sum(TF) == 1);
              error('Gaze data is missing required fields in data');
          end
      end

      function check_data(obj)
          requiredFields = {'time','location_x','location_y','location_z', ...
            'direction_x', 'direction_y','direction_z'};
          actual_fields = obj.Data.Properties.VariableNames;
          idx_has_field = ismember(requiredFields, actual_fields);

          if all(idx_has_field)
              disp('GazeOriginSeries contains all required fields.')
          else

              error(['GazeOriginSeries is missing the following required fields:', ...
                  sprintf('\n%s', requiredFields{~idx_has_field})])
          end
      end

   end
end