%% ActorBuilder.m
% ActorBuilder seperates Actor class construction from the
% Actor class definition. This simplifies the process of creating a
% new instance of Actor
%
% Example Use -
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

classdef ActorBuilder < handle
    properties
        Attributes = []
        State = []
        Possessions = []
        Owner = []
        Data = []
    end

    %%
    methods (Static)
        function new_builder = read_expanded(fpath)
            1;
            Attributes = read_json(fullfile(fpath, 'attributes.json'));

            path_state = fullfile(fpath, 'State');
            list_state = dir([path_state, '/*.pqt']);
            list_state = {list_state(:).name}';

            State = [];
            for idx_state = 1:length(list_state)
                field_name = strrep(list_state{idx_state}, '.pqt', '');
                State.(field_name) = parquetread(fullfile(path_state, [list_state{idx_state}]));
            end

            new_builder = ActorBuilder() ...
                            .add_Attributes(Attributes) ...
                            .add_State(State);

        end
    end

    %%
    methods (Access = public)
        function obj = ActorBuilder()
            obj.Attributes = nan;
            obj.State = nan;
            obj.Possessions = nan;
            obj.Owner = nan;
            obj.Data = nan;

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

    %%
    methods (Access = protected, Static = true)
        function json_data = read_json(fpath)
            fid = fopen(fpath);
            raw = fread(fid,inf);
            str = char(raw');
            fclose(fid);
            json_data = jsondecode(str);
        end 
    end

end