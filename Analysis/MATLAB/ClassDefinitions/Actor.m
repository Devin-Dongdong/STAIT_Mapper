%% Actor.m
% Actor represents any discrete entity in the experiment. This can include
% objects in the environment, human participants, non-human agents. This
% class collects TimeSeries relevant to the entity as well as permanent
% (Attributes) and transient (State) properties of the entity.
%
% Example Use -
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

classdef Actor < matlab.mixin.Copyable
    properties (GetAccess = public, SetAccess = protected)
        Attributes % Properties of this actor that never change (ex: id)
        State % Properties of this actor that can change (ex: visibility)
        Possessions = struct() % Structure containing the objects possessed by this actor
        Owner = struct() % Structure containing the objects that possess this actor
        Data % TimeSeries describing this actor - TODO - find more descriptive name
    end

    %% Public Static Methods
    methods (Access = public, Static = true)
        
        % Read an actor from the "expanded" format (one folder per actor
        % containing a folder of State tables (.pqt) and a .json containing
        % Attributes
        function actor = read_expanded(fpath)
            actor = ActorBuilder.read_expanded(fpath).build();
        end
    end

    %% Public Methods
    methods (Access = public)
        function obj = Actor(Attributes, State, Posessions, Owner, Data)
            obj.Attributes = Attributes;
            obj.State = State;
            obj.Data = Data;
        end

        function obj = add_posession(obj, new_posession)
            % Add new_posession to obj.Posessions
            name_new_posession = inputname(2);
            obj.Possessions.(name_new_posession) = new_posession;

            % Add this actor as owner of new_posession
            name_this_actor = inputname(1); %FIXME - cannot gurantee this this will be called from main -
            % Add a name property to actor to resolve ambiguity
            new_posession.add_owner(obj, name_this_actor);

        end

        function obj = drop_posession(obj, posession_name)
        end

        function obj = add_owner(obj, owner, name_owner)
            
            obj.Owner.(name_owner) = owner;

        end

        % FIXME - restrict access to this method to ActorCollection?
        function tbl = to_table(obj)
            tbl.Attributes = struct2table(obj.Attributes);
            tbl = struct2table(tbl);
        end
    end
end