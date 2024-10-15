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

    %% Protected Static Methods
    % Accessible to this class definition, subclass definitions
    % These methods do not require obj and do not receive obj as an
    % argument when called
    methods (Access = protected, Static = true)
        function json_data = read_json(fpath)
            fid = fopen(fpath);
            raw = fread(fid,inf);
            str = char(raw');
            fclose(fid);
            json_data = jsondecode(str);
        end 
        
        function [Metadata, DataAttributes] = split_meta_attributes(Metadata)
            % FIXME - enforce checks on attributes, column names
            if isfield(Metadata, 'DataAttributes')
                DataAttributes = Metadata.DataAttributes;
                col_names = fields(DataAttributes);
                row_names = fields(DataAttributes.time);
                n_col = length(col_names);
                n_row = length(row_names);

                data = cell(n_row, n_col);

                for idx_row = 1:n_row
                    for idx_col = 1:n_col
                        data{idx_row, idx_col} = DataAttributes.(col_names{idx_col}).(row_names{idx_row});
                    end
                end

                DataAttributes = cell2table(data, 'VariableNames', col_names, 'RowNames', row_names);
                Metadata = rmfield(Metadata, 'DataAttributes');
            else
                DataAttributes = nan;
            end
            
        end

        function [Data, IsMissing] = read_data(fpath)
            % Read Parquet data into obj.Data table
            Data = parquetread(fpath);

            Data = TimeSeries.set_column_order(Data);
            [Data, IsMissing] = TimeSeries.split_data_ismissing(Data);
        end
        
        function Data = set_column_order(Data)
            col_names = Data.Properties.VariableNames;
            if ~ismember(col_names, 'time')
                error('time column is missing')
            end
        
            idx_time = find(strcmp(col_names, 'time'));
            if idx_time ~= 0
                Data = movevars(Data, 'time', 'Before', col_names{1});
            end            
            
        end

        function [Data, IsMissing] = split_data_ismissing(Data)
            % Detect if obj.Data has .is_missing_ columns
            column_names = Data.Properties.VariableNames;
            idx_is_missing = find(contains(column_names, 'is_missing_'));

            % TODO - Detect if any columns contain null values, append to
            % .is_missing_ if it exists, if not creat new IsMissing column
            if ~isempty(idx_is_missing)
                % Copy .is_missing_ columns of Data into IsMissing
                IsMissing = Data(:,idx_is_missing);
                column_names_missing = IsMissing.Properties.VariableNames;
                column_names_missing = strrep(column_names_missing, 'is_missing_', '');
                IsMissing.Properties.VariableNames = column_names_missing;

                % Remove .is_missing_ columns from Data
                Data(:, idx_is_missing) = [];
            else
                IsMissing = nan;
            end
        end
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
        function obj = read_stait(fpath)
            % FIXME - This implementation allows for loading new TimeSeries
            % from a loaded TimeSeries. This is an unintended use of
            % .from_file and should not be allowed. 

            % Intialize object: read both Parquet and JSON data files
            [Data, IsMissing] = TimeSeries.read_data([fpath, '.pqt']);
            Metadata = TimeSeries.read_json([fpath, '.json']);
            [Metadata, DataAttributes] = TimeSeries.split_meta_attributes(Metadata);

            obj = TimeSeries(Data, Metadata, nan, IsMissing, DataAttributes, nan);
        end
    end

    %% Public Methods
    % Accessible to this class definition, subclass definitions, user
    methods (Access = public)
        % Class contstructor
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
            if ~isempty(ts.IsMissing)
                is_missing = double(ts.IsMissing{:,:}); % Convert to double to use interp1
                new_is_missing = logical(interp1(time, is_missing, new_time, 'nearest'));
                ts.IsMissing = array2table(new_is_missing, 'VariableNames', ts.IsMissing.Properties.VariableNames); 
            end

            % Replace .Data, update Metadata.SampleRate
            new_time = new_time * ts.Metadata.Timescaler;
            ts.Data = array2table([new_time, new_data], 'VariableNames', ts.Data.Properties.VariableNames);
            ts.Metadata.SampleRate = new_rate;
        
            % Replace missing values with NaN
            if ~isempty(ts.IsMissing)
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