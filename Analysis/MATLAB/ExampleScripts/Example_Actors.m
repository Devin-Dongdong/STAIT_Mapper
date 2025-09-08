%% Example_Actors.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte

%% Add STAIT to Path
stait_path = 'C:\Users\mnonte\Documents\MATLAB\STAIT\';
addpath(genpath(stait_path))

%% Clear Workspace
close all
clear
clc

%%
path_root = 'C:\Users\mnonte\data\STRIKE\Study';
path_actors = fullfile(path_root, 'level00', 'S00', 'Actors');

%% Example 1 - Use Actor.read_expanded to load data from a single actor into
% an Actor
path_actor001 = fullfile(path_actors, 'Actor001');
actor_001 = Actor.read_expanded(path_actor001);

%% Example 2 - Load a folder of actor folders into an ActorCollection using 
% ActorCollection.read_expanded
my_actor_collection = ActorCollection.read_expanded(path_actors);

%% Example 3 - Filter the actor collection using values stored in Actor.Attributes

% Name of the field in Actor.Attributes that we want to pass to our filter
attribute_name = 'name';

% This defines a function handle to use when filtering. When passed to the
% filter method, each Actor will be passed into this function individually.
% This function must return a single boolean (true/false) value. The
% ActorCollection will determine which Actors meet the filter criteria
% (function returns true for these Actors) and will return a new
% ActorCollection that only contains those Actors. You can use this to
% select only the Actors that are relevant to your analysis. Here we are
% using the function contains() to determine if the name of each actor
% contains the string 'BadGuy'. In STRIKE, npc Actors have 'BadGuy' as part
% of their name. This will return an ActorCollection that only includes
% npcs. The function format used here is an Anonymous Function. For more
% information on how to create your own Anonymous Function see:
% https://www.mathworks.com/help/matlab/matlab_prog/anonymous-functions.html
fn_handle = @(x) contains(x, 'BadGuy');

% Pass function reference to filter_by_attributes. Functions used in this
% way must meet these criteria:
% 1) Accepts an Actor object as input
% 2) Returns a single boolean value (true/false)
npcs = my_actor_collection.filter_by_attributes('name', fn_handle);


%% Example 4 - Use a custom function to filter ActorCollection
% In this example we will devide a custom function that accept an Actor,
% location from a TrackerSeries, and a threshold value that determines 
% which Actors in the ActorCollection are ever within a threshold distance 
% of the object tracked by the TrackerSeries. This could be used to 
% determine which NPCs the subject got close to. 

% Load TrackerSeries - head location can be used to represent participant
% position
path_head = fullfile(path_root, 'level01', 'S01', 'vr_head');
head = TrackerSeries.read_stait(path_head);

% Create a copy of TrackerSeries location - note that the custom function
% could also be written to accept a TrackerSeries as input - here we use
% location as input to make the function more generalizeable to any set of
% 3D location coordinaes
subject_location = [head.Data.location_x, head.Data.location_y, head.Data.location_z];

% Run the filter
threshold = 30*100; % 10m threshold (expressed in cm)
npcs_close = npcs.filter(@(x) find_actors_in_range(x, subject_location, threshold));

%% Example 5 - Chaining filters
% ActorCollection filters can be chained to improve readibility and allows
% you to combine simple filters, rather than writing one complicated filter
% function. 

npcs_front_right_quadrant = my_actor_collection.filter_by_attributes('name', fn_handle) ...
                                               .filter_by_attributes('spawn_location_x', @(x) x>0) ...
                                               .filter_by_attributes('spawn_location_y', @(x) x>0);


%% Example 6 - Use .describe() to Create ActorCollection Summaries
% The .describe method generates tables summarizing the contents of
% Attributes and Events for an ActorCollection. If only one of these is
% needed, the summary table can be generated directly using
% .describe_Attribuites() or .describe_State()
info = my_actor_collection.describe();

% Plot information on class_name attribute
idx_class_name = strcmp(info.Attributes.attribute_name, 'class_name');
list_class_name = info.Attributes.list_unique_values{idx_class_name};
count_class_name = info.Attributes.count_unique_values{idx_class_name};

figure
bar(count_class_name)
set(gca, 'xtick', 1:length(list_class_name), 'xticklabel', list_class_name, ...
    'TickLabelInterpreter', 'none')
ylabel('Number of Actors with this class_name', 'Interpreter','none')
grid on

%%
function is_in_range = find_actors_in_range(actor, tracker_series, threshold)
    % Get the actor location from Attributes - note that location may be
    % stored elsewhere in future to allow for changing actor location
    location_actor = [actor.Attributes.spawn_location_x, ...
        actor.Attributes.spawn_location_y, actor.Attributes.spawn_location_z];

    % TODO: Slice the tracker timeseries to only contain times after this actor
    % has spawned and before it despawns

    % Compute vector between actor location and input location
    vector_difference = bsxfun(@minus, tracker_series, location_actor);

    % Compute magnitude of difference between actor location and input
    % location
    mag_distance = vecnorm(vector_difference,2,2);

    % Determine if the given actor is ever within the given threshold of
    % given location
    is_in_range = any(mag_distance <= threshold);
end