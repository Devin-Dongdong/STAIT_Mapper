"""TimeSeriesBuilder class - Python implementation mirroring MATLAB TimeSeriesBuilder.m

Provides a fluent builder for TimeSeries objects. Designed to be
compatible with the TimeSeries implementation in this folder.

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
from typing import Optional

class TimeSeriesBuilder:
    def __init__(self):
        self.Data = None
        self.Metadata = None
        self.IsAnomalous = None
        self.IsMissing = None
        self.DataAttributes = None
        self.History = None
        self.ConstructorHandle = None

        # flags to track what's been added
        self._data_added = False
        self._metadata_added = False
        self._is_anomalous_added = False
        self._is_missing_added = False
        self._data_attributes_added = False
        self._history_added = False
        self._constructor_handle_added = False

    # ---- Static convenience constructors ----
    @staticmethod
    def copy(ts):
        b = TimeSeriesBuilder()
        b.add_Data(ts.Data)
        b.add_Metadata(ts.Metadata)
        b.add_IsAnomalous(ts.IsAnomalous)
        b.add_IsMissing(ts.IsMissing)
        b.add_DataAttributes(ts.DataAttributes)
        b.add_History(ts.History)
        b.add_ConstructorHandle(getattr(ts, 'ConstructorHandle', None))
        return b

    @staticmethod
    def read_stait(fpath: str):
        Data, IsMissing = TimeSeriesBuilder._read_data(fpath + '.pqt')
        Metadata = TimeSeriesBuilder._read_json(fpath + '.json')
        Metadata, DataAttributes = TimeSeriesBuilder._split_meta_attributes(Metadata)
        return TimeSeriesBuilder().add_Data(Data).add_IsMissing(IsMissing).add_Metadata(Metadata).add_DataAttributes(DataAttributes)

    # ---- File helpers ----
    @staticmethod
    def _read_json(fpath: str):
        with open(fpath, 'r') as f:
            return json.load(f)

    @staticmethod
    def _split_meta_attributes(Metadata: Optional[dict]):
        if Metadata is None:
            return None, None
        if 'DataAttributes' in Metadata and isinstance(Metadata['DataAttributes'], dict):
            DataAttributes_dict = Metadata['DataAttributes']
            col_names = list(DataAttributes_dict.keys())
            if col_names:
                row_names = list(DataAttributes_dict[col_names[0]].keys())
                data = {col: {row: DataAttributes_dict[col][row] for row in row_names} for col in col_names}
                DataAttributes = pd.DataFrame(data)
            else:
                DataAttributes = None
            md = deepcopy(Metadata)
            md.pop('DataAttributes', None)
            return md, DataAttributes
        return Metadata, None

    @staticmethod
    def _read_data(fpath: str):
        Data = pd.read_parquet(fpath)
        Data = TimeSeriesBuilder._set_column_order(Data)
        Data, IsMissing = TimeSeriesBuilder._split_data_ismissing(Data)
        return Data, IsMissing

    @staticmethod
    def _set_column_order(Data: pd.DataFrame) -> pd.DataFrame:
        cols = list(Data.columns)
        if 'time' not in cols:
            raise ValueError('time column is missing')
        if cols[0] != 'time':
            cols = ['time'] + [c for c in cols if c != 'time']
            Data = Data[cols]
        return Data

    @staticmethod
    def _split_data_ismissing(Data: pd.DataFrame):
        cols = list(Data.columns)
        is_missing_cols = [c for c in cols if c.startswith('is_missing_')]
        if is_missing_cols:
            IsMissing = Data[is_missing_cols].copy(deep=True)
            IsMissing.columns = [c.replace('is_missing_', '') for c in is_missing_cols]
            Data = Data.drop(columns=is_missing_cols)
            return Data, IsMissing
        return Data, None

    # ---- Populate helpers ----
    @staticmethod
    def populate_IsMissing(Data: pd.DataFrame) -> pd.DataFrame:
        col_names = list(Data.columns)
        nrows = Data.shape[0]
        if 'time' in col_names:
            col_names = [c for c in col_names if c != 'time']
        values = np.zeros((nrows, len(col_names)), dtype=bool)
        return pd.DataFrame(values, columns=col_names)

    @staticmethod
    def populate_IsAnomalous(Data: pd.DataFrame) -> pd.DataFrame:
        col_names = list(Data.columns)
        nrows = Data.shape[0]
        if 'time' in col_names:
            col_names = [c for c in col_names if c != 'time']
        values = np.zeros((nrows, len(col_names)), dtype=bool)
        return pd.DataFrame(values, columns=col_names)

    # ---- Validation helpers ----
    @staticmethod
    def check_Data(Data: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(Data, pd.DataFrame):
            raise ValueError('Data must be a pandas DataFrame')
        cols = list(Data.columns)
        if 'time' not in cols:
            raise ValueError('Timeseries data must contain a time column')
        # ensure numeric for all columns
        non_numeric = [c for c in cols if not pd.api.types.is_numeric_dtype(Data[c])]
        if non_numeric:
            raise ValueError(f"Columns: {', '.join(non_numeric)} in Data are not numeric. TimeSeries Data must be numeric.")
        return Data

    @staticmethod
    def check_Metadata(Metadata: dict) -> dict:
        if Metadata is None:
            raise ValueError('Metadata is required')
        if 'Timescaler' not in Metadata:
            raise ValueError('Metadata must contain a Timescaler field.')
        if not isinstance(Metadata['Timescaler'], (int, float)):
            raise ValueError('Timescaler must be numeric')
        return Metadata

    @staticmethod
    def check_IsAnomalous(IsAnomalous: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(IsAnomalous, pd.DataFrame):
            raise ValueError('IsAnomalous must be a DataFrame')
        arr = IsAnomalous.values
        if not np.all(np.isin(arr, [0, 1, False, True])):
            raise ValueError('IsAnomalous may only contain zeroes or ones')
        return IsAnomalous.astype(bool)

    @staticmethod
    def check_IsMissing(IsMissing: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(IsMissing, pd.DataFrame):
            raise ValueError('IsMissing must be a DataFrame')
        arr = IsMissing.values
        if not np.all(np.isin(arr, [0, 1, False, True])):
            raise ValueError('IsMissing may only contain zeroes or ones')
        return IsMissing.astype(bool)

    @staticmethod
    def check_DataAttributes(DataAttributes: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(DataAttributes, pd.DataFrame):
            raise ValueError('DataAttributes must be a pandas DataFrame')
        required_rows = {'Units', 'Manifold', 'Domain'}
        if not required_rows.issubset(set(DataAttributes.index)):
            raise ValueError('Data Attributes requires row variables - Units, Manifold, or Domain')
        if 'time' not in list(DataAttributes.columns):
            # MATLAB required 'time' column in DataAttributes; allow any overlap but warn
            pass
        # Validate manifold
        manifolds = set(DataAttributes.loc['Manifold'].astype(str).values)
        supported = {'linear', 'circular', 'spherical'}
        if not manifolds.issubset(supported):
            raise ValueError('Invalid entry in DataAttributes Manifold')
        # Domain checks: each entry should be a length-2 numeric iterable
        def check_domain(x):
            try:
                arr = list(x)
                return len(arr) == 2 and isinstance(arr[0], (int, float)) and isinstance(arr[1], (int, float)) and arr[0] < arr[1]
            except Exception:
                return False
        domains = DataAttributes.loc['Domain'].values
        if not all(check_domain(d) for d in domains):
            raise ValueError('Invalid entry in DataAttributes Domain')
        # Normalize Units NaN to empty string
        units = DataAttributes.loc['Units'].values
        for idx, u in enumerate(units):
            if isinstance(u, float) and np.isnan(u):
                DataAttributes.iat[DataAttributes.index.get_loc('Units'), idx] = ''
        return DataAttributes

    @staticmethod
    def check_History(History):
        return History

    @staticmethod
    def check_ConstructorHandle(ConstructorHandle):
        # Accept None or a callable/class
        if ConstructorHandle is None:
            return ConstructorHandle
        if not callable(ConstructorHandle):
            raise ValueError('ConstructorHandle is not callable')
        return ConstructorHandle

    # ---- Fluent adders ----
    def add_Data(self, Data: pd.DataFrame):
        Data = TimeSeriesBuilder.check_Data(Data)
        self.Data = Data
        self._data_added = True
        return self

    def add_Metadata(self, Metadata: dict):
        Metadata = TimeSeriesBuilder.check_Metadata(Metadata)
        self.Metadata = Metadata
        self._metadata_added = True
        return self

    def add_IsAnomalous(self, IsAnomalous: pd.DataFrame):
        if IsAnomalous is None:
            #self.IsAnomalous = None
            self.IsAnomalous = self.populate_IsAnomalous(self.Data)
        else:
            self.IsAnomalous = TimeSeriesBuilder.check_IsAnomalous(IsAnomalous)
        self._is_anomalous_added = True
        return self

    def add_IsMissing(self, IsMissing: pd.DataFrame):
        if IsMissing is None:
            #self.IsMissing = None
            self.IsMissing = self.populate_IsMissing(self.Data)
        else:
            self.IsMissing = TimeSeriesBuilder.check_IsMissing(IsMissing)
        self._is_missing_added = True
        return self

    def add_DataAttributes(self, DataAttributes: pd.DataFrame):
        DataAttributes = TimeSeriesBuilder.check_DataAttributes(DataAttributes)
        self.DataAttributes = DataAttributes
        self._data_attributes_added = True
        return self

    def add_History(self, History):
        self.History = TimeSeriesBuilder.check_History(History)
        self._history_added = True
        return self

    def add_ConstructorHandle(self, ConstructorHandle):
        ConstructorHandle = TimeSeriesBuilder.check_ConstructorHandle(ConstructorHandle)
        self.ConstructorHandle = ConstructorHandle
        self._constructor_handle_added = True
        return self

    def build(self, constructor=None):
        # required
        if not self._data_added:
            raise ValueError('Data is a required property to build a TimeSeries')
        if not self._metadata_added:
            raise ValueError('Metadata is a required property to build a TimeSeries')
        if not self._data_attributes_added:
            raise ValueError('DataAttributes is a required property to build a TimeSeries')

        # auto-populate IsAnomalous / IsMissing
        if not self._is_anomalous_added:
            self.add_IsAnomalous(TimeSeriesBuilder.populate_IsAnomalous(self.Data))
        if not self._is_missing_added:
            self.add_IsMissing(TimeSeriesBuilder.populate_IsMissing(self.Data))

        # column name checks
        col_Data = list(self.Data.columns)
        col_DataAttributes = list(self.DataAttributes.columns)
        col_IsAnomalous = list(self.IsAnomalous.columns) if self.IsAnomalous is not None else []
        col_IsMissing = list(self.IsMissing.columns) if self.IsMissing is not None else []

        if not all(c in col_DataAttributes for c in col_Data):
            raise ValueError('Data Attributes must contain same column names as Data')
        if not all(c in (['time'] + col_IsAnomalous) for c in col_Data):
            raise ValueError('IsAnomalous must contain same column names as Data')
        if not all(c in (['time'] + col_IsMissing) for c in col_Data):
            raise ValueError('IsMissing must contain same column names as Data')

        # Constructor handle
        if constructor is not None:
            self.add_ConstructorHandle(constructor)

        if self.ConstructorHandle is None:
            raise ValueError('ConstructorHandle must be provided to build')

        # instantiate
        ts = self.ConstructorHandle(self.Data, self.Metadata, self.IsAnomalous, self.IsMissing, self.DataAttributes, self.History)

        # Verify standard
        if hasattr(ts, 'check_standard'):
            if not ts.check_standard():
                raise ValueError('Cannot build due to non-compliance with data standard. Please check STAIT standard requirements')

        return ts
