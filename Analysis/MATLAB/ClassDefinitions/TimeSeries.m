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
% Contributors: Mike Nonte, Jon Touryan, Robert Smith

%% Class Definition
classdef TimeSeries < matlab.mixin.Copyable & matlab.mixin.indexing.RedefinesDot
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

    properties (GetAccess = public, SetAccess = protected)
        ConstructorHandle
    end

    %% Protected Static Methods
    methods (Access = protected, Static = true)
       function write_json(data, fpath)
            fid = fopen([fpath, '.json'], 'w');
            data_encoded = jsonencode(data);
            fprintf(fid, '%s', data_encoded);
            fclose(fid);            
       end

       % TODO - move this out of function and/or update its use outside
       % this function to use new class method concat
      function ts_merged = merge(ts1, ts2)
            % Merges two timeseries horizontally
            % NOTE: KEEP PROTECTED UNTIL FULLY TESTED
            % TODO: handle mismatching TimeSeries class/subclass
            
            % Merge Data
            assert(height(ts1.Data) == height(ts2.Data), 'Sample numbers of TimeSeries do not match. Cannot merge these TimeSeries')
            col_names1 = ts1.Data.Properties.VariableNames;
            col_names2 = ts2.Data.Properties.VariableNames;
            col_names2(strcmp(col_names2,'time')) = [];
            
            Data = [ts1.Data(:, col_names1), ts2.Data(:, col_names2)];

            % Merge Metadata
            if ~isstruct(ts1.Metadata) && ~isstruct(ts2.Metadata)
                Metadata = nan;
            elseif isstruct(ts1.Metadata) && ~isstruct(ts2.Metadata)
                Metadata = ts1.Metadata;
            elseif ~isstruct(ts1.Metadata) && isstruct(ts2.Metadata)
                Metadata = ts2.Metadata;
            else
                % FIXME - merge Metadata if they do not match
                Metadata = ts1.Metadata;
            end
            
            % Merge IsAnomalous
            if ~istable(ts1.IsAnomalous) && ~istable(ts2.IsAnomalous)
                IsAnomalous = nan;
            elseif istable(ts1.IsAnomalous) && ~istable(ts2.IsAnomalous)
                IsAnomalous = ts1.IsAnomalous;
            elseif ~istable(ts1.IsAnomalous) && istable(ts2.IsAnomalous)
                IsAnomalous = ts2.IsAnomalous;                
            else
                assert(height(ts1.IsAnomalous) == height(ts2.IsAnomalous), 'Sample numbers of TimeSeries.IsAnomalous do not match. Cannot merge these TimeSeries')                
                IsAnomalous = [ts1.IsAnomalous, ts2.IsAnomalous];
            end
            
            % Merge IsMissing
            if ~istable(ts1.IsMissing) && ~istable(ts2.IsMissing)
                IsMissing = nan;
            elseif istable(ts1.IsMissing) && ~istable(ts2.IsMissing)
                IsMissing = ts1.IsMissing;
            elseif ~istable(ts1.IsMissing) && istable(ts2.IsMissing)
                IsMissing = ts2.IsMissing;                
            else
                assert(height(ts1.IsMissing) == height(ts2.IsMissing), 'Sample numbers of TimeSeries.IsMissing do not match. Cannot merge these TimeSeries')                
                IsMissing = [ts1.IsMissing, ts2.IsMissing];
            end

            % Merge DataAttributes
            if ~istable(ts1.DataAttributes) && ~istable(ts2.DataAttributes)
                DataAttributes = nan;
            elseif istable(ts1.DataAttributes) && ~istable(ts2.DataAttributes)
                DataAttributes = ts1.DataAttributes;
            elseif ~istable(ts1.DataAttributes) && istable(ts2.DataAttributes)
                DataAttributes = ts2.DataAttributes;
            else
                col_names1 = ts1.DataAttributes.Properties.VariableNames;
                col_names2 = ts2.DataAttributes.Properties.VariableNames;
                col_names2(strcmp(col_names2,'time')) = [];
                DataAttributes = [ts1.DataAttributes, ts2.DataAttributes(:,col_names2)];
            end

            % TODO: Consolidate type and set constructor handle
            
            ts_builder = TimeSeriesBuilder();
            ts_builder.add_Data(Data);
            ts_builder.add_Metadata(Metadata);
            ts_builder.add_IsAnomalous(IsAnomalous);
            ts_builder.add_IsMissing(IsMissing);
            ts_builder.add_DataAttributes(DataAttributes);

            % If both TimeSeries are of the same class, construct the merged
            % TimeSeries using that class - if not, construct the merged
            % TimeSeries as a generic TimeSeries
            if isa(ts2, class(ts2))
                ts_merged = ts_builder.build(ts1.ConstructorHandle);
            else
                ts_merged = ts_builder.build(@TimeSeries);
            end

        end
    end

    %% Protected Methods
    methods (Access = protected)
        function ts = rename_vars(obj, old_names, new_names)
            ts = copy(obj);
            current_vars = ts.Data.Properties.VariableNames;
            
            if contains(old_names, 'time')
                error('time column cannot be renamed')
            end

            idx_name_check = ismember(old_names, current_vars);
            if ~all(idx_name_check)
                error('Cound not find one or more names to replace in Data')
            end

            idx_to_rename = ismember(current_vars, old_names);
            current_vars(idx_to_rename) = new_names;

            ts.Data.Properties.VariableNames = current_vars;
            if istable(ts.IsMissing)
                ts.IsMissing.Properties.VariableNames = current_vars(~strcmp(current_vars,'time'));
            end
            if istable(ts.IsAnomalous)
                ts.IsAnomalous.Properties.VariableNames = current_vars(~strcmp(current_vars,'time'));
            end
            ts.DataAttributes.Properties.VariableNames = current_vars;

        end

        function update_History(obj)
            workspace_names = {dbstack().name};

            if ~iscell(obj.History)
                obj.History = {workspace_names{2}};
            else
                obj.History = [obj.History; workspace_names(2)];
            end
        end

        function ts = concat_horizontal(obj, ts_to_add)
            % Merges two timeseries horizontally
            % NOTE: KEEP PROTECTED UNTIL FULLY TESTED
            % TODO: handle mismatching TimeSeries class/subclass
            
            % Merge Data
            assert(height(obj.Data) == height(ts_to_add.Data), 'Sample numbers of TimeSeries do not match. Cannot merge these TimeSeries')
            col_names1 = obj.Data.Properties.VariableNames;
            col_names2 = ts_to_add.Data.Properties.VariableNames;
            col_names2(strcmp(col_names2,'time')) = [];

            % Handle repeated column names
            idx_repeated_col = ismember(col_names2, col_names1);
            if any(idx_repeated_col)
                new_col_names = cellfun(@(x) [x, '_'], col_names2(idx_repeated_col), 'UniformOutput', false);
                ts_to_add = ts_to_add.rename_vars(col_names2(idx_repeated_col), new_col_names);
                col_names2(idx_repeated_col) = new_col_names;
                1;
            end
            
            Data = [obj.Data(:, col_names1), ts_to_add.Data(:, col_names2)];

            % Merge Metadata
            if ~isstruct(obj.Metadata) && ~isstruct(ts_to_add.Metadata)
                Metadata = nan;
            elseif isstruct(obj.Metadata) && ~isstruct(ts_to_add.Metadata)
                Metadata = obj.Metadata;
            elseif ~isstruct(obj.Metadata) && isstruct(ts_to_add.Metadata)
                Metadata = ts_to_add.Metadata;
            else
                % FIXME - merge Metadata if they do not match
                Metadata = obj.Metadata;
            end
            
            % Merge IsAnomalous
            if ~istable(obj.IsAnomalous) && ~istable(ts_to_add.IsAnomalous)
                IsAnomalous = nan;
            elseif istable(obj.IsAnomalous) && ~istable(ts_to_add.IsAnomalous)
                IsAnomalous = obj.IsAnomalous;
            elseif ~istable(obj.IsAnomalous) && istable(ts_to_add.IsAnomalous)
                IsAnomalous = ts_to_add.IsAnomalous;                
            else
                assert(height(obj.IsAnomalous) == height(ts_to_add.IsAnomalous), 'Sample numbers of TimeSeries.IsAnomalous do not match. Cannot merge these TimeSeries')                
                IsAnomalous = [obj.IsAnomalous, ts_to_add.IsAnomalous];
            end
            
            % Merge IsMissing
            if ~istable(obj.IsMissing) && ~istable(ts_to_add.IsMissing)
                IsMissing = nan;
            elseif istable(obj.IsMissing) && ~istable(ts_to_add.IsMissing)
                IsMissing = obj.IsMissing;
            elseif ~istable(obj.IsMissing) && istable(ts_to_add.IsMissing)
                IsMissing = ts_to_add.IsMissing;                
            else
                assert(height(obj.IsMissing) == height(ts_to_add.IsMissing), 'Sample numbers of TimeSeries.IsMissing do not match. Cannot merge these TimeSeries')                
                IsMissing = [obj.IsMissing, ts_to_add.IsMissing];
            end

            % Merge DataAttributes
            if ~istable(obj.DataAttributes) && ~istable(ts_to_add.DataAttributes)
                DataAttributes = nan;
            elseif istable(obj.DataAttributes) && ~istable(ts_to_add.DataAttributes)
                DataAttributes = obj.DataAttributes;
            elseif ~istable(obj.DataAttributes) && istable(ts_to_add.DataAttributes)
                DataAttributes = ts_to_add.DataAttributes;
            else
                col_names1 = obj.DataAttributes.Properties.VariableNames;
                col_names2 = ts_to_add.DataAttributes.Properties.VariableNames;
                col_names2(strcmp(col_names2,'time')) = [];
                DataAttributes = [obj.DataAttributes, ts_to_add.DataAttributes(:,col_names2)];
            end

            % TODO: Consolidate type and set constructor handle
            
            ts_builder = TimeSeriesBuilder();
            ts_builder.add_Data(Data);
            ts_builder.add_Metadata(Metadata);
            ts_builder.add_IsAnomalous(IsAnomalous);
            ts_builder.add_IsMissing(IsMissing);
            ts_builder.add_DataAttributes(DataAttributes);

            % If both TimeSeries are of the same class, construct the merged
            % TimeSeries using that class - if not, construct the merged
            % TimeSeries as a generic TimeSeries
            if isa(ts_to_add, class(ts_to_add))
                ts = ts_builder.build(obj.ConstructorHandle);
            else
                ts = ts_builder.build(@TimeSeries);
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
            % FIXME - assert types, ensure TimeSeries is built from
            % TimeSeriesBuilder
            obj.Data = Data;
            obj.Metadata = Metadata;
            obj.IsAnomalous = IsAnomalous;
            obj.IsMissing = IsMissing;
            obj.DataAttributes = DataAttributes; 
            obj.History = History;
            obj.ConstructorHandle = @TimeSeries;

        end
        
        % Write data to split pqt and json files
       function write_stait(obj, fpath)
           ts = copy(obj);
           % Copy Metadata into new struct
           Metadata = ts.Metadata;

           % Convert DataAttributes to a struct of structs
           if isstruct(Metadata) && isprop(ts,'DataAttributes')
               col_names = ts.DataAttributes.Properties.VariableNames;
               row_names = ts.DataAttributes.Properties.RowNames;
               DataAttributes = [];
               for idx_col = 1:length(col_names)
                   DataAttributes.(col_names{idx_col}) = [];
                   for idx_row = 1:length(row_names)
                       DataAttributes.(col_names{idx_col}).(row_names{idx_row}) = ts.DataAttributes{row_names{idx_row}, col_names{idx_col}}{1};
                   end
               end
               Metadata.DataAttributes = DataAttributes;
           end
           % Metadata.History = ts.History;

           % Write Metadata to .json
           TimeSeries.write_json(Metadata, fpath);

           % Create a copy of Data table
           Data = ts.Data;

           % Append IsMissing if it exists
           if istable(ts.IsMissing)
               IsMissing = ts.IsMissing;
               col_names = IsMissing.Properties.VariableNames;
               col_names = strcat('is_missing_', col_names);
               IsMissing.Properties.VariableNames = col_names;
               Data = [Data, IsMissing];
           end

           % Append IsAnomalous if it exists
           if istable(ts.IsAnomalous)
               Data = [Data, ts.IsAnomalous];
           end

            % Write Data to parquet file
            parquetwrite([fpath, '.pqt'], Data);


       end
        
        % Remove columns
        function ts = drop(obj, col_names)
            % Drop specified columns from time series object
            %
            % Example:
            %    ts = obj.drop(col_names)
            % Input:
            %   col_names is a 1xN cell array of strings containing the field names of the columns to be dropped e.g. {'forward_x,'forward_y'}
           

            assert(iscellstr(col_names), 'col_names must be a cell array of strings. Type `help drop` for more information.')
            ts = copy(obj);
            current_col_names = ts.Data.Properties.VariableNames;
            assert(~any(strcmp(col_names, 'time')), 'time cannot be dropped')
            
            idx_col_not_found = ~ismember(col_names, current_col_names);
            assert(~any(idx_col_not_found), 'Could not find one or more of col_names in .Data')

            ts.update_History();

            idx_current = ismember(current_col_names, col_names);
            ts.Data(:,idx_current) = [];

            if istable(obj.IsMissing)
                missing_col_names = ts.IsMissing.Properties.VariableNames;
                idx_current = ismember(missing_col_names, col_names);
                ts.IsMissing(:,idx_current) = [];
            end

            if istable(obj.IsAnomalous)
                anomalous_col_names = ts.IsAnomalous.Properties.VariableNames;
                idx_current = ismember(anomalous_col_names, col_names);
                ts.IsAnomalous(:,idx_current) = [];
            end

            if istable(obj.DataAttributes)
                attributes_col_names = ts.DataAttributes.Properties.VariableNames;
                idx_current = ismember(attributes_col_names, col_names);
                ts.DataAttributes(:,idx_current) = [];
            end

        end
        
        % Keep Columns 
        function ts = keep(obj, col_names)
            % Keep specified columns from time series object
            %
            % Example:
            %    ts = obj.keep(col_names)
            % Input:
            %   col_names is a 1xN cell array of strings containing the field names of the columns to be kept e.g. {'forward_x,'forward_y'}

            assert(iscellstr(col_names), 'col_names must be a cell array of strings. Type `help keep` for more information.' )
            ts = copy(obj);
            current_col_names = ts.Data.Properties.VariableNames;
            
            % Ensure that 'time' is kept
            if ~ismember(col_names, 'time')
                col_names = ['time', col_names];
            end


            idx_col_found = ismember(col_names, current_col_names);
            assert(~any(idx_col_found == false), 'Could not find one or more of col_names in .Data')

            ts.update_History();

            idx_current = ismember(current_col_names, col_names);
            ts.Data(:,~idx_current) = [];

            if istable(obj.IsMissing)
                missing_col_names = ts.IsMissing.Properties.VariableNames;
                idx_current = ismember(missing_col_names, col_names);
                ts.IsMissing(:,~idx_current) = [];
            end

            if istable(obj.IsAnomalous)
                anomalous_col_names = ts.IsAnomalous.Properties.VariableNames;
                idx_current = ismember(anomalous_col_names, col_names);
                ts.IsAnomalous(:,~idx_current) = [];
            end

            if istable(obj.DataAttributes)
                attributes_col_names = ts.DataAttributes.Properties.VariableNames;
                idx_current = ismember(attributes_col_names, col_names);
                ts.DataAttributes(:,~idx_current) = [];
            end

        end
    
        % Merge this TimeSeries with another TimeSeries
        function ts = concat(obj, ts_to_add, dim)
            % Merges two timeseries horizontally
            % TODO: Add support for vertical vs horizontal concatenation
            % TODO: Add support for resampling to 
            if nargin < 3
                dim = 2;
            end

            switch dim
                case 1
                    error('Vertical concatenation not currently supported. Support to come in future update')
                case 2
                    ts = obj.concat_horizontal(ts_to_add);
                otherwise
                    error('Concatenation along this dimension not supported.')
            end

        end
        % Return a slice of current timeseries based on specified start and
        % stop times
        function ts_slice = slice_time(obj, start_time, stop_time)
            assert((start_time >= min(obj.Data.time) && (start_time <= max(obj.Data.time))), 'Slice start time is outside of timeseries temporal bounds.')
            assert((stop_time >= min(obj.Data.time) && (stop_time <= max(obj.Data.time))), 'Slice start time is outside of timeseries temporal bounds.')

            ts = copy(obj);
            idx_time = (ts.Data.time >= start_time) & (ts.Data.time <= stop_time);
        
            Data = ts.Data(idx_time,:);
            if istable(ts.IsMissing)
                IsMissing = ts.IsMissing(idx_time,:);
            else
                IsMissing = nan;
            end

            if istable(ts.IsAnomalous)
                IsAnomalous = ts.IsAnomalous(idx_time,:);
            else
                IsAnomalous = nan;
            end

            ts_builder = TimeSeriesBuilder.copy(ts);
            ts_builder.add_Data(Data);
            ts_builder.add_IsMissing(IsMissing);
            ts_builder.add_IsAnomalous(IsAnomalous);
            ts_slice = ts_builder.build();

        end

        % Pipe to apply user-defined function
        function ts = pipe(obj, function_handle, varargin)
            assert(isa(function_handle, 'function_handle'), 'Input to pipe must be a handle to a function that returns a TimeSeries')
            ts = copy(obj);
            ts.update_History();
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

            % Create a copy of data for processing and DataAttributes for
            % updating information
            data = ts.Data{:,col_names};

            
            % FIXME - Handle case where DataAttributes missing or Manifold
            % missing - default to lininterp OR throw error
            assert(istable(ts.DataAttributes), 'DataAttributes is missing. Cannot compute derivative without Manifold.');
            assert(any(ismember(ts.DataAttributes.Properties.RowNames, 'Manifold')), 'Manifold is missing from DataAttributes. Cannot compute derivative.')
            data_attributes = ts.DataAttributes(:,col_names);

            for idx_col = 1:length(col_names)
                this_col = col_names{idx_col};
                % Determine manifold of data in this column
                manifold = data_attributes{'Manifold', this_col}{1}; % FIXME - check DataAttributes importer to avoid unnecessary cell arrays
                
                switch manifold
                    case 'linear'
                        data(:, idx_col) = [0; double(diff(data(:,idx_col))) ./ double(diff(ts.Data.time/ts.Metadata.Timescaler))];

                    case 'circular'
                        domain = data_attributes{'Domain', this_col}{1};
                        tol = range(domain)/2;

                        data(:, idx_col) = unwrap(data(:, idx_col), tol);
                        data(:, idx_col) = [0; double(diff(data(:,idx_col))) ./ double(diff(ts.Data.time/ts.Metadata.Timescaler))];
                        
                        % Update manifold to linear - FIXME - check if this
                        % is always true of time derivative of circular
                        % data
                        data_attributes{'Manifold', this_col} = {'linear'};
                        data_attributes{'Domain', this_col} = {[-inf inf]};

                    case 'spherical'
                        warning(sprintf('Derivative of spherical data not currently supported. Skipping processing of %s', this_col))
                        continue

                    otherwise
                        warning(sprintf('Manifold type: %s not recognized. Skipping processing of %s', manifold, this_col));
                        continue
                end
                
                % Update Units
                data_attributes{'Units', this_col} = {[data_attributes{'Units', this_col}{1}, '/s']};

            end

            ts.Data{:,col_names} = data;
            ts.DataAttributes(:, col_names) = data_attributes;
        end

        % Resample
        function ts = resample(obj, new_rate)
            % Resample all columns of time-series to a specified frequency in Hertz 
            %
            % Example:
            %    ts = obj.resample(new_rate) 
            % Input:
            %   new_rate must be an integer or double value e.g. 500
            
            assert(isnumeric(new_rate), 'new_rate must be numeric. Type `help resample` for more information' )
            ts = copy(obj);
            ts.update_History();

            col_names = ts.Data.Properties.VariableNames;
            col_names = col_names(~strcmp('time', col_names));
            % Resample .Data
            data = ts.Data{:, col_names};
            time = ts.Data.time/ts.Metadata.Timescaler;
            [new_data, new_time] = resample(data, time, new_rate);
        
            % Resample .IsMissing
            if istable(ts.IsMissing)
                is_missing = double(ts.IsMissing{:,:}); % Convert to double to use interp1
                new_is_missing = logical(interp1(time, is_missing, new_time, 'nearest'));
                ts.IsMissing = array2table(new_is_missing, 'VariableNames', ts.IsMissing.Properties.VariableNames); 
            end

            % Replace .Data, update Metadata.SampleRate
            new_time = new_time * ts.Metadata.Timescaler;
            ts.Data = array2table([new_time, new_data], 'VariableNames', ts.Data.Properties.VariableNames);
            ts.Metadata.SampleRate = new_rate;
        
            % Replace missing values with NaN
            if istable(ts.IsMissing)
                ts = mask_missing(ts);
            end
        end

        % Resample to specific timepoints
        function ts = resample_by_timestamp(obj, timestamps, time_scaler)
            ts = copy(obj);

            % Check inputs
            assert(isnumeric(timestamps), 'timestamps must be numeric');
            assert(~any(isnan(timestamps)), 'timestamps cannot be NaN');

            if size(timestamps,2) > size(timestamps,1)
                timestamps = timestamps';
            end

            if size(timestamps,2) > 1
                error('timestamps must be a 1-D numeric vector')
            end

            % Convert to seconds
            timestamps = timestamps / time_scaler;

            % Attempt to estimate sample rate of new timestamps
            srate_new = median(1./diff(timestamps));
            1;

            % Get data to process
            col_names = ts.Data.Properties.VariableNames;
            col_names(strcmp(col_names, 'time')) = [];

            sig_orig = ts.Data{:, col_names};
            timestamps_orig = ts.Data.time / ts.Metadata.Timescaler;

            % Unwrap circular data
            idx_circular = find(strcmp(ts.DataAttributes{'Manifold', col_names}, 'circular'));

            if ~isempty(idx_circular)
                col_circular = col_names(idx_circular);
                for idx_col = 1:length(col_circular)
                    tol = range(ts.DataAttributes{'Domain', col_circular{idx_col}})/2;
                    sig_orig(:, idx_circular(idx_col)) = unwrap(sig_orig(:, idx_circular(idx_col)), tol, 1);
                end
            end


            % Perform resampling - check rates to determine if anti-alias
            % filter is needed

            % Rewrap if needed

            % Apply IsMissing Mask

            % Update IsMissing (may have new NaN values if timestamps
            % contains samples out of range


        end
        
        % Median Filter
        function ts = median_filt(obj, filter_order, col_names)
            ts = copy(obj);
            ts.update_History();

            % If list of channels to process is not specified, process all
            if ~exist('col_names')
                col_names = ts.Data.Properties.VariableNames;
                col_names(strcmp(col_names, 'time')) = [];
            end

            % Check inputs
            assert(isnumeric(filter_order), 'filter_order must be a numeric value');

            % Find matching columns
            idx_col = match_col_names(obj, col_names);

            % Apply Median Filter - TODO - add ability to interp missing
            % values before applying filter and mask off after
            % TODO - handle circular data with unwrap/rewrap!!!!
            sig_orig = ts.Data{:,idx_col};
            sig_filtered = medfilt1(sig_orig, filter_order);

            % TODO - check signal against domain

            % Replace original data with filtered data
            ts.Data{:,idx_col} = sig_filtered;            

        end

        % Mask Missing Data with NaN
        function ts = mask_missing(obj)
            ts = copy(obj);
            
            if istable(ts.IsMissing)
                col_names = ts.IsMissing.Properties.VariableNames;
                for idx_col = 1:length(col_names)
                    ts.Data.(col_names{idx_col})(ts.IsMissing.(col_names{idx_col}),:) = deal(nan);
                end
            else
                warning('IsMissing table is not populated. Skipping masking.')
            end
        end

    end

    %% Internal Methods
    methods (Access=protected)
        % Methods to handle dot indexing
        function varargout = dotReference(obj,indexOp)
            try
                [varargout{1:nargout}] = obj.Data.(indexOp);
            catch
                % FIXME - issue when parent directory of script using
                % TimeSeries dot-indexing is not on the path - R2023a
                parent_dir = {dbstack('-completenames').file};
                parent_dir = fileparts(parent_dir{end});
                addpath(parent_dir);
                [varargout{1:nargout}] = obj.Data.(indexOp);
            end
        end

        function dotAssign(varargin)
            error('Cannot assign new properties to TimeSeries')
        end
        
        function n = dotListLength(obj,indexOp,indexContext)
            try
                n = listLength(obj.Data,indexOp,indexContext);
            catch
                % FIXME - issue when parent directory of script using
                % TimeSeries dot-indexing is not on the path - R2023a
                parent_dir = {dbstack('-completenames').file};
                parent_dir = fileparts(parent_dir{end});
                addpath(parent_dir);
                n = listLength(obj.Data,indexOp,indexContext);
            end
        end

        % Internal methods to aid input checking
        function idx_col = match_col_names(obj, col_names)
            assert(iscellstr(col_names), 'chan_names must be a cell array of strings containing the names of the columns to be processed');
            assert(~any(strcmp(col_names, 'time')), 'time cannot be filtered');
            % Check if input col_names matches columns in .Data
            data_col = obj.Data.Properties.VariableNames;
            % data_col(strcmp(data_col, 'time')) = [];

            idx_mismatch = ~ismember(col_names, data_col);
            if any(idx_mismatch)
                error('Data does not contain column: %s Please check col_names input.', col_names{idx_mismatch});
            end

            % Identify columns to filter
            idx_col = ismember(data_col, col_names);
        end


        % Internal data processing methods
        function ts = interpolate_missing(obj, col_names)
            ts = copy(obj);
            ts.update_History();
            
            % TODO - check data attributes
            % TODO - check IsMissing

            % 


        end
    end

end