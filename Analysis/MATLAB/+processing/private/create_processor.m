function fn_handle = create_processor(core_fn, varargin)
    % Possible other options - handle missing data, handle
    % wrapping/unwrapping

    p_wrapper = inputParser;
    p_wrapper.addParameter('EnableColumnSelection', false, @islogical);
    p_wrapper.addParameter('DropInputColumns',      false, @islogical);
    p_wrapper.addParameter('AddToInput',            true, @islogical);
    p_wrapper.addParameter('InterpolateNullData',   true, @islogical);
    p_wrapper.addParameter('UnwrapBeforeProcess',   true, @islogical);
    p_wrapper.addParameter('RewrapAfterProcess',    true, @islogical);
    p_wrapper.parse(varargin{:});

    process_config = p_wrapper.Results;
    
    fn_handle = @(ts, wrapper_varargin) process(ts, core_fn, process_config, wrapper_varargin);

    function ts_new = process(ts, core_fn, config, process_varargin)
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

        % Create copies of ts Properties
        Data = ts_orig.Data;
        Metadata = ts_orig.Metadata;
        IsAnomalous = ts_orig.IsAnomalous;
        IsMissing = ts_orig.IsMissing;
        DataAttributes = ts_orig.DataAttributes;
        History = ts_orig.History;

        %% Apply Config Options
        % Perform column selection
        if config.EnableColumnSelection && ~isempty(ColumnsToProcess)
            missing_col = setdiff(ColumnsToProcess, Data.Properties.VariableNames);
            assert(isempty(missing_col), 'Could not find columns: %s', strjoin(missing_col, ', '));
        else
            numeric_col = varfun(@isnumeric, Data, 'OutputFormat', 'Uniform');
            ColumnsToProcess = Data.Properties.VariableNames(numeric_col);
            if ismember('time', ColumnsToProcess)
                ColumnsToProcess(ismember(ColumnsToProcess, 'time')) = [];
            end
        end

        ts_to_process = ts_orig.keep(ColumnsToProcess);

        % Unwrap circular columns if enabled
        if config.UnwrapBeforeProcess
        end

        % Interpolate Missing data if enabled
        if config.InterpolateNullData
        end

        % Run core processing function
        [processed_Data, processed_Metadata, processed_IsAnomalous, ...
        processed_IsMissing, processed_DataAttributes, ...
        processesd_History] = core_fn(ts_to_process.Data, ts_to_process.Metadata, ...
            ts_to_process.IsAnomalous, ts_to_process.IsMissing, ...
            ts_to_process.DataAttributes, ts_to_process.History, core_varargin{:});
        
        % Re-wrap circular columns if enabled - Note - use circ state
        % BEFORE processing to determine which columns are rewrapped -
        % consider keeping three copies of data 1) untouched input 2)
        % preprocessed (steps before core fn) 3) processed/post-processed?
        % TODO - test for accumulation of error with repeated
        % wrapping/rewrapping caused by multiple processing steps

        if config.RewrapAfterProcess
        end

        % Create a new TimeSeries object
        new_ts_builder = TimeSeriesBuilder();
        new_ts_builder = new_ts_builder.add_Data(processed_Data);
        new_ts_builder = new_ts_builder.add_Metadata(processed_Metadata);
        new_ts_builder = new_ts_builder.add_IsAnomalous(processed_IsAnomalous);
        new_ts_builder = new_ts_builder.add_IsMissing(processed_IsMissing);
        new_ts_builder = new_ts_builder.add_DataAttributes(processed_DataAttributes);
        new_ts_builder = new_ts_builder.add_History(processesd_History);

        ts_processed = new_ts_builder.build(ts.ConstructorHandle);

        % Drop Input Columns is they aren't being kept
        if config.DropInputColumns
            ts_to_merge = ts_orig.drop(ColumnsToProcess);
        else
            ts_to_merge = ts_orig;
        end

        % Merge with input if enabled
        if config.AddToInput
            ts_new = ts_to_merge.concat(ts_processed);
        else
            ts_new = ts_processed;
        end

    end

end

