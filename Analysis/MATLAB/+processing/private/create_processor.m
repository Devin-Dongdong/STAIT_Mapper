function fn_handle = create_processor(core_fn, varargin)
    % Possible other options - handle missing data, handle
    % wrapping/unwrapping

    p_wrapper = inputParser;
    p_wrapper.addParameter('EnableColumnSelection', false, @islogical);
    p_wrapper.addParameter('ReplaceOriginal', false, @islogical);
    p_wrapper.addParameter('AppendToInputData', false, @islogical);
    p_wrapper.addParameter('InterpolateMissingData', false, @islogical);
    p_wrapper.addParameter('MaskMissingData', false, @islogical);
    p_wrapper.addParameter('UnwrapBeforeProcess', false, @islogical);
    p_wrapper.addParameter('RewrapAfterProcess', false, @islogical);
    p_wrapper.parse(varargin{:});

    process_config = p_wrapper.Results;
    
    fn_handle = @(ts, wrapper_varargin) process(ts, core_fn, process_config, wrapper_varargin);

    function ts_new = process(ts, core_fn, config, process_varargin)
        % Check that ts is a valid TimeSeries
        assert(isa(ts, 'TimeSeries'), 'Input must be a TimeSeries')

        % Parse Inputs
        p = inputParser;
        p.KeepUnmatched = true;
        p.addParameter('ColumnsToProcess', [], @(x) iscellstr(x) || isempty(x));
        p.parse(process_varargin{:});

        ColumnsToProcess = p.Results.ColumnsToProcess;
        core_varargin = namedargs2cell(p.Unmatched);

        % Create copies of ts Properties
        Data = ts.Data;
        Metadata = ts.Metadata;
        IsAnomalous = ts.IsAnomalous;
        IsMissing = ts.IsMissing;
        DataAttributes = ts.DataAttributes;
        History = ts.History;

        %% Apply Config Options
        % Perform column selection
        if config.EnableColumnSelection
            if isempty(ColumnsToProcess)
                numeric_col = varfun(@isnumeric, Data, 'OutputFormat', 'Uniform');
                ColumnsToProcess = Data.Properties.VariableNames(numeric_col);
                if ismember('time', ColumnsToProcess)
                    ColumnsToProcess(ismember(ColumnsToProcess, 'time')) = [];
                end
            else
                missing_col = setdiff(ColumnsToProcess, Data.Properties.VariableNames);
                assert(isempty(missing_col), 'Could not find columns: %s', strjoin(missing_col, ', '));
                ts = ts.keep(ColumnsToProcess);
            end
        end

        [processed_Data, processed_Metadata, processed_IsAnomalous, ...
        processed_IsMissing, processed_DataAttributes, ...
        processesd_History] = core_fn(ts.Data, ts.Metadata, ...
            ts.IsAnomalous, ts.IsMissing, ...
            ts.DataAttributes, ts.History, core_varargin{:});
        % ts_new = core_fn(copy(ts), fn_args{:});

        % Create a new TimeSeries object
        new_ts_builder = TimeSeriesBuilder();
        new_ts_builder = new_ts_builder.add_Data(processed_Data);
        new_ts_builder = new_ts_builder.add_Metadata(processed_Metadata);
        new_ts_builder = new_ts_builder.add_IsAnomalous(processed_IsAnomalous);
        new_ts_builder = new_ts_builder.add_IsMissing(processed_IsMissing);
        new_ts_builder = new_ts_builder.add_DataAttributes(processed_DataAttributes);
        new_ts_builder = new_ts_builder.add_History(processesd_History);

        ts_new = new_ts_builder.build(ts.ConstructorHandle);

        % If input columns are to be kept, merge with original ts

    end

end

