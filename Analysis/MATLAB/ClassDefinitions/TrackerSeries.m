%% TrackerSeries.mTrackerSeries
% TrackerSeries is a subclass of TimeSeries for STAIT timeseries data
% representing position and orientation of an actor in world coordinates.
% TrackerSeries inherits the TimeSeries class constructor and requires a path
% to a location containing a Parquet (.pqt) STAIT time-series file and its
% associated STAIT metadata JSON (.json) file.
%
% TrackerSeries extends the TimeSeries Class to include methods to check for
% compliance with STAIT Gaze Data formatting requirements.
%
% Example Use:
%   myTrackerSeries = TrackerSeries.read_stait('filepath\filename');
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan, Robert Smith, Thomas Dang

%% Class Definition
classdef TrackerSeries < TimeSeries

    %% Public Static Methods
    methods (Access = public, Static = true)
        % Create new TrackerSeries instance from data in split .pqt and .json
        % files
        function ts = read_stait(fpath)

            % Create a new TimeSeriesBuilder from file, build TrackerSeries
            % from it
            ts = TimeSeriesBuilder.read_stait(fpath) ...
                .build(@TrackerSeries);
        end
    end

    %% Public Methods
    % Accessible to this class definition, subclass definitions, user
    methods (Access = public)
        % Class Constructor
        function obj = TrackerSeries(varargin)
            % Call Superclass (TimeSeries) class constructor
            obj = obj@TimeSeries(varargin{:});
            obj.ConstructorHandle = @TrackerSeries;
        end

        function is_valid = check_standard(obj)
            %check data fields for required variable names
            requiredFields = {'time', 'location_x','location_y','location_z',...
                'forward_x','forward_y','forward_z', 'left_x', 'left_y',...
                'left_z', 'up_x', 'up_y', 'up_z'};
            actualFields = obj.Data.Properties.VariableNames;

            for ix = 1:length(requiredFields)
                TF(ix,:) = strcmp(actualFields,requiredFields(ix));
            end

            if sum(sum(TF)) == length(requiredFields)
                is_valid = true;
            else
                is_valid = false;
                missingIx = ~find(sum(TF) == 1);
                %%TO DO: add in missing column names to error message
                error('TrackerSeries is missing required fields in data');
            end
        end

        function check_data(obj)
            required_fields = {'time', 'location_x','location_y','location_z','forward_x','forward_y','forward_z', 'left_x', 'left_y', 'left_z', 'up_x', 'up_y', 'up_z'};
            actual_fields = obj.Data.Properties.VariableNames;
            idx_has_field = ismember(required_fields, actual_fields);
            if all(idx_has_field)
                disp('TrackerSeries contains all required fields.')
            else
                error(['TrackerSeries is missing the following required fields:', ...
                    sprintf('\n%s', required_fields{~idx_has_field})])
            end
        end

    end
end