classdef GazeData < TimeSeries
   properties
       
   end
   methods
      function checkData(obj)
          requiredFields = {'time','comb_location_x','comb_location_y','comb_location_z', ...
            'comb_direction_x', 'comb_direction_y','comb_direction_z', ...
            'right_location_x', 'right_location_y','right_location_z', ...
            'right_direction_x','right_direction_y','right_direction_z', ...
            'left_location_x',  'left_location_y','left_location_z', ...
            'left_direction_x', 'left_direction_y','left_direction_z'};
          actualFields = obj.Data.Properties.VariableNames;
          idx_hasField = ismember(requiredFields, actualFields);
          if all(idx_hasField)
              disp('GazeData contains all required fields.')
          else

              error(['GazeData is missing the following required fields:', ...
                  sprintf('\n%s', requiredFields{~idx_hasField})])
          end
      end
   end
end