classdef ActorBuilder < handle
    properties
        Attributes = []
        State = []
        Possessions = []
        Owner = []
        Data = []
    end

    methods (Access = public)
        function obj = ActorBuilder()

        end

        function obj = add_Attributes(obj, Attributes)
            obj.Attributes = Attributes;
        end

        function obj = add_State(obj, State)
            obj.State = State;
        end

        function obj = add_Possessions(obj, Possessions)
            assert(isstruct(Posessions), 'Posessions must be a structure')
            obj.Possessions = Possessions;
        end

        function obj = add_Owner(obj, Owner)
            obj.Owner = Owner;
        end

        function obj = add_Data(obj, Data)
            assert(isa(Data, 'TimeSeriesCollection'), 'Data must be a TimeSeriesCollection')
            obj.Data = Data;
        end

        function actor = build(obj)
            actor = Actor(obj.Attributes, obj.State, obj.Possessions, obj.Owner, obj.Data);
        end
    end



end