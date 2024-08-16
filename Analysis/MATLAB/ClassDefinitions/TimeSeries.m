%% TimeSeries.m
% TimeSeries top-level class definition for STAIT timeseries data that assumes filename provided has both a Parquet
% (.pqt) and JSON (.json) component
%
%   myData = TimeSeries('filepath\filname')
%
%   See also GazeData, TrackerData 
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan

%% Class Definition
classdef TimeSeries < handle

    properties
        Data
        Metadata
    end

    methods
        function obj = TimeSeries(fpath)
            % Intialize object: read both Parquet and JSON data files
            obj.read_data([fpath, '.pqt']);
            obj.read_meta([fpath, '.json']);
        end

        function read_data(obj, fpath)
            % Read Parquet data into obj.Data table
            obj.Data = parquetread(fpath);
        end
        
        function read_meta(obj,fpath)
            %  Read JSON data into obj.Metadata structure
            fid = fopen(fpath);
            raw = fread(fid,inf);
            str = char(raw');
            fclose(fid);
            obj.Metadata = jsondecode(str);
        end

        function plotLocation(obj)
            % Plot timeseries data of X, Y, Z locations
            time = double(obj.Data.time)/1e3;   % ms to seconds
            figure
            plot(time, obj.Data.location_x, 'r'); hold on
            plot(time, obj.Data.location_y, 'g')
            plot(time, obj.Data.location_z, 'b')
            grid on
            xlabel('Time (s)')
            ylabel('Distance (cm)')
            legend({'location_x', 'location_y', 'location_z'})
        end

    end
end