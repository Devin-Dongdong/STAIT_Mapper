classdef HeadData < TimeSeries
   properties
       
   end
   methods
      function checkData(obj)
          requiredFields = {'time', 'location_x','location_y','location_z','forward_x','forward_y','forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z'};
          actualFields = obj.Data.Properties.VariableNames;
          idx_hasField = ismember(requiredFields, actualFields);
          if all(idx_hasField)
              disp('HeadData contains all required fields.')
          else

              error(['HeadData is missing the following required fields:', ...
                  sprintf('\n%s', requiredFields{~idx_hasField})])
          end
      end
   end
end