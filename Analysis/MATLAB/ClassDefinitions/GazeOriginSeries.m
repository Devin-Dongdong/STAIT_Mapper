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

      function ts = add_horizon_angles(obj)
            % Useage: Add Azimuth and Elevation to GazeOriginSeries
            %
            % Example:
            %   gaze_ts = GazeOriginSeries.add_horizo_agnlesn();
            %
            % Input:
            %   Use dot notation to call method on object

          ts = copy(obj);
 
          % Extract components
          x = ts.Data.direction_x; % FORWARD
          y = ts.Data.direction_y; % LEFT
          z = ts.Data.direction_z; % UP

          % Compute azimuth (angle in XY-plane from FORWARD)
          horizon.azimuth = atan2(y, x); % Angle in Radians

          % Compute elevation (angle above XY-plane)
          horizon.elevation = atan2(z, sqrt(x.^2 + y.^2)); % Angle in Radians 

          % Convert struct to table and horizontally concatenate
          horizon_table = struct2table(horizon);
          horizon_table = [ts.Data(:,'time'), horizon_table];

          % create DataAttributes for new data
          DataAttributes = {'s', 'radians', 'radians'; ...
              'linear', 'circular', 'circular'; ...
              [-inf,inf], [-pi,pi], [-pi,pi]};
          DataAttributes = cell2table(DataAttributes, 'RowNames', {'Units', 'Manifold', 'Domain'}, ...
              'VariableNames', horizon_table.Properties.VariableNames);
          % create isMissing for new data
          if istable(ts.IsMissing)
            missing_array = repmat(ts.IsMissing.direction_x,1,length(fieldnames(horizon)));
            missing_table = array2table(missing_array,"VariableNames",fieldnames(horizon));
          else
              missing_table = NaN;
          end
          % Create a new ts to hold horizon data
          ts_horizon = TimeSeriesBuilder();
          ts_horizon.add_Data(horizon_table)...
              .add_DataAttributes(DataAttributes)...
              .add_IsMissing(missing_table)...
              .build(@GazeOriginSeries);
          % FIXME - add IsAnomalous for horizon data
          ts = TimeSeries.merge(ts, ts_horizon);
      end

      function [gaze_shift_event, velMag] = detect_gaze_shifts(obj, cfg)
          % Useage: Detect Saccades using Nystrom-Holmqvist method
          %
          % Example:
          %   [gaze_event, ~] = obj.detect_gaze_shifts(cfg) %replace '~' with 'variable_name' if velocity is not needed
          %
          % Input:
          %   config structure containing filter parameters
          %
          %   cfg.minEventDuration = 0.05;
          %   cfg.velThresh = 30; %deg/s
          %   cfg.maxEventDuration = 3;
          %   cfg.applySG = false;  % do not apply SGolay and Sinc at the same time
          %   cfg.sgLength = 0.2;
          %   cfg.applyMed = true;
          %   cfg.medLength = 0.2;

          % Determine if cfg was specified, set default values if not
          if nargin < 2

              cfg.minEventDuration = 0.05;
              cfg.velThresh = 200; %deg/s
              cfg.maxEventDuration = 1;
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

          % Run detectGazeShifts
          time = double(obj.time)/obj.Metadata.Timescaler; % conversion to seconds
          eye_unit_vector = [obj.direction_x, ...
              obj.direction_y, ...
              obj.direction_z];

          eye_unit_vector = eye_unit_vector./vecnorm(eye_unit_vector,2,2);

          [start_time, stop_time, velMag] = detectGazeShifts(eye_unit_vector, time, cfg);

          % Construct an event table to store saccade start and stop times
          n_row = length(start_time);
          type = repmat({'Saccade'}, n_row,1);
          gaze_shift_event = table(type, start_time, stop_time);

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

      function blink_event = detect_blink_events(obj,cfg)
          % Useage: Detects blinks by identifying the start and stop times of missing gaze data
          % Example:
          %   blink_event = obj.detect_blink_events(cfg)
          % Input:
          % config structure containg minimum and maximum event duration
          % cfg.minEventDuration = 0.010; % seconds
          % cfg.maxEventDuration = 3; % seconds


          %TODO: add additional condition where eye must "saccade down" atleast 13 degrees for it to be a blink (geng et al 2009).
          %      when blinking, the occlusion affects the gaze algorithm and appears to saccade due to decreasing pupil size (nystrom book p.240)

          ts = obj.copy();

          if nargin <2
              cfg.minEventDuration = 0.010; % seconds
              cfg.maxEventDuration = 3; % seconds
          end

          time = double(ts.time/ts.Metadata.Timescaler);

          % Get indices for non-missing data and compute time gaps (blinks)
          gaze_missing_ix = (~ts.IsMissing.location_x & ts.IsMissing.direction_x);
          gaze_not_missing_ix = ~gaze_missing_ix;

          time_not_missing = time(gaze_not_missing_ix);
          time_gap = diff(time_not_missing);

          % Obtain start and stop times
          start_time =  time_not_missing((time_gap > cfg.minEventDuration & time_gap < cfg.maxEventDuration));
          stop_time = time_not_missing(find(time_gap > cfg.minEventDuration & time_gap < cfg.maxEventDuration)+1);

          % Construct Event Table
          n_row = length(start_time);
          type = repmat({'Blink'}, n_row,1);
          blink_event = table(type, start_time, stop_time);

      end
   end
end