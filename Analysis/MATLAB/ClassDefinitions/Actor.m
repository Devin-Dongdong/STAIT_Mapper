classdef Actor < matlab.mixin.Copyable
    properties (GetAccess = public, SetAccess = protected)
        Attributes
        State
        TimeSeries
    end

    methods (Access = public)
        function obj = Actor(Attributes, State, TimeSeries)
            obj.Attributes = Attributes;
            obj.State = State;
            obj.TimeSeries = TimeSeries;
        end
        % FIXME - restrict access to this method to ActorCollection?
        function tbl = to_table(obj)
            tbl.Attributes = struct2table(obj.Attributes);
            tbl = struct2table(tbl);
        end
    end
end