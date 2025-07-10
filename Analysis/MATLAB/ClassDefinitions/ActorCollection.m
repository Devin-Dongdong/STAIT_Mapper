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

        function description = describe(obj)
            Attributes = obj.describe_Attributes();
            State = obj.describe_State();
            description = struct('Attributes', Attributes, ...
                'State', State);
        end
        
        function tbl = describe_Attributes(obj)
            ac = copy(obj);
            collection = ac.Collection;

            % Create cell array to store all attributes - this makes
            % searching attributes easier and works even if attribute field
            % names differ across actors
            attr_cell = {collection(:).Attributes};

            % Get all unique Attribute names
            attr_fields = cellfun(@fieldnames, attr_cell, 'UniformOutput', false)';
            attr_fields = vertcat(attr_fields{:});
            attribute_name = unique(attr_fields);
            n_attributes = length(attribute_name);

            n_actors_w_attr = nan(n_attributes,1);
            value_type = repmat({nan}, n_attributes,1);
            n_unique_values = nan(n_attributes,1);
            list_unique_values = repmat({nan}, n_attributes,1);
            count_unique_values = repmat({nan}, n_attributes,1);
            mean_value = nan(n_attributes,1);
            sd_value = nan(n_attributes,1);
            median_value = nan(n_attributes,1);
            med_abs_dev_value = nan(n_attributes,1);

            for idx_attr = 1:length(attribute_name)
                % Create an ActorCollection containing only Actors that
                % possess this Attribute
                actors_with_attr = ac.filter(@(x) isfield(x.Attributes,attribute_name{idx_attr}));
                
                n_actors_w_attr(idx_attr,1) = length(actors_with_attr.Collection);
                
                % Determine if the attribute is numeric, logical, or other
                % is_numeric = isnumeric(actors_with_attr.Collection(1).Attributes.(attribute_name{idx_attr}));
                % is_logical = islogical(actors_with_attr.Collection(1).Attributes.(attribute_name{idx_attr}));
                % is_empty = isempty(actors_with_attr.Collection(1).Attributes.(attribute_name{idx_attr}));

                % Determine if Attribute is a single value or an array/cell
                % arry of values
                Attributes = {actors_with_attr.Collection(:).Attributes};
                attr_values = [cellfun(@(x) x.(attribute_name{idx_attr}), Attributes, 'UniformOutput', false)];
                
                
                % Flatten attr_values if the attribute value has more than
                % one value (ex cell array or array) - exclude character
                % arrays
                if any(cellfun(@(x) numel(x)>1, attr_values)) && ...
                        ~any(cellfun(@ischar, attr_values))
                    attr_values = cellfun(@(x) reshape(x, [], 1), attr_values, 'UniformOutput',false);
                    attr_values = vertcat(attr_values{:})';
                end

                % Remove empty cells
                idx_isempty = cellfun(@isempty, attr_values);
                if any(idx_isempty)
                    attr_values(1,idx_isempty) = {nan};
                end

                % Get class of attribute values
                value_type{idx_attr,1} = unique(cellfun(@class, attr_values, 'UniformOutput', false));

                % Determine if values are numeric or not to determine which
                % set of information to log about the attribute
                is_numeric = isnumeric(attr_values{1});

                if is_numeric
                    % If values are numeric, log stats about the values
                    attr_values = [attr_values{:}];
                    mean_value(idx_attr,1) = nanmean(attr_values);
                    sd_value(idx_attr,1) = nanstd(attr_values);
                    median_value(idx_attr,1) = nanmedian(attr_values);
                    med_abs_dev_value(idx_attr,1) = mad(attr_values(~isnan(attr_values)));
                else
                    % If values are not numeric, compute information on
                    % unique values and how often they occur
                    if islogical(attr_values{1})
                        attr_values = [attr_values{:}];
                    end
                    [list_unique_values{idx_attr,1},~,ic] = unique(attr_values);
                    n_unique_values(idx_attr,1) = length(list_unique_values{idx_attr,1});
                    count_unique_values{idx_attr,1} = accumarray(ic,1)';
                end

            end
            tbl = table(attribute_name, n_actors_w_attr, value_type,...
            n_unique_values, list_unique_values, ...
            count_unique_values, mean_value, sd_value, ...
            median_value, med_abs_dev_value);
            
        end

        function tbl = describe_State(obj)
            ac = copy(obj);
            collection = ac.Collection;

            % Create cell array to store all state - this makes
            % searching state easier and works even if state field
            % names differ across actors
            state_cell = {collection(:).State};

            % Get all unique State names
            state_fields = cellfun(@fieldnames, state_cell, 'UniformOutput', false)';
            state_fields = vertcat(state_fields{:});
            state_name = unique(state_fields);
            n_state = length(state_name);

            % Initialize columns for table
            n_actors_w_state = nan(n_state,1);
            mean_n_state_events = nan(n_state,1);
            mean_state_event_duration = nan(n_state,1);
            
            % Loop through states, get actors that have that state, get
            % info
            for idx_state = 1:length(state_name)
                % Create an ActorCollection containing only Actors that
                % possess this State
                actors_with_state = ac.filter(@(x) isfield(x.State,state_name{idx_state}));

                % Count number of actors with this state and store
                n_actors_w_state(idx_state,1) = length(actors_with_state.Collection);

                % Get the typical number of state events in this state
                collection = actors_with_state.Collection;
                state = {collection(:).State};
                state_tbl = cellfun(@(x) x.(state_name{idx_state}), state, 'UniformOutput', false);

                mean_n_state_events(idx_state,1) = mean(cellfun(@(x) length(x.start_time),state_tbl));
                mean_state_event_duration(idx_state,1) = nanmean(cellfun(@(x) mean(x.stop_time-x.start_time), state_tbl));

            end
            tbl = table(state_name, n_actors_w_state, mean_n_state_events, mean_state_event_duration);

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