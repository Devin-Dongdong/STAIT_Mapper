%% TimeSeriesBuilder.m
% TimeSeriesBuilder seperates TimeSeries class construction from the
% TimeSeries class definition. This simplifies the process of creating a
% new instance of TimeSeries
%
% Example Use - Copy .Data from a TimeSeries object. Modify the TimeSeries,
%  create a copy of the origingal TimeSeries object, replace the data with
%  the modified data:
%   head_orig = TrackerData.read_stait('filepath\filename');
%   data_orig = head_orig.data;
%   data_proc = my_fun(data_orig);
%   head_new = TimeSeriesBuilder.copy(head_orig) ...
%                               .add_Data(data_proc) ...
%                               .build(@TrackerData)
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte, Robert Smith

classdef TimeSeriesBuilder < handle
    properties
        Data
        Metadata
        IsAnomalous
        IsMissing
        DataAttributes
        History
        ConstructorHandle
    end

    %%
    methods (Static)
        function new_builder = copy(ts)
            new_builder = TimeSeriesBuilder();
            new_builder.Data = ts.Data;
            new_builder.Metadata = ts.Metadata;
            new_builder.IsAnomalous = ts.IsAnomalous;
            new_builder.IsMissing = ts.IsMissing;
            new_builder.DataAttributes = ts.DataAttributes;
            new_builder.History = ts.History;
            new_builder.ConstructorHandle = ts.ConstructorHandle;
        end

        function new_builder = read_stait(fpath)
            [Data, IsMissing] = TimeSeriesBuilder.read_data([fpath, '.pqt']);
            Metadata = TimeSeriesBuilder.read_json([fpath, '.json']);
            [Metadata, DataAttributes] = TimeSeriesBuilder.split_meta_attributes(Metadata);

            new_builder = TimeSeriesBuilder() ...
                .add_Data(Data) ...
                .add_IsMissing(IsMissing) ...
                .add_Metadata(Metadata) ...
                .add_DataAttributes(DataAttributes);

        end
    end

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

            Data = TimeSeriesBuilder.set_column_order(Data);
            [Data, IsMissing] = TimeSeriesBuilder.split_data_ismissing(Data);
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


    %%
    methods (Access = private)
        function is_valid = check_Data(obj)
            % Initialize warning_msg as a cell array
            warning_msg = {};

            % check that data is in a table
            table_check = istable(obj.Data);

            if table_check == 0
                warning_msg{end+1} = 'Data must be in a Table';
            end

            % check for 'time'
            column_names = obj.Data.Properties.VariableNames;
            if any(strcmp(column_names,'time'))
                time_check = 1;
            else
                time_check = 0;
                warning_msg{end+1} = 'Timeseries must contain a field for Time';
            end

            % loop through fields and check if data is numeric
            for x = 1:length(column_names)
                numeric_tf(x) = isnumeric(obj.Data{:, column_names{x}});
            end

            non_numeric_columns = find(numeric_tf == 0);
            
            if isempty(non_numeric_columns)
                numeric_check = 1;
            else
                numeric_check = 0;
                % Convert non-numeric column indices to a comma-separated string
                non_numeric_str = strjoin(arrayfun(@num2str, non_numeric_columns, 'UniformOutput', false), ', ');
                warning_msg{end+1} = ['Columns ', non_numeric_str, ' in data contain non-numeric types'];
            end

            % Final Check
            final_check = [table_check, time_check, numeric_check];
            has_zero = any(final_check == 0, 'all');

            if has_zero == 1
                is_valid = false;

                for i = 1:length(warning_msg)
                    warning(warning_msg{i});
                end

            else
                is_valid = true;
            end

            
        end

        function is_valid = check_Metadata(obj)
            TF = isnumeric(obj.Metadata.Timescaler);
            if TF == 1
                is_valid = true;
            else
                is_valid = false;
            end
        end
    
        function is_valid = check_IsAnomalous(obj)
        end

        function is_valid = check_IsMissing(obj)
        end

        function is_valid = check_DataAttributes(obj)
        end
    end


methods (Access = public)
    function obj = TimeSeriesBuilder()
        obj.Data = nan;
        obj.Metadata = nan;
        obj.IsAnomalous = nan;
        obj.IsMissing = nan;
        obj.DataAttributes = nan;
        obj.History = nan;
    end

    function obj = add_Data(obj, Data)
        obj.Data = Data;
        obj.check_Data;
    end

    function obj = add_Metadata(obj, Metadata)
        obj.Metadata = Metadata;
    end

    function obj = add_IsAnomalous(obj, IsAnomalous)
        obj.IsAnomalous = IsAnomalous;
    end

    function obj = add_IsMissing(obj, IsMissing)
        obj.IsMissing = IsMissing;
    end

    function obj = add_DataAttributes(obj, DataAttributes)
        obj.DataAttributes = DataAttributes;
    end

    function obj = add_History(obj, History)
        obj.History = History;
    end

    function obj = add_ConstructorHandle(obj, ConstructorHandle)
        obj.ConstructorHandle = ConstructorHandle;
    end

    function ts = build(obj, fn)
        % TODO - check that all required fields are populated and valid
        % Check if .Data has timeseries data with a time column
        % Check if metadata has required fields
        % Check if IsAnomalous is populated - create table if missing
        % Check if IsMissing is populated - create table if missing
        % Check that columns of DataAttributes match Data and contain
        % required information - populate any missing fields that can
        % be inferred from data (ex: range)
        if ~exist('fn', 'var')
            fn = obj.ConstructorHandle;
        end

        % Check for valid DataAttributes

        ts = fn(obj.Data, obj.Metadata, obj.IsAnomalous, ...
            obj.IsMissing, obj.DataAttributes, obj.History);

        % ts.check_standard();
    end
end

end