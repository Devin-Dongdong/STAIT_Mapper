"""TimeSeries class - Python implementation mirroring MATLAB TimeSeries.m

A Python implementation of the MATLAB TimeSeries class from
Analysis/MATLAB/ClassDefinitions/TimeSeries.m

This module attempts to match the MATLAB API and behavior closely,
so it can be used as a drop-in reference/compatibility class.

Notes:
- This class expects pandas/numpy. It uses TimeSeriesBuilder from the
  current Python Analysis folder when available to read / build objects.
- The goal is behavioral parity (public methods and semantics) rather
  than byte-for-byte functionality parity.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""

from copy import deepcopy
import json
import pandas as pd
import numpy as np
from typing import List, Optional, Union, Callable

import json
import numpy as np
import pandas as pd
from typing import Optional

from TimeSeriesBuilder import  TimeSeriesBuilder

class TimeSeries:
    """A Python TimeSeries class modeled after the MATLAB TimeSeries.m

    Public properties:
    - Data: pandas.DataFrame with a 'time' column as the first column
    - Metadata: dict or None
    - IsAnomalous: pandas.DataFrame or None (columns correspond to Data cols except 'time')
    - IsMissing: pandas.DataFrame or None (boolean DataFrame marking missing values)
    - DataAttributes: pandas.DataFrame or None (rows like Units/Manifold/Domain)
    - History: list of strings describing operations
    - ConstructorHandle: class reference for builder
    """

    def __init__(self, Data: pd.DataFrame, Metadata: Optional[dict] = None,
                 IsAnomalous: Optional[pd.DataFrame] = None, IsMissing: Optional[pd.DataFrame] = None,
                 DataAttributes: Optional[pd.DataFrame] = None, History: Optional[List[str]] = None):
        # Basic assignment - mirrors MATLAB constructor
        assert isinstance(Data, pd.DataFrame), 'Data must be a pandas DataFrame'
        assert 'time' in Data.columns, "Data must contain a 'time' column"

        # ensure 'time' is the first column
        cols = list(Data.columns)
        if cols[0] != 'time':
            cols = ['time'] + [c for c in cols if c != 'time']
            Data = Data[cols]

        self.Data = Data.copy(deep=True)
        self.Metadata = deepcopy(Metadata) if Metadata is not None else None
        self.IsAnomalous = IsAnomalous.copy(deep=True) if isinstance(IsAnomalous, pd.DataFrame) else None
        self.IsMissing = IsMissing.copy(deep=True) if isinstance(IsMissing, pd.DataFrame) else None
        self.DataAttributes = DataAttributes.copy(deep=True) if isinstance(DataAttributes, pd.DataFrame) else None
        self.History = list(History) if isinstance(History, list) else []
        self.ConstructorHandle = TimeSeries

    # -------------------- Static / Helper Methods --------------------
    @staticmethod
    def write_json(data: dict, fpath: str):
        with open(fpath + '.json', 'w') as fid:
            json.dump(data, fid)

    @staticmethod
    def read_stait(fpath: str):
        """Read a STAIT time series using an available TimeSeriesBuilder.

        If the workspace contains `TimeSeries.TimeSeriesBuilder`, this will
        call its `read_stait` and `build` methods. Otherwise this method
        will attempt a best-effort read of files: `<fpath>.pqt` and
        `<fpath>.json`.
        """
        if TimeSeriesBuilder is not None:
            return TimeSeriesBuilder.read_stait(fpath).build(TimeSeries)

        # Fallback: try to read parquet + json directly
        Data = pd.read_parquet(fpath + '.pqt')
        with open(fpath + '.json', 'r') as f:
            Metadata = json.load(f)

        # Handle is_missing columns in Data
        Data, IsMissing = TimeSeries._split_data_ismissing(Data)

        # Extract DataAttributes from Metadata if present
        Metadata, DataAttributes = TimeSeries._split_meta_attributes(Metadata)

        # Build TimeSeries
        return TimeSeries(Data=Data, Metadata=Metadata, IsMissing=IsMissing, DataAttributes=DataAttributes)

    @staticmethod
    def _split_data_ismissing(Data: pd.DataFrame):
        column_names = list(Data.columns)
        is_missing_cols = [c for c in column_names if c.startswith('is_missing_')]
        if is_missing_cols:
            IsMissing = Data[is_missing_cols].copy(deep=True)
            IsMissing.columns = [c.replace('is_missing_', '') for c in is_missing_cols]
            Data = Data.drop(columns=is_missing_cols)
            # Convert to boolean
            IsMissing = IsMissing.astype(bool)
        else:
            IsMissing = None
        return Data, IsMissing

    @staticmethod
    def _split_meta_attributes(Metadata: dict):
        if Metadata is None:
            return None, None
        if 'DataAttributes' in Metadata:
            DataAttributes_dict = Metadata['DataAttributes']
            if isinstance(DataAttributes_dict, dict) and len(DataAttributes_dict) > 0:
                col_names = list(DataAttributes_dict.keys())
                row_names = list(DataAttributes_dict[col_names[0]].keys())
                data = {col: {row: DataAttributes_dict[col][row] for row in row_names} for col in col_names}
                DataAttributes = pd.DataFrame(data)
            else:
                DataAttributes = None
            # Remove DataAttributes from Metadata copy
            Metadata = deepcopy(Metadata)
            Metadata.pop('DataAttributes', None)
            return Metadata, DataAttributes
        return Metadata, None

    # -------------------- Public Methods --------------------
    def check_standard(self) -> bool:
        """Check for required fields for timeseries data (MATLAB parity).
        Returns True if valid.
        """
        required = ['time']
        cols = list(self.Data.columns)
        return all(r in cols for r in required)

    def describe(self) -> pd.DataFrame:
        """Return a DataFrame summarizing each non-time column.

        Rows: sample_count, percent_missing, percent_anomalous, mean,
        standard_deviation, minimum, quartile_25, quartile_50, quartile_75, maximum
        """
        col_names = [c for c in self.Data.columns if c != 'time']
        rows = ['sample_count', 'percent_missing', 'percent_anomalous', 'mean',
                'standard_deviation', 'minimum', 'quartile_25', 'quartile_50', 'quartile_75', 'maximum']

        tbl = pd.DataFrame(index=rows, columns=col_names, dtype=float)

        for col in col_names:
            values = self.Data[col].values
            tbl.at['sample_count', col] = len(self.Data)

            if isinstance(self.IsMissing, pd.DataFrame) and col in self.IsMissing.columns:
                tbl.at['percent_missing', col] = 100.0 * np.mean(self.IsMissing[col].astype(float))
            else:
                tbl.at['percent_missing', col] = np.nan

            if isinstance(self.IsAnomalous, pd.DataFrame) and col in self.IsAnomalous.columns:
                tbl.at['percent_anomalous', col] = 100.0 * np.mean(self.IsAnomalous[col].astype(float))
            else:
                tbl.at['percent_anomalous', col] = np.nan

            # statistics using nan-aware numpy
            try:
                tbl.at['mean', col] = np.nanmean(values)
            except Exception:
                tbl.at['mean', col] = np.nan
            try:
                tbl.at['standard_deviation', col] = np.nanstd(values)
            except Exception:
                tbl.at['standard_deviation', col] = np.nan
            try:
                tbl.at['minimum', col] = np.nanmin(values)
                tbl.at['quartile_25', col] = np.nanpercentile(values, 25)
                tbl.at['quartile_50', col] = np.nanpercentile(values, 50)
                tbl.at['quartile_75', col] = np.nanpercentile(values, 75)
                tbl.at['maximum', col] = np.nanmax(values)
            except Exception:
                tbl.at['minimum', col] = np.nan
                tbl.at['quartile_25', col] = np.nan
                tbl.at['quartile_50', col] = np.nan
                tbl.at['quartile_75', col] = np.nan
                tbl.at['maximum', col] = np.nan

        return tbl

    def write_stait(self, fpath: str):
        """Write metadata (.json) and data (.pqt) similar to MATLAB write_stait.
        The method will convert DataAttributes into nested dict under Metadata.
        It will append is_missing_ columns and anomalous tables to the Data frame
        before writing parquet.
        """
        ts = deepcopy(self)
        Metadata = deepcopy(ts.Metadata) if ts.Metadata is not None else {}

        # Convert DataAttributes to nested dict under Metadata
        if isinstance(ts.DataAttributes, pd.DataFrame):
            col_names = list(ts.DataAttributes.columns)
            row_names = list(ts.DataAttributes.index)
            DataAttributes = {col: {row: ts.DataAttributes.at[row, col] for row in row_names} for col in col_names}
            Metadata['DataAttributes'] = DataAttributes

        # write .json
        TimeSeries.write_json(Metadata, fpath)

        # Prepare Data for parquet
        Data = ts.Data.copy(deep=True)

        # Append IsMissing
        if isinstance(ts.IsMissing, pd.DataFrame):
            is_missing = ts.IsMissing.copy(deep=True)
            is_missing.columns = [f'is_missing_{c}' for c in is_missing.columns]
            Data = pd.concat([Data, is_missing], axis=1)

        # Append IsAnomalous
        if isinstance(ts.IsAnomalous, pd.DataFrame):
            Data = pd.concat([Data, ts.IsAnomalous], axis=1)

        Data.to_parquet(fpath + '.pqt')

    def drop(self, col_names: List[str]):
        """Return a copy with specified columns removed (cannot remove 'time')."""
        assert isinstance(col_names, list) and all(isinstance(x, str) for x in col_names)
        assert 'time' not in col_names, "time cannot be dropped"

        ts = deepcopy(self)
        current = list(ts.Data.columns)
        for c in col_names:
            if c not in current:
                raise ValueError('Could not find one or more of col_names in .Data')

        ts._update_History('drop')
        ts.Data = ts.Data.drop(columns=col_names)

        if isinstance(ts.IsMissing, pd.DataFrame):
            ts.IsMissing = ts.IsMissing.drop(columns=[c for c in col_names if c in ts.IsMissing.columns])
        if isinstance(ts.IsAnomalous, pd.DataFrame):
            ts.IsAnomalous = ts.IsAnomalous.drop(columns=[c for c in col_names if c in ts.IsAnomalous.columns])
        if isinstance(ts.DataAttributes, pd.DataFrame):
            ts.DataAttributes = ts.DataAttributes.drop(columns=[c for c in col_names if c in ts.DataAttributes.columns])

        return ts

    def keep(self, col_names: List[str]):
        """Return a copy keeping only the specified columns (always keeps 'time')."""
        assert isinstance(col_names, list) and all(isinstance(x, str) for x in col_names)
        ts = deepcopy(self)
        if 'time' not in col_names:
            col_names = ['time'] + col_names

        current = list(ts.Data.columns)
        for c in col_names:
            if c not in current:
                raise ValueError('Could not find one or more of col_names in .Data')

        ts._update_History('keep')
        drop_cols = [c for c in current if c not in col_names]
        ts.Data = ts.Data.drop(columns=drop_cols)

        if isinstance(ts.IsMissing, pd.DataFrame):
            ts.IsMissing = ts.IsMissing[[c for c in ts.IsMissing.columns if c in col_names]]
        if isinstance(ts.IsAnomalous, pd.DataFrame):
            ts.IsAnomalous = ts.IsAnomalous[[c for c in ts.IsAnomalous.columns if c in col_names]]
        if isinstance(ts.DataAttributes, pd.DataFrame):
            ts.DataAttributes = ts.DataAttributes[[c for c in ts.DataAttributes.columns if c in col_names]]

        return ts

    def concat(self, ts_to_add: 'TimeSeries', dim: int = 2) -> 'TimeSeries':
        """Merge two TimeSeries. Only horizontal concat (dim=2) supported now."""
        if dim == 2:
            return self._concat_horizontal(ts_to_add)
        elif dim == 1:
            raise NotImplementedError('Vertical concatenation not supported')
        else:
            raise ValueError('Concatenation along this dimension not supported')

    def _concat_horizontal(self, ts_to_add: 'TimeSeries') -> 'TimeSeries':
        # Ensure same number of rows
        if len(self.Data) != len(ts_to_add.Data):
            raise ValueError('Sample numbers of TimeSeries do not match. Cannot merge these TimeSeries')

        col_names1 = list(self.Data.columns)
        col_names2 = [c for c in ts_to_add.Data.columns if c != 'time']

        # Handle repeated names by appending underscore to the ones from ts_to_add
        repeated = [c for c in col_names2 if c in col_names1]
        ts2 = deepcopy(ts_to_add)
        if repeated:
            mapping = {c: c + '_' for c in repeated}
            ts2.Data = ts2.Data.rename(columns=mapping)
            if isinstance(ts2.IsMissing, pd.DataFrame):
                ts2.IsMissing = ts2.IsMissing.rename(columns=mapping)
            if isinstance(ts2.IsAnomalous, pd.DataFrame):
                ts2.IsAnomalous = ts2.IsAnomalous.rename(columns=mapping)
            if isinstance(ts2.DataAttributes, pd.DataFrame):
                ts2.DataAttributes = ts2.DataAttributes.rename(columns=mapping)
            col_names2 = [mapping[c] if c in mapping else c for c in col_names2]

        Data = pd.concat([self.Data[col_names1], ts2.Data[col_names2]], axis=1)

        # Merge Metadata (simple rules mirroring MATLAB)
        if (not isinstance(self.Metadata, dict)) and (not isinstance(ts2.Metadata, dict)):
            Metadata = None
        elif isinstance(self.Metadata, dict) and not isinstance(ts2.Metadata, dict):
            Metadata = deepcopy(self.Metadata)
        elif not isinstance(self.Metadata, dict) and isinstance(ts2.Metadata, dict):
            Metadata = deepcopy(ts2.Metadata)
        else:
            Metadata = deepcopy(self.Metadata)  # FIXME: merging

        # Merge IsAnomalous
        if not isinstance(self.IsAnomalous, pd.DataFrame) and not isinstance(ts2.IsAnomalous, pd.DataFrame):
            IsAnomalous = None
        elif isinstance(self.IsAnomalous, pd.DataFrame) and not isinstance(ts2.IsAnomalous, pd.DataFrame):
            IsAnomalous = deepcopy(self.IsAnomalous)
        elif not isinstance(self.IsAnomalous, pd.DataFrame) and isinstance(ts2.IsAnomalous, pd.DataFrame):
            IsAnomalous = deepcopy(ts2.IsAnomalous)
        else:
            if len(self.IsAnomalous) != len(ts2.IsAnomalous):
                raise ValueError('Sample numbers of TimeSeries.IsAnomalous do not match. Cannot merge these TimeSeries')
            IsAnomalous = pd.concat([self.IsAnomalous, ts2.IsAnomalous], axis=1)

        # Merge IsMissing
        if not isinstance(self.IsMissing, pd.DataFrame) and not isinstance(ts2.IsMissing, pd.DataFrame):
            IsMissing = None
        elif isinstance(self.IsMissing, pd.DataFrame) and not isinstance(ts2.IsMissing, pd.DataFrame):
            IsMissing = deepcopy(self.IsMissing)
        elif not isinstance(self.IsMissing, pd.DataFrame) and isinstance(ts2.IsMissing, pd.DataFrame):
            IsMissing = deepcopy(ts2.IsMissing)
        else:
            if len(self.IsMissing) != len(ts2.IsMissing):
                raise ValueError('Sample numbers of TimeSeries.IsMissing do not match. Cannot merge these TimeSeries')
            IsMissing = pd.concat([self.IsMissing, ts2.IsMissing], axis=1)

        # Merge DataAttributes
        if not isinstance(self.DataAttributes, pd.DataFrame) and not isinstance(ts2.DataAttributes, pd.DataFrame):
            DataAttributes = None
        elif isinstance(self.DataAttributes, pd.DataFrame) and not isinstance(ts2.DataAttributes, pd.DataFrame):
            DataAttributes = deepcopy(self.DataAttributes)
        elif not isinstance(self.DataAttributes, pd.DataFrame) and isinstance(ts2.DataAttributes, pd.DataFrame):
            DataAttributes = deepcopy(ts2.DataAttributes)
        else:
            col_names1 = list(self.DataAttributes.columns)
            col_names2 = [c for c in ts2.DataAttributes.columns if c != 'time']
            DataAttributes = pd.concat([self.DataAttributes, ts2.DataAttributes[col_names2]], axis=1)

        # Build result via builder if available
        if TimeSeriesBuilder is not None:
            builder = TimeSeriesBuilder()
            builder.add_Data(Data)
            builder.add_Metadata(Metadata)
            builder.add_IsAnomalous(IsAnomalous)
            builder.add_IsMissing(IsMissing)
            builder.add_DataAttributes(DataAttributes)
            return builder.build(self.ConstructorHandle)

        return TimeSeries(Data=Data, Metadata=Metadata, IsAnomalous=IsAnomalous, IsMissing=IsMissing, DataAttributes=DataAttributes)

    def slice_time(self, start_time: Union[float, int], stop_time: Union[float, int]) -> 'TimeSeries':
        assert start_time >= self.Data['time'].min() and start_time <= self.Data['time'].max(), 'Slice start time is outside of timeseries temporal bounds.'
        assert stop_time >= self.Data['time'].min() and stop_time <= self.Data['time'].max(), 'Slice stop time is outside of timeseries temporal bounds.'

        ts = deepcopy(self)
        idx_time = (ts.Data['time'] >= start_time) & (ts.Data['time'] <= stop_time)
        Data = ts.Data.loc[idx_time].copy(deep=True)

        if isinstance(ts.IsMissing, pd.DataFrame):
            IsMissing = ts.IsMissing.loc[idx_time].copy(deep=True)
        else:
            IsMissing = None

        if isinstance(ts.IsAnomalous, pd.DataFrame):
            IsAnomalous = ts.IsAnomalous.loc[idx_time].copy(deep=True)
        else:
            IsAnomalous = None

        # use external builder if available
        if TimeSeriesBuilder is not None:
            builder = TimeSeriesBuilder.copy(self)
            builder.add_Data(Data)
            builder.add_IsMissing(IsMissing)
            builder.add_IsAnomalous(IsAnomalous)
            return builder.build()

        return TimeSeries(Data=Data, Metadata=deepcopy(self.Metadata), IsAnomalous=IsAnomalous, IsMissing=IsMissing, DataAttributes=deepcopy(self.DataAttributes), History=deepcopy(self.History))

    def pipe(self, function_handle: Callable, *args, **kwargs) -> 'TimeSeries':
        assert callable(function_handle), 'Input to pipe must be a callable function that returns a TimeSeries'
        ts = deepcopy(self)
        ts = function_handle(ts, *args, **kwargs)
        if not isinstance(ts, TimeSeries):
            raise ValueError('Pipe functions must return a TimeSeries')
        return ts

    def mask_missing(self) -> 'TimeSeries':
        ts = deepcopy(self)
        if isinstance(ts.IsMissing, pd.DataFrame):
            for col in ts.IsMissing.columns:
                if col in ts.Data.columns:
                    mask = ts.IsMissing[col].astype(bool)
                    ts.Data.loc[mask, col] = np.nan
        else:
            print('Warning: IsMissing table is not populated. Skipping masking.')
        return ts

    # -------------------- Internal helpers --------------------
    def _update_History(self, entry: str):
        if not isinstance(self.History, list):
            self.History = [entry]
        else:
            self.History.append(entry)

    def rename_vars(self, old_names: Union[str, List[str]], new_names: Union[str, List[str]]) -> 'TimeSeries':
        ts = deepcopy(self)
        if isinstance(old_names, str):
            old_names = [old_names]
        if isinstance(new_names, str):
            new_names = [new_names]

        if 'time' in old_names:
            raise ValueError('time column cannot be renamed')

        for n in old_names:
            if n not in ts.Data.columns:
                raise ValueError(f'Could not find one or more names to replace in Data: {n}')

        mapping = {o: n for o, n in zip(old_names, new_names)}
        ts.Data = ts.Data.rename(columns=mapping)
        if isinstance(ts.IsMissing, pd.DataFrame):
            ts.IsMissing = ts.IsMissing.rename(columns=mapping)
        if isinstance(ts.IsAnomalous, pd.DataFrame):
            ts.IsAnomalous = ts.IsAnomalous.rename(columns=mapping)
        if isinstance(ts.DataAttributes, pd.DataFrame):
            ts.DataAttributes = ts.DataAttributes.rename(columns=mapping)
        return ts

