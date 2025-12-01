"""GazeOriginSeries class - Python port of MATLAB GazeOriginSeries.m

Subclass of TimeSeries for gaze origin data (location + direction).

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""
from typing import List
try:
    from TimeSeries import TimeSeries, TimeSeriesBuilder
except Exception:
    from .TimeSeries import TimeSeries, TimeSeriesBuilder


class GazeOriginSeries(TimeSeries):
    @staticmethod
    def read_stait(fpath: str):
        builder = TimeSeriesBuilder.read_stait(fpath)
        return builder.build(GazeOriginSeries)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ConstructorHandle = GazeOriginSeries

    def check_standard(self) -> bool:
        required_fields = ['time','location_x','location_y','location_z',
                           'direction_x','direction_y','direction_z']
        actual_fields = list(self.Data.columns)
        missing = [f for f in required_fields if f not in actual_fields]
        if not missing:
            return True
        else:
            raise ValueError('Gaze data is missing required fields in data: ' + ','.join(missing))

    def check_data(self):
        required_fields = ['time','location_x','location_y','location_z',
                           'direction_x','direction_y','direction_z']
        actual_fields = list(self.Data.columns)
        missing = [f for f in required_fields if f not in actual_fields]
        if not missing:
            print('GazeOriginSeries contains all required fields.')
            return True
        else:
            raise ValueError('GazeOriginSeries is missing the following required fields:\n' + '\n'.join(missing))
