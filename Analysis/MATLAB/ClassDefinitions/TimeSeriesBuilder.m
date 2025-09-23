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

    %% Public Static Methods
    methods (Access = public, Static)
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

    %% Protected Static Methods
    methods (Access = protected, Static = true)
        % Methods used to load and format data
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
        
        % Methods used to generate missing TimeSeries Properties
        function IsMissing = populate_IsMissing(Data)
        
            col_names = Data.Properties.VariableNames;
            dimension_data = size(Data);
            IsMissing = false(dimension_data(1),dimension_data(2)-1);
            IsMissing = array2table(IsMissing,"VariableNames",col_names(2:end));
        
        end
        
        function IsAnomalous = populate_IsAnomalous(Data)
        
            columnNames = Data.Properties.VariableNames;
            dimension_data = size(Data);
            IsAnomalous = false(dimension_data(1),dimension_data(2)-1);
            IsAnomalous = array2table(IsAnomalous,"VariableNames",columnNames(2:end));
        
        end
        
        % Validity checks for TimeSeries Properties
        function Data = check_Data(Data)        
            % Check that Data is a table
            if ~istable(Data)
                error('Data must be in a Table');
            end
        
            % Check for 'time' column in Data
            col_names = Data.Properties.VariableNames;
            if ~any(strcmp(col_names,'time'))
                 error('Timeseries data must contain a time column');
            end
        
            % Check that all columns of Data are numeric
            idx_numeric = varfun(@isnumeric, Data, 'InputVariables', col_names);
            idx_numeric = [idx_numeric{1,:}];
            if any(~idx_numeric)
                non_numeric_str = strjoin(col_names(~idx_numeric), ', ');
                error(['Columns: ', non_numeric_str, ' in Data are not numeric. TimeSeries Data must be numeric.']);
            end      
        end
        
        function Metadata = check_Metadata(Metadata)           
            % Check for valid Timescaler
            if ~isfield(Metadata, 'Timescaler')
                error('Metadata must contain a Timescaler field.')
            end

            if ~isnumeric(Metadata.Timescaler)
                error('Timescaler must be numeric');
            end
     
        end
        
        function IsAnomalous = check_IsAnomalous(IsAnomalous)       
            % Check that IsAnomalous is a Table
            if ~istable(IsAnomalous)
                error('IsAnnomalous must be a Table');
            end

            % Check that all columns contain binary values
            if ~all(all(ismember(table2array(IsAnomalous), [0 1])))
                error('IsAnnomalous may only contain zeroes or ones')
            end

            % Cast to logical
            IsAnomalous{:,:} = logical(IsAnomalous{:,:});  
        end
        
        function IsMissing = check_IsMissing(IsMissing)
            % Check that IsMissing is a Table
            if ~istable(IsMissing)
                error('IsMissing must be a Table');
            end

            % Check that IsMissing contains binary values
            if ~all(all(ismember(table2array(IsMissing), [0 1])))
                error('IsMissing may only contain zeroes or ones')
            end
        
            % Cast to logical
            IsMissing{:,:} = logical(IsMissing{:,:});
        end
        
        function DataAttributes = check_DataAttributes(DataAttributes)
            % Check Row and Variables names for required fields. e.g. time 
            req_row_list = {'Units','Manifold','Domain'};
            req_col_list = {'time'};
        
            DataAtr_RowNames = DataAttributes.Properties.RowNames;
            DataAtr_ColNames = DataAttributes.Properties.VariableNames;
        
            row_tf = ismember(req_row_list, DataAtr_RowNames);
            col_tf = ismember(req_col_list, DataAtr_ColNames);
        
            if ~all(row_tf)
                error('Data Attributes requires row variables - Units, Manifold, or Domain');
            end
        
            if ~all(col_tf)
                error('Data Attributes requires column variable - time');
            end
        
            % Check that entries in Manifold are supported
            supported_manifolds = {'linear', 'circular'};
            is_valid_manifold = all(ismember([DataAttributes{'Manifold',:}], supported_manifolds));
            if ~is_valid_manifold
                error('Invalid entry in DataAttributes Manifold')
            end
        
            % Check that entries of Domain are formatted correctly
            domain_vals = DataAttributes{'Domain',:};
            check_domain = @(x) isnumeric(x) && isvector(x) && numel(x)==2 && x(1)<x(2);
            is_valid_domain = all(cellfun(check_domain, domain_vals));    
            if ~is_valid_domain
                error('Invalid entry in DataAttributes Domain')
            end

            % Enforce rows in Domain
            DataAttributes{'Domain',:} = cellfun(@force_row, DataAttributes{'Domain',:}, 'UniformOutput', false);

            % Check for NaN in Units - NaN is numeric, causing 'Units' to
            % have mixed types - this causes issues with accessing and
            % modifying these variables. Replace NaN values with ''
            DataAttributes{'Units',:} = cellfun(@replace_nan_with_string, DataAttributes{'Units',:}, 'UniformOutput',false);
            
            % Functions
            function x = force_row(x)
                if ~isrow(x)
                    x = x';
                end
            end

            function x = replace_nan_with_string(x)
                if isnumeric(x) && isnan(x)
                    x = '';
                end
            end
        end
        
    end

    %% Protected Class Methods
    methods (Access = protected)
    end

    %% Public Class Methods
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
            Data = obj.check_Data(Data);
            obj.Data = Data;
            
        end
    
        function obj = add_Metadata(obj, Metadata)
            Metadata = obj.check_Metadata(Metadata);    
            obj.Metadata = Metadata;
        end
    
        function obj = add_IsAnomalous(obj, IsAnomalous)
            IsAnomalous = obj.check_IsAnomalous(IsAnomalous);
            obj.IsAnomalous = IsAnomalous;
        end
    
        function obj = add_IsMissing(obj, IsMissing)
            IsMissing = obj.check_IsMissing(IsMissing);
            obj.IsMissing = IsMissing;
        end
    
        function obj = add_DataAttributes(obj, DataAttributes)
            DataAttributes = obj.check_DataAttributes(DataAttributes);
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
            
            % check for data
            if ~istable(obj.Data)
                error('Data is a required property to build a TimeSeries');
            end
    
            % check for Metadata
            if ~isprop(obj,'Metadata')
                error('Metadata is a required property to build a TimeSeries')
            end
            
            if ~isfield(obj.Metadata,'Timescaler')
                error('Metadata requires a field for Timescaler');
            end
    
            % check for Data Attributes
            if ~isprop(obj,'DataAttributes')
                error('Metadata is a required property to build a TimeSeries')
            end
    
            if ~(length(obj.Data.Properties.VariableNames) == length(obj.DataAttributes.Properties.VariableNames))
                error('Data Attributes must contain same column names as Data');
            end
    
            obj.check_DataAttributes(obj.DataAttributes); % run deep check
    
            % check for IsAnomalous
            if ~istable(obj.IsAnomalous)
                IsAnomalous = obj.populate_IsAnomalous(obj.Data);
                obj.add_IsAnomalous(IsAnomalous);
            end
            
            % check for IsMissing
            if ~istable(obj.IsMissing)
                IsMissing = obj.populate_IsMissing(obj.Data);
                obj.add_IsMissing(IsMissing);
            end
    
            if ~exist('fn', 'var')
                fn = obj.ConstructorHandle;
            end
            
            ts = fn(obj.Data, obj.Metadata, obj.IsAnomalous, ...
                obj.IsMissing, obj.DataAttributes, obj.History);
            
            is_valid = ts.check_standard;
    
            if ~is_valid
                warning('Cannot build due to non-compliance with data standard. Please check STAIT standard requirements');
            end
    
        end
    end

end