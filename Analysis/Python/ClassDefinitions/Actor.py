"""Actor class - Python port of MATLAB Actor.m

Represents an entity with Attributes, transient State, Possessions, Owner, and associated TimeSeries Data.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
from copy import deepcopy
import pandas as pd
from typing import Any, Dict


class Actor:
    def __init__(self, Attributes: Dict[str, Any] = None, State: Dict[str, pd.DataFrame] = None,
                 Possessions: Dict[str, Any] = None, Owner: Dict[str, Any] = None, Data: Any = None):
        self.Attributes = deepcopy(Attributes) if Attributes is not None else {}
        self.State = deepcopy(State) if State is not None else {}
        self.Possessions = deepcopy(Possessions) if Possessions is not None else {}
        self.Owner = deepcopy(Owner) if Owner is not None else {}
        self.Data = deepcopy(Data) if Data is not None else None

    @staticmethod
    def read_expanded(fpath: str):
        # Delegates to ActorBuilder.read_expanded
        try:
            from ActorBuilder import ActorBuilder
        except Exception:
            from .ActorBuilder import ActorBuilder
        return ActorBuilder.read_expanded(fpath).build()

    def add_possession(self, name: str, new_possession):
        """Add new_possession under the given name and register owner on that object if possible."""
        if not isinstance(name, str):
            raise ValueError('A string name must be provided for the possession')
        self.Possessions[name] = new_possession
        # If the possession supports add_owner(owner, name) call it
        if hasattr(new_possession, 'add_owner'):
            try:
                new_possession.add_owner(self, name)
            except Exception:
                # best-effort; do not fail actor update if possession doesn't accept owner this way
                pass
        return self

    def drop_possession(self, possession_name: str):
        if possession_name in self.Possessions:
            self.Possessions.pop(possession_name, None)
        return self

    def add_owner(self, owner, name_owner: str):
        self.Owner[name_owner] = owner
        return self

    def to_table(self):
        """Return a pandas DataFrame representing Attributes."""
        if not isinstance(self.Attributes, dict):
            return pd.DataFrame()
        # Return a single-row DataFrame of Attributes
        return pd.DataFrame([self.Attributes])
