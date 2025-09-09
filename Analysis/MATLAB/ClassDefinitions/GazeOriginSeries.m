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

      function [fixation_event,velMag] = detect_gaze_fixations(obj, cfg)
          % Useage: Detect Fixations using an IVT method based on Nystrom-Holmqvist 
          %
          % Example:
          %   [fixation_event, ~] = obj.detect_gaze_shifts(cfg) %replace '~' with 'variable_name' if velocity is not needed
          %
          % Input:
          %   config structure containing filter parameters
          %
          %   cfg.minEventDuration = 0.2; %in seconds
          %   cfg.velThresh = 10; %deg/s 
          %   cfg.maxEventDuration = 2; %in seconds
          %   cfg.applySG = false;  
          %   cfg.sgLength = 0.2;
          %   cfg.applyMed = true;
          %   cfg.medLength = 0.2;

          % Determine if cfg was specified, set default values if not
          if nargin < 2

              cfg.minEventDuration = 0.2; % in seconds
              cfg.velThresh = 30; % deg/s
              cfg.maxEventDuration = 2; % in seconds
              cfg.applySG = true;
              cfg.sgLength = 0.2;
              cfg.applyMed = true;
              cfg.medLength = 0.2;

              %warning('Default config used. Please specify cfg parameters in main script and pass into function')
              %help detect_gaze_shifts
              %TODO revisit after implementing config parser

          end

          % Validate Gaze Data
          obj.check_data

          % Run detectGazeFixations
          time = double(obj.time)/obj.Metadata.Timescaler;
          eye_unit_vector = [obj.direction_x, ...
              obj.direction_y, ...
              obj.direction_z];

          [start_time, stop_time, velMag] = detectGazeFixations(eye_unit_vector, time, cfg);

          % Construct an event table to store Fixation start and stop times
          n_row = length(start_time);
          type = repmat({'Fixation'}, n_row,1);
          fixation_event = table(type, start_time, stop_time);

      end

   end
end