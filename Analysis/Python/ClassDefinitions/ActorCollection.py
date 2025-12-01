"""ActorCollection class - Python port of MATLAB ActorCollection.m

Minimal ActorCollection to hold Actor instances and provide basic
filtering and read_expanded convenience.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
import os
from copy import deepcopy
from typing import List, Callable
import pandas as pd

try:
    from .Actor import Actor
except Exception:
    from Actor import Actor


class ActorCollection:
    def __init__(self, collection: List[Actor] = None):
        self.Collection = list(collection) if collection else []

    @staticmethod
    def read_expanded(fpath: str):
        # list directories (skip files)
        names = [n for n in os.listdir(fpath) if os.path.isdir(os.path.join(fpath, n))]
        ac = ActorCollection()
        for name in names:
            actor = Actor.read_expanded(os.path.join(fpath, name))
            ac = ac.add(actor)
        return ac

    def add(self, actor: Actor):
        if not isinstance(actor, Actor):
            raise ValueError('Only Actor objects can be added to an ActorCollection')
        new = deepcopy(self)
        new.Collection.append(actor)
        return new

    def filter(self, logic_fn: Callable[[Actor], bool]):
        new = deepcopy(self)
        new.Collection = [a for a in self.Collection if logic_fn(a)]
        return new

    def filter_by_attributes(self, field_name: str, logic_fn: Callable):
        def _has_and_apply(actor: Actor):
            try:
                val = actor.Attributes.get(field_name)
                return logic_fn(val)
            except Exception:
                return False
        return self.filter(_has_and_apply)

    def describe_Attributes(self):
        # Build a DataFrame summarizing attribute names and counts
        if not self.Collection:
            return pd.DataFrame()
        all_attrs = [a.Attributes for a in self.Collection]
        # Collect all attribute keys
        keys = set(k for d in all_attrs for k in d.keys())
        rows = []
        for k in sorted(keys):
            vals = [d.get(k, None) for d in all_attrs]
            non_null = [v for v in vals if v is not None]

            # Make values hashable/representable for uniqueness counting
            def _as_key(v):
                try:
                    hash(v)
                    return v
                except Exception:
                    # For unhashable types (list, dict, ndarray), use a stable string repr
                    try:
                        import json
                        return json.dumps(v, sort_keys=True, default=str)
                    except Exception:
                        return repr(v)

            keyed = [_as_key(v) for v in non_null]
            # Unique keys preserving order
            seen = set()
            unique_keys = []
            for kv in keyed:
                if kv not in seen:
                    seen.add(kv)
                    unique_keys.append(kv)

            # Map keys back to original sample values when possible
            sample_values = []
            for uk in unique_keys:
                # find first matching original value
                for v in non_null:
                    if _as_key(v) == uk:
                        sample_values.append(v)
                        break

            counts = [sum(1 for kv in keyed if kv == uk) for uk in unique_keys]

            rows.append({
                'attribute_name': k,
                'n_actors_w_attr': len(non_null),
                'list_unique_values': sample_values,
                'count_unique_values': counts
            })
        return pd.DataFrame(rows)

    def describe(self):
        return {'Attributes': self.describe_Attributes(), 'State': {}}
