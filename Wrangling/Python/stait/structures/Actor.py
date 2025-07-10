import inspect
import json
import os

class Actor:
    def __init__(self):
        self.Attributes = None
        self.State = None
        self.Possessions = None
        self.Owner = None
        self.Data = None

    def write_expanded(self, file_path):

        # Set up write Directory
        if not os.path.isdir(file_path):
            os.makedirs(file_path)

        # Write Attributes to json
        fpath_attributes = os.path.join(file_path, 'attributes.json')
        with open(fpath_attributes, 'w') as fp:
            json.dump(self.Attributes, fp, indent=4)

        # Create a folder to store State tables
        fpath_State = os.path.join(file_path, 'State')
        if not os.path.exists(fpath_State):
            os.makedirs(fpath_State)

        # TODO - create a State.json file that lists paths to  state tables

        # Write each State table to pqt
        list_state = self.State.keys()
        for key in list_state:
            fpath_state_pqt = os.path.join(fpath_State, key + '.pqt')
            self.State[key].to_parquet(fpath_state_pqt)

        # TODO - Write TimeSeries - this should be done using a TimeSeriesCollection method

        return None

class ActorBuilder:
    def __init__(self):
        self.actor = Actor()

    def set_attributes(self, attributes):
        self.actor.Attributes = attributes
        return self

    def set_state(self, state):
        self.actor.State = state
        return self

    def set_possessions(self, possessions):
        self.actor.Possessions = possessions
        return self

    def set_owner(self, owner):
        self.actor.Owner = owner
        return self

    def set_data(self, data):
        self.actor.Data = data
        return self
    
    def build(self):
        return self.actor

class ActorCollection:
    def __init__(self, collection):
        self._Collection = collection

    def filter(self, filter_function):
        filtered_actor_collection = list(filter(filter_function, self._Collection))
        return filtered_actor_collection

    def write_expanded(self, file_path):

        if not os.path.isdir(file_path):
            os.makedirs(file_path)

        for idx_actor, actor in enumerate(self._Collection):
            file_path_actor = os.path.join(file_path, f"Actor{idx_actor:03}")
            actor.write_expanded(file_path_actor)

actor_builder1 = ActorBuilder()
actor_builder2 = ActorBuilder()

actor_builder1.set_state(1)
actor_builder2.set_state(2)

actor1 = actor_builder1.build()
actor2 = actor_builder2.build()

collection = [actor1, actor2]

my_collection = ActorCollection(collection)

new_collection = my_collection.filter(lambda x: x.State == 1)

print(new_collection[0].State)