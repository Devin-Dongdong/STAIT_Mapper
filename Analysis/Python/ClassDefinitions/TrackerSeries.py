"""TrackerSeries class - Python port of MATLAB TrackerSeries.m

Subclass of TimeSeries for tracker (position/orientation) data. Provides
read_stait convenience and standard checks for required tracker fields.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""

from copy import deepcopy
from typing import List
import pandas as pd

try:
    from TimeSeries import TimeSeries, TimeSeriesBuilder
except Exception:
    # Fallback relative imports if module context differs
    from .TimeSeries import TimeSeries, TimeSeriesBuilder


class TrackerSeries(TimeSeries):
    """TrackerSeries extends TimeSeries with tracker-specific checks."""

    @staticmethod
    def read_stait(fpath: str):
        """Create TrackerSeries from STAIT files using TimeSeriesBuilder."""
        # Use the builder to read and then build a TrackerSeries
        builder = TimeSeriesBuilder.read_stait(fpath)
        return builder.build(TrackerSeries)

    def __init__(self, *args, **kwargs):
        # Call superclass constructor
        super().__init__(*args, **kwargs)
        self.ConstructorHandle = TrackerSeries

    def check_standard(self) -> bool:
        """Return True if required tracker fields are present, else raise."""
        required_fields = ['time', 'location_x','location_y','location_z',
                           'forward_x','forward_y','forward_z',
                           'left_x','left_y','left_z',
                           'up_x','up_y','up_z']
        actual_fields = list(self.Data.columns)
        missing = [f for f in required_fields if f not in actual_fields]
        if len(missing) == 0:
            return True
        else:
            raise ValueError(f'TrackerSeries is missing required fields: {missing}')

    def check_data(self):
        """Validate that required fields exist; prints or raises like MATLAB."""
        required_fields = ['time', 'location_x','location_y','location_z',
                           'forward_x','forward_y','forward_z',
                           'left_x','left_y','left_z',
                           'up_x','up_y','up_z']
        actual_fields = list(self.Data.columns)
        missing = [f for f in required_fields if f not in actual_fields]
        if not missing:
            print('TrackerSeries contains all required fields.')
            return True
        else:
            raise ValueError('TrackerSeries is missing the following required fields:\n' + '\n'.join(missing))
