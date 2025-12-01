"""ActorBuilder class - Python port of MATLAB ActorBuilder.m

Provides a builder for Actor objects. Supports reading an "expanded" actor
folder (attributes.json + State/*.pqt) and fluent add_* methods.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
from copy import deepcopy
import json
import os
import pandas as pd
from typing import Dict, Any

from Actor import Actor


class ActorBuilder:
    def __init__(self):
        self.Attributes = None
        self.State = None
        self.Possessions = None
        self.Owner = None
        self.Data = None

    @staticmethod
    def read_expanded(fpath: str):
        # Read attributes.json
        with open(os.path.join(fpath, 'attributes.json'), 'r') as f:
            Attributes = json.load(f)

        path_state = os.path.join(fpath, 'State')
        State = {}
        if os.path.isdir(path_state):
            for fname in os.listdir(path_state):
                if fname.lower().endswith('.pqt') or fname.lower().endswith('.parquet'):
                    field_name = fname.rsplit('.', 1)[0]
                    State[field_name] = pd.read_parquet(os.path.join(path_state, fname))

        new_builder = ActorBuilder().add_Attributes(Attributes).add_State(State)
        return new_builder

    # ---- Fluent adders ----
    def add_Attributes(self, Attributes: Dict[str, Any]):
        self.Attributes = deepcopy(Attributes)
        return self

    def add_State(self, State: Dict[str, pd.DataFrame]):
        self.State = deepcopy(State)
        return self

    def add_Possessions(self, Possessions: Dict[str, Any]):
        if not isinstance(Possessions, dict):
            raise ValueError('Possessions must be a dict')
        self.Possessions = deepcopy(Possessions)
        return self

    def add_Owner(self, Owner: Dict[str, Any]):
        self.Owner = deepcopy(Owner)
        return self

    def add_Data(self, Data):
        # In MATLAB this required a TimeSeriesCollection; here we accept any
        self.Data = deepcopy(Data)
        return self

    def build(self):
        return Actor(self.Attributes, self.State, self.Possessions, self.Owner, self.Data)
