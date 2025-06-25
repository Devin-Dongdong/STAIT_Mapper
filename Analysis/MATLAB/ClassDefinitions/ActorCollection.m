%% ActorCollection.m
% ActorCollection stores multiple Actors and allows for filtering of Actors
%
% Example Use -
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

classdef ActorCollection < matlab.mixin.Copyable
    properties
        Collection
    end
    
    %% Public Static Methods
    methods (Access = public, Static = true)
        function actor_collection = read_expanded(fpath)
            list_actor = dir(fpath);
            list_actor = {list_actor(3:end).name}';

            actor_collection = ActorCollection();
            for idx_actor = 1:length(list_actor)
                new_actor = Actor.read_expanded(fullfile(fpath, list_actor{idx_actor}));
                actor_collection = actor_collection.add(new_actor);
            end
        end
    end

    %% Protected Methods
    methods (Access = protected)
        function tbl = to_table(obj)
            ac = copy(obj);
            this_collection = ac.Collection;
            n_actor = length(this_collection);
            % Create column names for table that will hold the collection
            % FIXME = check scale of n_actor to set correct number of
            % leading zeros
            col_names = sprintfc('Actor%03d', 1:n_actor);

            tbl = [];
            % Fixme - implement method to call to_tbl on all actors at once
            % rather than using a loop
            for idx_actor = 1:n_actor
                tbl.(col_names{idx_actor}) = this_collection(idx_actor).to_table;
            end
            tbl = struct2table(tbl);

        end
    end
    %% Public Methods
    methods (Access = public)
        function obj = ActorCollection()
            obj.Collection = [];
        end

        function ac = filter(obj, logic_fn)
            ac = copy(obj);
            idx = arrayfun(logic_fn, ac.Collection);
            ac.Collection = ac.Collection(idx);
        end

        function ac = filter_by_attributes(obj, field_name, logic_fn)
            ac = copy(obj);
            list_attr = [ac.Collection(:).Attributes];
            % TODO - Detect properties of column and apply arrayfun vs.
            % cellfun based on result
            
            % list_field = [list_attr(:).(field_name)];
            % idx = arrayfun(logic_fn, list_field);
            list_field = {list_attr(:).(field_name)};
            idx = cellfun(logic_fn, list_field);
            ac.Collection = ac.Collection(idx);
        end

        function ac = add(obj, actor)
            new_actor = copy(actor);
            ac = copy(obj);
            assert(isa(actor, 'Actor'), 'Only Actor objects can be added to an Actor Collection.')

            ac.Collection = [ac.Collection, new_actor];
        end

        function obj = drop(obj, idx_drop)
            assert(all(idx_drop >= 1), 'Drop index much be a valid integer greater than zero.')
            assert(all(idx_drop <= length(obj.Collection)), 'One or more drop indicies exceeds Actor Collection size.')
            
            ac = copy(obj);
            ac.Collection(idx_drop) = [];
        end

        function to_pqt(obj, fpath)
            tbl = obj.to_table();
            parquetwrite(fpath, tbl);
        end
        % TODO - smaller file size if you fully flatten (1 row) and save as
        % csv
        function to_csv(obj, fpath)
        end
    end
end