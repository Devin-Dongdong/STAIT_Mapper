%% TimeSeriesCollection.m
% TimeSeriesCollection combines TimeSeries objects into a cell array
% (Collection) for a compact representation of related TimeSeries.
% TimeSeriesCollection has simple add/drop methods for changing the
% contents of Collection. Additionally the .pipe method can be used, which
% will call the .pipe method of each TimeSeries contained in Collection.
% This can be convenient when identical processing is needed on a set of
% TimeSeries.
%
% Example Use:
%   head = TrackerData.read_stait('path/to/head')
%   gaze = GazeOriginSeries.read_stait('path/to/gaze')
%
%   tsc = TimeSeriesCollection();
%   tsc = tsc.add(gaze) ...
%            .add(head);
%
%   tsc = tsc.pipe(@process.resample, 200);
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte, Robert Smith

classdef TimeSeriesCollection < matlab.mixin.Copyable
    %% Public Properties
    properties (GetAccess = public, SetAccess = protected)
        Collection
    end

    %% Private Class Methods
    methods (Access = private)
        function tsc = class_method(obj, class_method_name, varargin)
            tsc = copy(obj);
            for idx_ts = 1:length(obj.Collection)
                assert(ismethod(tsc.Collection{idx_ts}, class_method_name), sprintf('Method %s is not defined for %s objects.', class_method_name, class(tsc.Collection{idx_ts})));
                tsc.Collection{idx_ts} = tsc.Collection{idx_ts}.(class_method_name)(varargin{:});
            end
        end
    end

    %% Public Class Methods
    methods (Access = public)

        function obj = TimeSeriesCollection()
            obj.Collection = {};       
        end

        function tsc = add(obj, ts)
            assert(isa(ts, 'TimeSeries'), 'Only TimeSeries objects can be added to a TimeSeries Collection.')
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

    end

end