%% TimeSeries.m
% TimeSeries top-level class definition for STAIT timeseries data that 
% assumes filename provided has both a Parquet
% (.pqt) and JSON (.json) component
%
%   myData = TimeSeries.read_stait('filepath\filname');
%
%   See also GazeData, TrackerData 
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte, Jon Touryan

%% Class Definition
classdef TimeSeries < matlab.mixin.Copyable
    %% Public Properties
    % Accessible to this class definition, subclass definitions, user
    properties (GetAccess = public, SetAccess = protected)
        Data
        Metadata
        IsAnomalous
        IsMissing
        DataAttributes
        History
    end

    %% Protected Methods
    methods (Access = protected)

        function update_History(obj)
            workspace_names = {dbstack().name};

            if ~iscell(obj.History)
                obj.History = {workspace_names{2}};
            else
                obj.History = [obj.History; workspace_names(2)];
            end
        end

    end

    %% Public Static Methods
    methods (Access = public, Static = true)
        function ts = read_stait(fpath)
            % TODO - prevent reading new TimeSeries after one has been
            % loaded

            % Create a TimeSeriesBuilder from file, build TimeSeries
            ts = TimeSeriesBuilder.read_stait(fpath) ...
                                  .build(@TimeSeries);
        end

    end

    %% Public Methods
    % Accessible to this class definition, subclass definitions, user
    methods (Access = public)
        function obj = TimeSeries(Data, Metadata, IsAnomalous, IsMissing, DataAttributes, History)
            % FIXME - assert types
            obj.Data = Data;
            obj.Metadata = Metadata;
            obj.IsAnomalous = IsAnomalous;
            obj.IsMissing = IsMissing;
            obj.DataAttributes = DataAttributes; 
            obj.History = History;

        end
        % Remove columns
        function ts = drop(obj, col_names)
            assert(iscellstr(col_names), 'col_names must be a cell array of strings')
            ts = copy(obj);
            current_col_names = ts.Data.Properties.VariableNames;
            assert(~any(strcmp(col_names, 'time')), 'time cannot be dropped')
            
            idx_col_not_found = ~ismember(col_names, current_col_names);
            assert(~any(idx_col_not_found), 'Could not find one or more of col_names in .Data')

            ts.update_History();

            idx_current = ismember(current_col_names, col_names);
            ts.Data(:,idx_current) = [];

            % FIXME - Add check to IsAnomalous as well
            if ~isempty(ts.IsMissing)
                missing_col_names = ts.IsMissing.Properties.VariableNames;
                idx_current = ismember(missing_col_names, col_names);
                ts.IsMissing(:,idx_current) = [];
            end

        end

        % Pipe to apply generic function
        function ts = pipe(obj, function_handle, varargin)
            assert(isa(function_handle, 'function_handle'), 'Input to pipe must be a handle to a function that returns a TimeSeries')
            ts = copy(obj);
            ts = function_handle(ts, varargin{:});
            assert(isa(ts, 'TimeSeries'), 'Pipe functions must return a TimeSeries')

        end

        % Time Derivative
        function ts = derivative(obj)
            ts = copy(obj);
            ts.update_History();
            
            col_names = ts.Data.Properties.VariableNames;
            col_names = col_names(~strcmp('time', col_names));
            n_col = length(col_names);

            % FIXME - it may be preferable to pad the beginning of the data
            % with nan rather than zero. This would require updating
            % .IsMissing as well
            data = ts.Data{:,col_names};
            data = [zeros(1,n_col); diff(data) ./ diff(ts.Data.time/ts.Metadata.Timescaler)];
        
            ts.Data{:,col_names} = data;

            % FIXME - update units in DataAttributes
        end

        % Resample
        function ts = resample(obj, new_rate)
            assert(isnumeric(new_rate), 'new_rate must be numeric')
            ts = copy(obj);
            ts.update_History();

            col_names = ts.Data.Properties.VariableNames;
            col_names = col_names(~strcmp('time', col_names));
            % Resample .Data
            data = ts.Data{:, col_names};
            time = ts.Data.time/ts.Metadata.Timescaler;
            [new_data, new_time] = resample(data, time, new_rate);
        
            % Resample .IsMissing
            if ~isnan(ts.IsMissing)
                is_missing = double(ts.IsMissing{:,:}); % Convert to double to use interp1
                new_is_missing = logical(interp1(time, is_missing, new_time, 'nearest'));
                ts.IsMissing = array2table(new_is_missing, 'VariableNames', ts.IsMissing.Properties.VariableNames); 
            end

            % Replace .Data, update Metadata.SampleRate
            new_time = new_time * ts.Metadata.Timescaler;
            ts.Data = array2table([new_time, new_data], 'VariableNames', ts.Data.Properties.VariableNames);
            ts.Metadata.SampleRate = new_rate;
        
            % Replace missing values with NaN
            if ~isnan(ts.IsMissing)
                ts = mask_missing(ts);
            end
        end

        % Mask Missing Data with NaN
        function ts = mask_missing(obj)
            assert(~isempty(obj.IsMissing), 'No .IsMissing data available.')
            ts = copy(obj);
            
            col_names = ts.IsMissing.Properties.VariableNames;
            for idx_col = 1:length(col_names)
                ts.Data.(col_names{idx_col})(ts.IsMissing.(col_names{idx_col}),:) = deal(nan);
            end
        end

    end
end