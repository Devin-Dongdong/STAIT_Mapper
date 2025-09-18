function fn_handle = create_processor(core_fn, varargin)
    % Possible other options - handle missing data, handle
    % wrapping/unwrapping

    p_wrapper = inputParser;
    p_wrapper.addParameter('EnableColumnSelection', false, @islogical);
    p_wrapper.addParameter('DropInputColumns',      false, @islogical);
    p_wrapper.addParameter('AddToInput',            true,  @islogical);
    p_wrapper.addParameter('InterpolateNullData',   true,  @islogical);
    p_wrapper.addParameter('UnwrapBeforeProcess',   true,  @islogical);
    p_wrapper.addParameter('RewrapAfterProcess',    true,  @islogical);
    p_wrapper.addParameter('OutputClassHandle', []);
    p_wrapper.parse(varargin{:});

    process_config = p_wrapper.Results;
    
    fn_handle = @(ts, wrapper_varargin) process(ts, core_fn, process_config, wrapper_varargin);

    function ts_processed = process(ts, core_fn, config, process_varargin)
        % Create a copy of ts
        ts_orig = copy(ts);

        % Check that ts is a valid TimeSeries
        % TODO - add allowed types as a config option
        assert(isa(ts, 'TimeSeries'), 'Input must be a TimeSeries')

        % Parse Inputs
        p = inputParser;
        p.KeepUnmatched = true;
        p.addParameter('ColumnsToProcess', [], @(x) iscellstr(x) || isempty(x));
        p.parse(process_varargin{:});

        ColumnsToProcess = p.Results.ColumnsToProcess;
        core_varargin = namedargs2cell(p.Unmatched);

        %% Apply Pre-Process Config Options
        % Perform column selection
        if config.EnableColumnSelection && ~isempty(ColumnsToProcess)
            missing_col = setdiff(ColumnsToProcess, ts_orig.Data.Properties.VariableNames);
            assert(isempty(missing_col), 'Could not find columns: %s', strjoin(missing_col, ', '));
        else
            numeric_col = varfun(@isnumeric, ts_orig.Data, 'OutputFormat', 'Uniform');
            ColumnsToProcess = ts_orig.Data.Properties.VariableNames(numeric_col);
            if ismember('time', ColumnsToProcess)
                ColumnsToProcess(ismember(ColumnsToProcess, 'time')) = [];
            end
        end

        ts_to_process = ts_orig.keep(ColumnsToProcess);
        
        % Interpolate Missing data if enabled - FIXME = handle cases where
        % start or end of data to be interpolated is NaN
        if config.InterpolateNullData
            list_col = ts_to_process.Data.Properties.VariableNames;
            list_col(strcmp(list_col,'time')) = [];

            for idx_col = 1:length(list_col)
                this_col = list_col{idx_col};
                this_data = ts_to_process.Data.(this_col);
                time = ts_to_process.Data.time;

                % Create a new builder
                ts_builder = TimeSeriesBuilder.copy(ts_to_process);

                % Make a copy of Data to process and a copy of IsMissing to
                % update
                Data_to_process = ts_to_process.Data;
                IsMissing_to_update = ts_to_process.IsMissing;

                idx_isnan = isnan(this_data);
                if any(idx_isnan)
                    if strcmpi(ts_to_process.DataAttributes{'Manifold',this_col}, 'circular')
                        domain = ts_to_process.DataAttributes{"Domain", this_col}{1};
                        tol = range(domain)/2;
                        this_data = unwrap(this_data, tol);
                        this_data(idx_isnan,:) = interp1(time(~idx_isnan), this_data(~idx_isnan), time(idx_isnan));
                        Data_to_process{:, this_col} = rewrap(this_data, tol);
                        Data_to_process{:, this_col} = fillmissing(Data_to_process{:, this_col}, 'nearest');
                        
                    else
                        new_data = interp1(time(~idx_isnan), this_data(~idx_isnan), time(idx_isnan));
                        Data_to_process{idx_isnan, this_col} = new_data;
                        Data_to_process{:, this_col} = fillmissing(Data_to_process{:, this_col}, 'nearest');
                    end
                    IsMissing_to_update{idx_isnan, this_col} = true(sum(idx_isnan),1);
                end

                % Add Processed data to builder and build
                ts_builder = ts_builder.add_Data(Data_to_process);
                ts_builder = ts_builder.add_IsMissing(IsMissing_to_update);
                ts_to_process = ts_builder.build();
            end
        end

        % Unwrap circular columns if enabled - TODO - implement unwrapping
        % somewhere else - probably in TimeSeries
        if config.UnwrapBeforeProcess
            % Identify Columns to process
            idx_circular = find(strcmp(ts_to_process.DataAttributes{'Manifold',:}, 'circular'));
            
            % If any circular columns are detected, proceed with unwrapping
            if any(idx_circular)
                list_unwrapped_col = ts_to_process.DataAttributes.Properties.VariableNames(idx_circular);
       
                % Create a new builder
                ts_builder = TimeSeriesBuilder.copy(ts_to_process);            
                
                for i = 1:length(idx_circular)
                    % Determine Tolerance Value
                    this_col = list_unwrapped_col{i};
                    tol = range(ts_to_process.DataAttributes{'Domain', this_col}{1}) / 2;
                    ts_builder.Data.(this_col) = unwrap(ts_builder.Data.(this_col), tol);
                    ts_builder.DataAttributes{'Manifold', this_col} = {'linear'};
                    ts_builder.DataAttributes{'Domain', this_col} = {[-inf, inf]};
                end
                ts_to_process = ts_builder.build();
            else
                list_unwrapped_col = [];
            end
            
        end
        
        %% Run Core Process
        % Run core processing function
        [processed_Data, processed_Metadata, processed_IsAnomalous, ...
        processed_IsMissing, processed_DataAttributes, ...
        processesd_History] = core_fn(ts_to_process.Data, ts_to_process.Metadata, ...
            ts_to_process.IsAnomalous, ts_to_process.IsMissing, ...
            ts_to_process.DataAttributes, ts_to_process.History, core_varargin{:});

        %% Run Post-Process Options
        % Re-wrap circular columns if enabled - Note - use circ state
        % BEFORE processing to determine which columns are rewrapped -
        % consider keeping three copies of data 1) untouched input 2)
        % preprocessed (steps before core fn) 3) processed/post-processed?
        % TODO - test for accumulation of error with repeated
        % wrapping/rewrapping caused by multiple processing steps
        % TODO - add comparison to original data - wrapping/unwrapping can
        % introduce error if the new sample times have changed - see
        % resample and resample_by_timestamp
        if config.RewrapAfterProcess && ~isempty(list_unwrapped_col)                      
            for i = 1:length(idx_circular)
                % Determine Tolerance Value
                this_col = list_unwrapped_col{i};
                % Get Tolerance from original data
                orig_domain = ts_orig.DataAttributes{'Domain', this_col}{1};
                tol = range(orig_domain) / 2;
                processed_Data.(this_col) = rewrap(processed_Data.(this_col), tol);
                processed_DataAttributes{'Manifold', this_col} = {'circular'};
                processed_DataAttributes{'Domain', this_col} = {orig_domain};
            end
        end

        if config.InterpolateNullData
            col_names = processed_IsMissing.Properties.VariableNames;
            for idx_col = 1:length(col_names)
                idx_missing = processed_IsMissing{:, col_names{idx_col}};
                processed_Data{idx_missing, col_names{idx_col}} = nan;
            end
        end

        % Drop Input Columns if they aren't being kept
        if config.DropInputColumns
            ts_orig = ts_orig.drop(ColumnsToProcess);
        end

        % Merge with input if enabled
        if config.AddToInput
            col_names_processed = processed_Data.Properties.VariableNames;
            col_names_to_merge = col_names_processed(~strcmp(col_names_processed, 'time'));
            
            processed_Data = [ts_orig.Data, processed_Data(:, col_names_to_merge)];
            processed_IsAnomalous = [ts_orig.IsAnomalous, processed_IsAnomalous];
            processed_IsMissing = [ts_orig.IsMissing, processed_IsMissing];
            processed_DataAttributes = [ts_orig.DataAttributes, processed_DataAttributes(:, col_names_to_merge)];
        end

        %% Build new ts
        new_ts_builder = TimeSeriesBuilder();
        new_ts_builder = new_ts_builder.add_Data(processed_Data);
        new_ts_builder = new_ts_builder.add_Metadata(processed_Metadata);
        new_ts_builder = new_ts_builder.add_IsAnomalous(processed_IsAnomalous);
        new_ts_builder = new_ts_builder.add_IsMissing(processed_IsMissing);
        new_ts_builder = new_ts_builder.add_DataAttributes(processed_DataAttributes);
        new_ts_builder = new_ts_builder.add_History(processesd_History);

        % If an output class constructor is specified, use it to build,
        % otherwise use the same class constructor as the input type
        if isempty(config.OutputClassHandle)
            ts_processed = new_ts_builder.build(ts.ConstructorHandle);
        else
            ts_processed = new_ts_builder.build(config.OutputClassHandle);
        end

    end

end

