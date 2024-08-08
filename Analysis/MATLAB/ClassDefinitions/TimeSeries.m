classdef TimeSeries < handle
   properties
      Data
      Metadata
   end
   methods
       function obj = TimeSeries(fpath)
           obj.read_data([fpath, '.pqt']);
           obj.read_meta([fpath, '.json']);
       end
      function read_data(obj, fpath)
        obj.Data = parquetread(fpath);
      end
      function read_meta(obj,fpath)
        fid = fopen(fpath);
        raw = fread(fid,inf);
        str = char(raw');
        fclose(fid);
        obj.Metadata = jsondecode(str);
      end

      function plotLocation(obj)
          time = double(obj.Data.time)/1e3;
          figure
          plot(time, obj.Data.location_x, 'r')
          hold on
          plot(time, obj.Data.location_y, 'g')
          plot(time, obj.Data.location_z, 'b')
          hold off
          grid on
          xlabel('Time (s)')
          ylabel('Distance (cm)')
          legend({'location_x', 'location_y', 'location_z'})
      end

   end
end