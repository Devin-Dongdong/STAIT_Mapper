%% GazeData.m
% GazeData is a subclass of TimeSeries for STAIT timeseries data
% representing gaze of an actor. GazeData inherits the TimeSeries class
% constructor and requires a path to a location containing a Parquet
% (.pqt) STAIT time-series file and its associated STAIT metadata JSON
% (.json) file.
%
% GazeData extends the TimeSeries Class to include methods to check for
% compliance with STAIT Gaze Data formatting requirements and methods
% specific to the analysis of gaze data, such as the detection of gaze
% shifts.
%
% Example Use:
%   myGazeData = GazeData.read_stait('filepath\filename');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan 

%% Class Definition
classdef GazeData < TimeSeries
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
                                  .build(@GazeData);
        end
   end
    %% Public Methods
    % Accessible to this class definition, subclass definitions, user
   methods (Access = public)
      function obj = GazeData(varargin)
          % Call Superclass (TimeSeries) class constructor
          obj = obj@TimeSeries(varargin{:});
      end
      
      function check_data(obj)
          requiredFields = {'time','location_x','location_y','location_z', ...
            'direction_x', 'direction_y','direction_z'};
          actual_fields = obj.Data.Properties.VariableNames;
          idx_has_field = ismember(requiredFields, actual_fields);

          if all(idx_has_field)
              disp('GazeData contains all required fields.')
          else

              error(['GazeData is missing the following required fields:', ...
                  sprintf('\n%s', requiredFields{~idx_has_field})])
          end
      end

      function gaze_shift_event = detect_gaze_shifts(obj, cfg)
            % Useage: Detect Saccades using Nystrom-Holmqvist method
            %
            % Example:
            %   gaze_events = obj.detect_gaze_shifts(cfg)
            %
            % Input:
            %   config structure containing filter parameters
            %
            %   cfg.minEventDuration = 0.05;
            %   cfg.velThresh = 1.5;
            %   cfg.maxEventDuration = 3;
            %   cfg.applySG = false;  % do not apply SGolay and Sinc at the same time
            %   cfg.sgLength = 0.2;
            %   cfg.applySinc = true; % do not apply SGolay and Sinc at the same time
            %   cfg.sincLength = 0.2;
            %   cfg.sincFC = 12; % corner frequency Hz
            %   cfg.applyMed = true;
            %   cfg.medLength = 0.2;

          % Determine if cfg was specified, set default values if not
          if nargin < 2

              cfg.minEventDuration = 0.05;
              cfg.velThresh = 1.5;
              cfg.maxEventDuration = 3;
              cfg.applySG = false;
              cfg.sgLength = 0.2;
              cfg.applySinc = true;
              cfg.sincLength = 0.2;
              cfg.sincFC = 12; % corner frequency Hz
              cfg.applyMed = true;
              cfg.medLength = 0.2;

              warning('Default config used. Please specify cfg parameters in main script and pass into function')
              help detect_gaze_shifts

          end
          % Validate Gaze Data
          obj.check_data

          % Run detectGazeShifts
          time = double(obj.Data.time)/1e3; % FIXME - put time scaler in metadata, call it here to ensure proper conversion to seconds
          eye_unit_vector = [obj.Data.direction_x, ...
                           obj.Data.direction_y, ...
                           obj.Data.direction_z];

          [start_time, stop_time] = detectGazeShifts(eye_unit_vector, time, cfg);

          % Construct an event table to store saccade start and stop times
          n_row = length(start_time);
          type = repmat({'Saccade'}, n_row,1);
          gaze_shift_event = table(type, start_time, stop_time);

      end

   end
end