"""Example_Actors.py

Python port of MATLAB Example_Actors.m demonstrating Actor and ActorCollection usage.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
# Add ClassDefinitions to path for imports
import sys
sys.path.insert(0, r'C:\Software\stait-core\Analysis\Python\ClassDefinitions')


from Actor import Actor
from ActorBuilder import ActorBuilder
from ActorCollection import ActorCollection
from TrackerSeries import TrackerSeries

def find_actors_in_range(actor, tracker_locations, threshold):
    # actor.Attributes expected to contain spawn_location_x/y/z
    loc = [actor.Attributes.get('spawn_location_x'), actor.Attributes.get('spawn_location_y'), actor.Attributes.get('spawn_location_z')]
    if any(v is None for v in loc):
        return False
    import numpy as np
    arr = np.asarray(tracker_locations)
    dif = arr - np.asarray(loc)
    mag = np.linalg.norm(dif, axis=1)
    return (mag <= threshold).any()

def main():
    path_root = r'C:\Software\stait-exampledata\Strike\level00\HWT02'
    path_actors = path_root + r'\Actors'

    # Example 1 - load a single actor
    path_actor001 = path_actors + r'\Actor001'
    actor_001 = Actor.read_expanded(path_actor001)
    print('Loaded actor:', actor_001.Attributes.get('name', '<unnamed>'))

    # Example 2 - load an actor collection
    my_actor_collection = ActorCollection.read_expanded(path_actors)
    print('ActorCollection size:', len(my_actor_collection.Collection))

    # Example 3 - filter collection by attribute
    fn_handle = lambda x: 'BadGuy' in x if isinstance(x, str) else False
    npcs = my_actor_collection.filter_by_attributes('name', fn_handle)
    print('NPCs count:', len(npcs.Collection))

    # Example 4 - custom proximity filter using TrackerSeries
    path_head = path_root + r'\vr_head'
    head = TrackerSeries.read_stait(path_head)
    subject_location = list(zip(head.Data['location_x'], head.Data['location_y'], head.Data['location_z']))
    threshold = 30 * 100
    npcs_close = npcs.filter(lambda a: find_actors_in_range(a, subject_location, threshold))
    print('NPCs close count:', len(npcs_close.Collection))

    # Example 5 - chaining filters
    npcs_front_right_quadrant = my_actor_collection.filter_by_attributes('name', fn_handle) \
        .filter_by_attributes('spawn_location_x', lambda x: x>0) \
        .filter_by_attributes('spawn_location_y', lambda x: x>0)
    print('NPCs front-right quadrant:', len(npcs_front_right_quadrant.Collection))

    # Example 6 - describe
    info = my_actor_collection.describe()
    print('Attribute summary:')
    print(info['Attributes'])

if __name__ == '__main__':
    main()
