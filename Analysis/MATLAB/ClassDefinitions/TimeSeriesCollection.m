classdef TimeSeriesCollection < matlab.mixin.Copyable
    properties
        Collection
    end

    methods (Access = private)
        function tsc = class_method(obj, class_method_name, varargin)
            tsc = copy(obj);
            for idx_ts = 1:length(obj.Collection)
                assert(ismethod(tsc.Collection{idx_ts}, class_method_name), sprintf('Method %s is not defined for %s objects.', class_method_name, class(tsc.Collection{idx_ts})));
                tsc.Collection{idx_ts} = tsc.Collection{idx_ts}.(class_method_name)(varargin{:});
            end
        end
    end

    methods (Access = public)

        function obj = TimeSeriesCollection()
            obj.Collection = {};       
        end

        function tsc = add(obj, ts)
            assert(isa(ts, 'TimeSeries'), 'Only TimeSeries objects can be added to a TimeSeries Collection.')
            % FIXME - create a copy of tsc to modify and return
            tsc = copy(obj);
            tsc.Collection = [tsc.Collection, {ts}];

        end

        function tsc = drop(obj, idx_drop)
            assert(all(idx_drop >= 1), 'Drop index much be a valid integer greater than zero.')
            assert(all(idx_drop <= length(obj.Collection)), 'One or more drop indicies exceeds TimeSeries Collection size.')
            tsc = copy(obj);
            tsc.Collection(idx_drop) = [];
        end

        function tsc = pipe(obj, fn_handle, varargin)
            tsc = copy(obj);
            tsc = tsc.class_method('pipe', fn_handle, varargin{:});
        end

        function tsc = resample(obj, sample_rate)
            tsc = copy(obj);
            tsc = tsc.class_method('resample', sample_rate);
        end

        function tsc = derivative(obj)
            tsc = copy(obj);
            tsc = tsc.class_method('derivative');
        end
    end

end