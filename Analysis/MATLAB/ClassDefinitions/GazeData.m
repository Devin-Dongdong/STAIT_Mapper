%% GazeData.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Class Definition
classdef GazeData < TimeSeries
   properties
       Event
   end
   methods
      function checkData(obj)

          requiredFields = {'time','location_x','location_y','location_z', ...
            'direction_x', 'direction_y','direction_z'};
          actualFields = obj.Data.Properties.VariableNames;
          idx_hasField = ismember(requiredFields, actualFields);

          if all(idx_hasField)
              disp('GazeData contains all required fields.')
          else

              error(['GazeData is missing the following required fields:', ...
                  sprintf('\n%s', requiredFields{~idx_hasField})])
          end
      end

      function gaze_shift_event = detectGazeShifts(obj, cfg)
          % Determine if cfg was specified, set default values if not
          if nargin < 2
            cfg.minEventDuration = 0.05;
            cfg.velThresh = 1.5;
            cfg.maxEventDuration = 3;
            cfg.applySG = true;
            cfg.sgLength = 0.2; 
            cfg.applyMed = true;
            cfg.medLength = 0.2;
          end

          % Validate Gaze Data
          obj.checkData

          % Run detectGazeShifts
          time = double(obj.Data.time)/1e3; % FIXME - put time scaler in metadata, call it here to ensure proper conversion to seconds
          eyeUV = [obj.Data.direction_x, ...
                   obj.Data.direction_y, ...
                   obj.Data.direction_z];
          [StartTime, StopTime] = detectGazeShifts(eyeUV, time, cfg);

          % Construct an event table to store saccade start and stop times
          nRow = length(StartTime);
          Type = repmat({'Saccade'}, nRow,1);
          gaze_shift_event = table(Type, StartTime, StopTime);
          % gaze_shift_event = EventTable(Type, StartTime, StopTime);
          
          % Add gaze_shift_event to GazeData.event or create GazeData.event
          % if it doesn't exist
          %obj.addEvent(gaze_shift_event)
          obj.Event = gaze_shift_event;
      end

   end
end