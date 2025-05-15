#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
TimeSeries top-level class definition for STAIT timeseries data that
assumes filename provided has both a Parquet (.pqt) and JSON (.json) component.

Example:
  myData = TimeSeries.read_stait('filepath/filename')

See also GazeData, TrackerData

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
number W911QX21D0004
Contributors: Mike Nonte, Jon Touryan, Robert Smith
"""

import json
import copy
import math
import pandas as pd
import numpy as np
from TimeSeriesBuilder import TimeSeriesBuilder
from detect_gaze_utils import detectGazeShifts, detectGazeFixations
from scipy import signal
from scipy.interpolate import interp1d

class TimeSeries:
    """Main TimeSeries class for STAIT timeseries data."""
    
    def __init__(self, data, metadata, is_anomalous, is_missing, data_attributes, history):
        """Initialize a TimeSeries instance."""
        # FIXME - assert types
        self.Data = data
        self.Metadata = metadata
        self.IsAnomalous = is_anomalous
        self.IsMissing = is_missing
        self.DataAttributes = data_attributes
        self.History = history
        self.ConstructorHandle = TimeSeries
    
    @staticmethod
    def read_stait(fpath):
        """
        Read STAIT format timeseries data from file.
        
        Args:
            fpath: File path without extension (.pqt and .json will be added)
        
        Returns:
            TimeSeries: New TimeSeries instance
        """
        # TODO - prevent reading new TimeSeries after one has been loaded
        return TimeSeriesBuilder.read_stait(fpath).build(TimeSeries)
    
    @staticmethod
    def write_json(data, fpath):
        """Write data to JSON file."""
        with open(f"{fpath}.json", 'w') as f:
            json.dump(data, f)
    
    @staticmethod
    def merge(ts1, ts2):
        """
        Merges two timeseries horizontally.
        
        NOTE: KEEP PROTECTED UNTIL FULLY TESTED
        TODO: handle mismatching TimeSeries class/subclass
        """
        # Merge Data
        assert ts1.Data.shape[0] == ts2.Data.shape[0], 'Sample numbers of TimeSeries do not match. Cannot merge these TimeSeries'
        
        col_names1 = list(ts1.Data.columns)
        col_names2 = list(ts2.Data.columns)
        
        # Remove 'time' from the second DataFrame to avoid duplicates
        if 'time' in col_names2:
            col_names2.remove('time')
        
        # Merge the DataFrames
        merged_data = pd.concat([ts1.Data[col_names1], ts2.Data[col_names2]], axis=1)
        
        # Merge Metadata
        if ts1.Metadata is None and ts2.Metadata is None:
            metadata = None
        elif ts1.Metadata is not None and ts2.Metadata is None:
            metadata = ts1.Metadata
        elif ts1.Metadata is None and ts2.Metadata is not None:
            metadata = ts2.Metadata
        else:
            # FIXME - merge Metadata if they do not match
            metadata = ts1.Metadata
        
        # Merge IsAnomalous
        if ts1.IsAnomalous is None and ts2.IsAnomalous is None:
            is_anomalous = None
        elif ts1.IsAnomalous is not None and ts2.IsAnomalous is None:
            is_anomalous = ts1.IsAnomalous
        elif ts1.IsAnomalous is None and ts2.IsAnomalous is not None:
            is_anomalous = ts2.IsAnomalous
        else:
            assert ts1.IsAnomalous.shape[0] == ts2.IsAnomalous.shape[0], 'Sample numbers of TimeSeries.IsAnomalous do not match. Cannot merge these TimeSeries'
            is_anomalous = pd.concat([ts1.IsAnomalous, ts2.IsAnomalous], axis=1)
        
        # Merge IsMissing
        if ts1.IsMissing is None and ts2.IsMissing is None:
            is_missing = None
        elif ts1.IsMissing is not None and ts2.IsMissing is None:
            is_missing = ts1.IsMissing
        elif ts1.IsMissing is None and ts2.IsMissing is not None:
            is_missing = ts2.IsMissing
        else:
            assert ts1.IsMissing.shape[0] == ts2.IsMissing.shape[0], 'Sample numbers of TimeSeries.IsMissing do not match. Cannot merge these TimeSeries'
            is_missing = pd.concat([ts1.IsMissing, ts2.IsMissing], axis=1)
        
        # Merge DataAttributes
        if ts1.DataAttributes is None and ts2.DataAttributes is None:
            data_attributes = None
        elif ts1.DataAttributes is not None and ts2.DataAttributes is None:
            data_attributes = ts1.DataAttributes
        elif ts1.DataAttributes is None and ts2.DataAttributes is not None:
            data_attributes = ts2.DataAttributes
        else:
            col_names1 = list(ts1.DataAttributes.columns)
            col_names2 = list(ts2.DataAttributes.columns)
            if 'time' in col_names2:
                col_names2.remove('time')
            data_attributes = pd.concat([ts1.DataAttributes, ts2.DataAttributes[col_names2]], axis=1)
        
        # TODO: Consolidate type and set constructor handle
        ts_builder = TimeSeriesBuilder()
        ts_builder.add_Data(merged_data)
        ts_builder.add_Metadata(metadata)
        ts_builder.add_IsAnomalous(is_anomalous)
        ts_builder.add_IsMissing(is_missing)
        ts_builder.add_DataAttributes(data_attributes)
        
        return ts_builder.build(TimeSeries)
    
    def _update_History(self):
        """Update the history of operations performed on this TimeSeries."""
        import inspect
        caller_name = inspect.currentframe().f_back.f_code.co_name
        
        if not isinstance(self.History, list):
            self.History = [caller_name]
        else:
            self.History.append(caller_name)
    
    def write_stait(self, fpath):
        """
        Write data to split pqt and json files.
        
        Args:
            fpath: File path without extension
        """
        #TODO note that I just switched from head to self here. That migth break shit
        ts = TimeSeriesBuilder.copy(self)
        
        # Copy Metadata into new dict
        metadata = ts.Metadata
        
        # Convert DataAttributes to a nested dict structure
        if ts.DataAttributes is not None:
            col_names = list(ts.DataAttributes.columns)
            row_names = list(ts.DataAttributes.index)
            data_attributes = {}
            
            for col in col_names:
                data_attributes[col] = {}
                for row in row_names:
                    data_attributes[col][row] = ts.DataAttributes.at[row, col]
            
            metadata['DataAttributes'] = data_attributes
        
        # Write Metadata to .json
        self.write_json(metadata, fpath)
        
        # Create a copy of Data DataFrame
        data = ts.Data.copy(deep=True)
        
        # Append IsMissing if it exists
        if ts.IsMissing is not None:
            is_missing = ts.IsMissing.copy(deep=True)
            col_names = list(is_missing.columns)
            is_missing.columns = [f"is_missing_{col}" for col in col_names]
            data = pd.concat([data, is_missing], axis=1)
        
        # Append IsAnomalous if it exists
        if ts.IsAnomalous is not None:
            data = pd.concat([data, ts.IsAnomalous], axis=1)
        
        # Write Data to parquet file
        data.to_parquet(f"{fpath}.pqt")
    
    def drop(self, col_names):
        """
        Drop specified columns from time series object.
        
        Args:
            col_names: List of column names to drop
            
        Returns:
            TimeSeries: New TimeSeries with specified columns dropped
        """
        assert isinstance(col_names, list) and all(isinstance(col, str) for col in col_names), 'col_names must be a list of strings'
        #TODO Switched from head to self. See if it breaks anything
        ts = ts=TimeSeriesBuilder.copy(self)
        current_col_names = list(ts.Data.columns)
        
        assert 'time' not in col_names, 'time cannot be dropped'
        assert all(col in current_col_names for col in col_names), 'Could not find one or more of col_names in .Data'
        
        ts._update_History()
        
        # Drop columns from Data
        ts.Data = ts.Data.drop(columns=col_names)
        
        # Drop columns from IsMissing if it exists
        if ts.IsMissing is not None:
            missing_col_names = list(ts.IsMissing.columns)
            cols_to_drop = [col for col in col_names if col in missing_col_names]
            if cols_to_drop:
                ts.IsMissing = ts.IsMissing.drop(columns=cols_to_drop)
        
        # Drop columns from IsAnomalous if it exists
        if ts.IsAnomalous is not None:
            anomalous_col_names = list(ts.IsAnomalous.columns)
            cols_to_drop = [col for col in col_names if col in anomalous_col_names]
            if cols_to_drop:
                ts.IsAnomalous = ts.IsAnomalous.drop(columns=cols_to_drop)
        
        # Drop columns from DataAttributes if it exists
        if ts.DataAttributes is not None:
            attributes_col_names = list(ts.DataAttributes.columns)
            cols_to_drop = [col for col in col_names if col in attributes_col_names]
            if cols_to_drop:
                ts.DataAttributes = ts.DataAttributes.drop(columns=cols_to_drop)
        
        return ts
    
    def keep(self, col_names):
        """
        Keep specified columns from time series object.
        
        Args:
            col_names: List of column names to keep
            
        Returns:
            TimeSeries: New TimeSeries with only specified columns kept
        """
        assert isinstance(col_names, list) and all(isinstance(col, str) for col in col_names), 'col_names must be a list of strings'
        #TODO Switched from head to self, see if it breaks anything
        ts = ts=TimeSeriesBuilder.copy(self)
        current_col_names = list(ts.Data.columns)
        
        # Ensure that 'time' is kept
        if 'time' not in col_names:
            col_names = ['time'] + col_names
        
        assert all(col in current_col_names for col in col_names), 'Could not find one or more of col_names in .Data'
        
        ts._update_History()
        
        # Keep only specified columns in Data
        cols_to_drop = [col for col in current_col_names if col not in col_names]
        ts.Data = ts.Data.drop(columns=cols_to_drop)
        
        # Keep only specified columns in IsMissing if it exists
        if ts.IsMissing is not None:
            missing_col_names = list(ts.IsMissing.columns)
            cols_to_drop = [col for col in missing_col_names if col not in col_names]
            if cols_to_drop:
                ts.IsMissing = ts.IsMissing.drop(columns=cols_to_drop)
        
        # Keep only specified columns in IsAnomalous if it exists
        if ts.IsAnomalous is not None:
            anomalous_col_names = list(ts.IsAnomalous.columns)
            cols_to_drop = [col for col in anomalous_col_names if col not in col_names]
            if cols_to_drop:
                ts.IsAnomalous = ts.IsAnomalous.drop(columns=cols_to_drop)
        
        # Keep only specified columns in DataAttributes if it exists
        if ts.DataAttributes is not None:
            attributes_col_names = list(ts.DataAttributes.columns)
            cols_to_drop = [col for col in attributes_col_names if col not in col_names]
            if cols_to_drop:
                ts.DataAttributes = ts.DataAttributes.drop(columns=cols_to_drop)
        
        return ts
    
    def slice_time(self, start_time, stop_time):
        """
        Return a slice of current timeseries based on specified start and stop times.
        
        Args:
            start_time: Start time for slice
            stop_time: End time for slice
            
        Returns:
            TimeSeries: New TimeSeries with the time slice
        """
        assert start_time >= self.Data['time'].min() and start_time <= self.Data['time'].max(), 'Slice start time is outside of timeseries temporal bounds.'
        assert stop_time >= self.Data['time'].min() and stop_time <= self.Data['time'].max(), 'Slice stop time is outside of timeseries temporal bounds.'
        #todo swithced from head to self see if it breaks anthing
        #ts = ts=TimeSeriesBuilder.copy(self)
        
        # Filter data by time range
        idx_time=self.Data[self.Data.time.between(start_time,stop_time, 'both')].index.tolist()
        data=self.Data.loc[idx_time].copy(deep=True)
        #data=self.Data.time[self.Data.time.between(start_time,stop_time,'both')].copy(deep=True)
        
 #       data = self.Data[idx_time].copy(deep=True)
        
        if self.IsMissing is not None:
            is_missing = self.IsMissing.loc[idx_time].copy(deep=True)
            #is_missing = self.IsMissing[self.IsMissing.time.between(start_time, stop_time, 'both')].copy(deep=True)
        else:
            is_missing = None
        
        if self.IsAnomalous is not None:
            is_anomalous = self.IsAnomalous.loc[idx_time].copy(deep=True)
            #is_anomalous = self.IsAnomalous[self.IsAnomalous.time.between(start_time, stop_time, 'both')].copy(deep=True)
        else:
            is_anomalous = None
        
        ts_builder = TimeSeriesBuilder.copy(self)
        ts_builder.add_Data(data)
        ts_builder.add_IsMissing(is_missing)
        ts_builder.add_IsAnomalous(is_anomalous)
        
        return ts_builder.build()
    
    def pipe(self, function_handle, *args, **kwargs):
        """
        Apply user-defined function to the TimeSeries.
        
        Args:
            function_handle: Function to apply
            *args, **kwargs: Arguments to pass to the function
            
        Returns:
            TimeSeries: Result of applying function to this TimeSeries
        """
        assert callable(function_handle), 'Input to pipe must be a callable function that returns a TimeSeries'
        
        ts = TimeSeriesBuilder.copy(self)
        ts._update_History()
        
        ts = function_handle(ts, *args, **kwargs)
        assert isinstance(ts, TimeSeries), 'Pipe functions must return a TimeSeries'
        
        return ts
    
    def derivative(self):
        """
        Compute time derivative of all columns.
        
        Returns:
            TimeSeries: New TimeSeries with derivatives
        """
        ts = TimeSeriesBuilder.copy(self)
        ts._update_History()
        
        col_names = [col for col in ts.Data.columns if col != 'time']
        print(col_names)
        
        # Create a copy of data for processing and DataAttributes for updating information
        data = ts.Data.copy(deep=True)
        
        # Check for required attributes
        assert ts.DataAttributes is not None, 'DataAttributes is missing. Cannot compute derivative without Manifold.'
        assert 'Manifold' in ts.DataAttributes.index, 'Manifold is missing from DataAttributes. Cannot compute derivative.'
        
        data_attributes = ts.DataAttributes.copy(deep=True)
        print('gotDataAttributes')
        time_diff=data.time.diff()/ts.Metadata['Timescaler']
        for col in col_names:
            # Determine manifold of data in this column
            manifold = data_attributes.at['Manifold', col]            
            if manifold == 'linear':
                # Calculate derivatives (with 0 as the first value)
                data[col] = data[col].diff()/time_diff
                
                # set first line to 0 because nan
                data.loc[0,col]=0                
            elif manifold == 'circular':
                # test this once I have circular data
                domain = data_attributes.at['Domain', col]
                tol = (domain[0] - domain[1]) / 2
                # Unwrap circular data to prevent discontinuities
                unwrapped = np.unwrap(data[:, idx_col], discont=tol)
                
                # Calculate time differences and value differences
                col_derivative = np.diff(unwrapped)/ time_diff
                data[col] = col_derivative
                data.loc[0,col]=0
                                
                # Update manifold to linear
                data_attributes.at['Manifold', col] = 'linear'
                data_attributes.at['Domain', col] = [-np.inf, np.inf]

            elif manifold == 'spherical':
                print(f"Warning: Derivative of spherical data not currently supported. Skipping processing of {col}")
                continue
                
            else:
                print(f"Warning: Manifold type: {manifold} not recognized. Skipping processing of {col}")
                continue
            
            # Update Units
            current_units = data_attributes.at['Units', col]
            data_attributes.at['Units', col] = f"{current_units}/s"
        
        # Update the Data and DataAttributes
        ts.Data=data
        ts.DataAttributes = data_attributes
        
        return ts
    
    def resample(self, new_rate):
        """
        Resample all columns of time-series to a specified frequency in Hertz.
        
        Args:
            new_rate: New sample rate in Hz
            
        Returns:
            TimeSeries: Resampled TimeSeries
        """
        #todo Resample in python is a slightly wonky. I can use polyresample from scipy.signal to get a similar end result to using resample with mask missing in matlab. However Python is creating more nan values than are present in is_missing which makes mask_missing a lost cause (and which makes the current method of generating is_missing a bit off from the resampled values). Using a resampling rate of 100 and the location_x column as an example Python returns 237208  NAN and matlab is returning 237045
        
        assert isinstance(new_rate, (int, float)), 'new_rate must be numeric'
        
        ts =TimeSeriesBuilder.copy(self)
        ts._update_History()
        
        col_names = [col for col in ts.Data.columns if col != 'time']
        
        # Extract data and time
        data = ts.Data[col_names].values
        time = ts.Data['time'].values / ts.Metadata['Timescaler']
        
        
        # Calculate current sample rate
        old_rate = 1.0 / np.mean(np.diff(time))
        
        # Updated method for handling the resample
        gcd = np.gcd(int(new_rate), int(old_rate))
        up = int(new_rate / gcd)
        down = int(old_rate / gcd)
        new_data = signal.resample_poly(data, up, down, axis=0)
        
        old_duration = time[len(time)-1]-time[0]
        new_length = new_data.shape[0]
        new_time = np.linspace(time[0], time[0] + old_duration, new_length)
        '''
        # Resample .IsMissing
        this snippet follows original matlab code, but the IsMissing table it generates does not actually create a table matching the reality of the nan values using scipy to resample in python. leaving in lest we want to revisit in future.
        
        
        if isinstance(ts.IsMissing, pd.DataFrame):
            is_missing = ts.IsMissing.values.astype(float)  # Convert to float to use interp1
            
            # Equivalent to MATLAB's interp1 with 'nearest' method
            new_is_missing = np.zeros((new_time.shape[0], is_missing.shape[1]), dtype=bool)
            
            for i in range(is_missing.shape[1]):
                # Using np.interp for the 'nearest' interpolation
                # We need to create a mapping for each column
                indices = np.arange(len(time))
                new_indices = np.interp(new_time, time, indices)
                new_indices = np.round(new_indices).astype(int)
                new_indices = np.clip(new_indices, 0, len(time) - 1)
                new_is_missing[:, i] = is_missing[new_indices, i].astype(bool)
            # Convert back to DataFrame
            ts.IsMissing = pd.DataFrame(new_is_missing, columns=ts.IsMissing.columns)
        '''
        # Replace .Data, update Metadata.SampleRate
        resamp_time = new_time * ts.Metadata["Timescaler"]
        resamp_data_dict = {'time': resamp_time}
        for i, col in enumerate(col_names):
            resamp_data_dict[col] = new_data[:, i]
        resamp_data=pd.DataFrame(resamp_data_dict)
        
        # get new ismissing table
        is_missing_new=resamp_data[col_names].where(resamp_data.isna(),other=False)
        is_missing_new=is_missing_new.where(resamp_data.notna(),other=True)
        
        ts.Data = resamp_data
        ts.Metadata["SampleRate"] = new_rate
        ts.IsMissing = is_missing_new
        '''
        # Replace missing values with NaN
        if ts.IsMissing is not None:
            ts = ts.mask_missing()
        '''
        return ts
        
    def mask_missing(self):
        """
        Mask missing data with NaN.
        
        Returns:
            TimeSeries: TimeSeries with missing values replaced by NaN
        """
        ts = TimeSeriesBuilder.copy(self)
        
        if ts.IsMissing is not None:
            for col_name in ts.IsMissing.columns:
                # Get boolean mask of missing values
                mask = ts.IsMissing[col_name].values
                
                # Apply mask to corresponding column in Data
                if col_name in ts.Data.columns:
                    ts.Data.loc[mask, col_name] = np.nan
        else:
            print('Warning: IsMissing table is not populated. Skipping masking.')
        
        return ts
    
    def __getattr__(self, name):
        """Allow dot indexing to access Data columns."""
        if hasattr(self, 'Data') and name in self.Data.columns:
            return self.Data[name]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

class TimeSeriesBuilder(TimeSeries):
    """Builder class for TimeSeries objects."""
    
    def __init__(self):
        """Initialize TimeSeriesBuilder."""
        self.Data = None
        self.Metadata = None
        self.IsAnomalous = None
        self.IsMissing = None
        self.DataAttributes = None
        self.History = None
        self.ConstructorHandle = None
    
    @staticmethod
    def copy(ts):
        """
        Create a new builder with properties copied from an existing TimeSeries.
        
        Args:
            ts: TimeSeries object to copy from
            
        Returns:
            TimeSeriesBuilder: New builder with copied properties
        """
        new_builder = TimeSeriesBuilder()
        new_builder.Data = ts.Data
        new_builder.Metadata = ts.Metadata
        new_builder.IsAnomalous = ts.IsAnomalous
        new_builder.IsMissing = ts.IsMissing
        new_builder.DataAttributes = ts.DataAttributes
        new_builder.History = ts.History
        new_builder.ConstructorHandle = ts.ConstructorHandle
        return new_builder
    
    @staticmethod
    def read_stait(fpath):
        """
        Read STAIT format data from file.
        
        Args:
        
            fpath: File path without extension
            
        Returns:
            TimeSeriesBuilder: New builder with data loaded from file
        """
        Data, IsMissing = TimeSeriesBuilder._read_data(f"{fpath}.pqt")
        Metadata = TimeSeriesBuilder._read_json(f"{fpath}.json")
        Metadata, DataAttributes = TimeSeriesBuilder._split_meta_attributes(Metadata)
        return (TimeSeriesBuilder()
                .add_Data(Data)
                .add_IsMissing(IsMissing)
                .add_Metadata(Metadata)
                .add_DataAttributes(DataAttributes))
    
    @staticmethod
    def _read_json(fpath):
        """Read JSON data from file."""
        with open(fpath, 'r') as f:
            return json.load(f)
    
    @staticmethod
    def _split_meta_attributes(Metadata):
        """
        Split DataAttributes from Metadata.
        
        Args:
            Metadata: Metadata dict that may contain DataAttributes
            
        Returns:
            tuple: (Metadata dict without DataAttributes, DataAttributes DataFrame)
        """
        # FIXME - enforce checks on attributes, column names
        if 'DataAttributes' in Metadata:
            DataAttributes_dict = Metadata['DataAttributes']
            col_names = list(DataAttributes_dict.keys())
            
            # Get row names from the first column (assuming all columns have the same rows)
            if col_names:
                row_names = list(DataAttributes_dict[col_names[0]].keys())
                n_col = len(col_names)
                n_row = len(row_names)
                
                # Create a DataFrame from the nested dictionary
                data = {}
                for col in col_names:
                    data[col] = {}
                    for row in row_names:
                        data[col][row] = DataAttributes_dict[col][row]
                
                DataAttributes = pd.DataFrame(data)
                
                # Remove DataAttributes from Metadata
                del Metadata['DataAttributes']
            else:
                DataAttributes = None
        else:
            DataAttributes = None
        
        return Metadata, DataAttributes
    
    @staticmethod
    def _read_data(fpath):
        """
        Read Parquet data.
        
        Args:
            fpath: Path to Parquet file
            
        Returns:
            tuple: (Data DataFrame, IsMissing DataFrame or None)
        """
        # Read Parquet data into DataFrame
        Data = pd.read_parquet(fpath)
        
        Data = TimeSeriesBuilder._set_column_order(Data)
        Data, IsMissing = TimeSeriesBuilder._split_data_ismissing(Data)

        return Data, IsMissing
    
    @staticmethod
    def _set_column_order(Data):
        """
        Ensure 'time' column is the first column.
        
        Args:
            Data: DataFrame
            
        Returns:
            DataFrame: DataFrame with 'time' as the first column
        """
        col_names = list(Data.columns)
        if 'time' not in col_names:
            raise ValueError('time column is missing')
        
        # Move 'time' column to the first position if it's not already
        if col_names[0] != 'time':
            cols = ['time'] + [col for col in col_names if col != 'time']
            Data = Data[cols]
        
        return Data
    
    @staticmethod
    def _split_data_ismissing(Data):
        """
        Extract IsMissing columns from Data.
        
        Args:
            Data: DataFrame
            
        Returns:
            tuple: (Data DataFrame without is_missing columns, 
                   IsMissing DataFrame or None)
        """
        # Detect if Data has is_missing_ columns
        column_names = list(Data.columns)
        is_missing_cols = [col for col in column_names if col.startswith('is_missing_')]
        
        if is_missing_cols:
            # Copy is_missing_ columns into IsMissing
            IsMissing = Data[is_missing_cols].copy(deep=True)
            
            # Rename columns to remove 'is_missing_' prefix
            IsMissing.columns = [col.replace('is_missing_', '') for col in is_missing_cols]
            
            # Remove is_missing_ columns from Data
            Data = Data.drop(columns=is_missing_cols)
        else:
            IsMissing = None
        
        return Data, IsMissing
    
    def add_Data(self, Data):
        """
        Add Data to builder.
        
        Args:
            Data: DataFrame
            
        Returns:
            TimeSeriesBuilder: self
        """
        assert isinstance(Data, pd.DataFrame), 'Data must be a pandas DataFrame.'
        assert 'time' in Data.columns, 'Data must contain a time column.'
        self.Data = Data
        print(self.Data.shape)
        return self
    
    def add_Metadata(self, Metadata):
        """
        Add Metadata to builder.
        
        Args:
            Metadata: Metadata dict
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.Metadata = Metadata
        return self
    
    def add_IsAnomalous(self, IsAnomalous):
        """
        Add IsAnomalous to builder.
        
        Args:
            IsAnomalous: IsAnomalous DataFrame or None
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.IsAnomalous = IsAnomalous
        return self
    
    def add_IsMissing(self, IsMissing):
        """
        Add IsMissing to builder.
        
        Args:
            IsMissing: IsMissing DataFrame or None
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.IsMissing = IsMissing
        return self
    
    def add_DataAttributes(self, DataAttributes):
        """
        Add DataAttributes to builder.
        
        Args:
            DataAttributes: DataAttributes DataFrame or None
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.DataAttributes = DataAttributes
        return self
    
    def add_History(self, History):
        """
        Add History to builder.
        
        Args:
            History: History list
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.History = History
        return self
    
    def add_ConstructorHandle(self, ConstructorHandle):
        """
        Add ConstructorHandle to builder.
        
        Args:
            ConstructorHandle: Constructor function
            
        Returns:
            TimeSeriesBuilder: self
        """
        self.ConstructorHandle = ConstructorHandle
        return self
    
    def build(self, constructor=None):
        """
        Build TimeSeries object.
        
        Args:
            constructor: Constructor function (optional)
            
        Returns:
            TimeSeries: New TimeSeries instance
        """
        if constructor is None:
            constructor = self.ConstructorHandle
        
        return constructor(
            self.Data,
            self.Metadata,
            self.IsAnomalous,
            self.IsMissing,
            self.DataAttributes,
            self.History
            )

class TrackerData(TimeSeries):
    """
    TrackerData is a subclass of TimeSeries for STAIT timeseries data
    representing position and orientation of an actor in world coordinates.
    
    TrackerData extends the TimeSeries Class to include methods to check for
    compliance with STAIT Gaze Data formatting requirements.
    
    Example Use:
        my_tracker_data = TrackerData.read_stait('filepath/filename')
    """
    
    @classmethod
    def read_stait(cls, fpath):
        """
        Create new TrackerData instance from data in split .pqt and .json files
        
        Args:
            fpath (str): Path to file (without extension)
            
        Returns:
            TrackerData: New TrackerData object
        """
        return TimeSeriesBuilder.read_stait(fpath).build(cls)
    
    def __init__(self, *args, **kwargs):
        """
        Initialize a TrackerData object.
        """
        super().__init__(*args, **kwargs)
        self.ConstructorHandle = TrackerData
    
    def check_data(self):
        """
        Check if the data contains all required fields for head tracking data.
        """
        required_fields = ['time', 'location_x', 'location_y', 'location_z', 
                           'forward_x', 'forward_y', 'forward_z', 
                           'left_x', 'left_y', 'left_z', 
                           'up_x', 'up_y', 'up_z']
        
        actual_fields = self.Data.columns.tolist()
        missing_fields = [field for field in required_fields if field not in actual_fields]
        
        if not missing_fields:
            print('HeadData contains all required fields.')
        else:
            missing_str = '\n'.join(missing_fields)
            raise ValueError(f'HeadData is missing the following required fields:\n{missing_str}')
    
    def add_quat(self):
        """
        Append Quaternions to time series
        
        Returns:
            TrackerData: New TrackerData with quaternions added
        """
        ts = self.__class__(*[getattr(self, attr) for attr in ['Data', 'Metadata', 'IsAnomalous', 'IsMissing', 'DataAttributes', 'History']])
        
        # Calculate quaternions from rotation matrix
        quat_w = np.sqrt(1 + ts.Data.forward_x + ts.Data.left_y + ts.Data.up_z) / 2
        quat_x = (ts.Data.up_y - ts.Data.left_z) / (4 * quat_w)
        quat_y = (ts.Data.forward_z - ts.Data.up_x) / (4 * quat_w)
        quat_z = (ts.Data.left_x - ts.Data.forward_y) / (4 * quat_w)
        
        # Create DataFrame with quaternions
        quat_dict = {
            'quat_w': quat_w,
            'quat_x': quat_x,
            'quat_y': quat_y,
            'quat_z': quat_z
        }
        quat_table = pd.DataFrame(quat_dict)
        
        # Add time column
        quat_df = pd.DataFrame({'time': ts.Data['time']})
        quat_df = pd.concat([quat_df, quat_table], axis=1)
        
        # Create DataAttributes for new data
        data_attributes_data = [
            ['s', '', '', '', ''],  # Units
            ['linear', 'spherical', 'spherical', 'spherical', 'spherical'],  # Manifold
            [[-np.inf, np.inf], [-np.inf, np.inf], [-np.inf, np.inf], [-np.inf, np.inf], [-np.inf, np.inf]]  # Domain
        ]
        
        data_attributes = pd.DataFrame(
            data_attributes_data,
            index=['Units', 'Manifold', 'Domain'],
            columns=quat_df.columns
        )
        
        # Create a new ts to hold quat data
        ts_builder = TimeSeriesBuilder()
        ts_builder.add_Data(quat_df)
        ts_builder.add_DataAttributes(data_attributes)
        ts_quat = ts_builder.build(TrackerData)
        
        # Merge with original data
        return TimeSeries.merge(ts, ts_quat)
    
    def add_euler(self, rot_order='XYZ'):
        """
        Append euler angles to time series in a specified order
        
        Args:
            rot_order (str): Rotation order as a three character string (default is 'XYZ')
            
        Returns:
            TrackerData: New TrackerData with Euler angles added
        """
        if not isinstance(rot_order, str) or len(rot_order) != 3:
            raise ValueError("rot_order must be a three-character string")
        
        ts = self.__class__(*[getattr(self, attr) for attr in ['Data', 'Metadata', 'IsAnomalous', 'IsMissing', 'DataAttributes', 'History']])
        
        # Extract components of the forward, left, and up vectors
        forward_x = ts.Data.forward_x
        forward_y = ts.Data.forward_y
        forward_z = ts.Data.forward_z
        up_y = ts.Data.up_y;       # Y component of the up vector
        up_z = ts.Data.up_z;       # Z component of the up vector
        if rot_order == 'XYZ':
            # Roll (X), Pitch (Y), Yaw (Z)
            roll = np.arctan2(up_y, up_z);
            pitch = np.arctan2(forward_z, np.sqrt(forward_x**2 + forward_y**2))
            yaw = np.arctan2(forward_y, forward_x);
        elif rot_order == 'ZYX':
            # Yaw (Z), Pitch (Y), Roll (X)
            yaw = np.arctan2(forward_y, forward_x);
            pitch = np.arctan2(forward_z, np.sqrt(forward_x**2 + forward_y**2));
            roll = np.arctan2(up_y, up_z);

        elif rot_order == 'YXZ':
            # Pitch (Y), Roll (X), Yaw (Z)
            pitch = np.arctan2(forward_z, np.sqrt(forward_x**2 + forward_y**2));
            roll = np.arctan2(up_y, up_z);
            yaw = np.arctan2(forward_y, forward_x);

        elif rot_order == 'XZY':
            # Roll(X), Yaw (Z), Pitch (Y)
            roll = np.arctan2(up_y,up_z);
            yaw = np.arctan2(forward_y, np.sqrt(forward_x**2+forward_z**2));
            pitch = np.arctan2 (forward_z,forward_x);

        elif rot_order == 'ZXY':
            # Yaw (Z), Roll(X), Pitch (Y)
            yaw = np.arctan2(forward_y,forward_x);
            roll = np.arctan2(up_y,up_z);
            pitch = np.arctan2 (-forward_z,np.sqrt(forward_x**2+forward_z**2));
        else:
            print('Rotation order not yet supported.');
           
# Set Column Order per Rotation Order and Convert to Degrees
        decode = {'X': 'roll', 'Y': 'pitch', 'Z': 'yaw'}
        
        # Create dictionary to store Euler angles
        euler_dict = {}
        for i in range(3):
            euler_name = decode[rot_order[i]]  # Get the corresponding Euler name
            euler_dict[euler_name] = np.degrees(locals()[euler_name])  # Convert to degrees
        
        # Convert to DataFrame
        euler_df = pd.DataFrame(euler_dict)
        euler_df = pd.concat([ts.Data[['time']], euler_df], axis=1)
        
        # Create DataAttributes for new data
        data_attributes = pd.DataFrame(
            [['s', 'radians', 'radians', 'radians'],
             ['linear', 'circular', 'circular', 'circular'],
             [[-float('inf'), float('inf')], [-np.pi, np.pi], [-np.pi, np.pi], [-np.pi, np.pi]]],
            index=['Units', 'Manifold', 'Domain'],
            columns=euler_df.columns
        )
        
        # Create a new TimeSeriesBuilder to hold Euler data
        ts_builder = TimeSeriesBuilder()
        ts_builder.add_Data(euler_df)
        ts_builder.add_DataAttributes(data_attributes)
        ts_euler = ts_builder.build(TrackerData)
        
        # Merge the original time series with the Euler angles time series
        return TimeSeries.merge(ts, ts_euler)




class GazeData(TimeSeries):
    """
GazeData is a subclass of TimeSeries for STAIT timeseries data
representing gaze of an actor. GazeData inherits the TimeSeries class
constructor and requires a path to a location containing a Parquet
(.pqt) STAIT time-series file and its associated STAIT metadata JSON
(.json) file.

GazeData extends the TimeSeries Class to include methods to check for
compliance with STAIT Gaze Data formatting requirements and methods
specific to the analysis of gaze data, such as the detection of gaze
shifts.

Example Use:
    myGazeData = GazeData.read_stait('filepath/filename')

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
number W911QX21D0004
Contributors: Mike Nonte, Jon Touryan, Thomas Dang
    GazeData class for handling STAIT timeseries data representing gaze of an actor.
    """
    
    @staticmethod
    def read_stait(fpath):
        """
        Create new GazeData instance from data in split .pqt and .json files

        Args:
            fpath (str): Path to the STAIT data file

        Returns:
            GazeData: New instance populated with data from the files
        """
        return TimeSeriesBuilder.read_stait(fpath).build(GazeData)
    
    def __init__(self, *args, **kwargs):
        """
        Class Constructor
        """
        # Call Superclass (TimeSeries) class constructor
        super().__init__(*args, **kwargs)
        self.ConstructorHandle = GazeData
    
    def check_data(self):
        """
        Check if the data contains all required fields for gaze data
        """
        required_fields = ['time', 'location_x', 'location_y', 'location_z',
                          'direction_x', 'direction_y', 'direction_z']
        actual_fields = list(self.Data.columns)
        missing_fields = [field for field in required_fields if field not in actual_fields]
        
        if not missing_fields:
            print('GazeData contains all required fields.')
        else:
            missing_fields_str = '\n'.join(missing_fields)
            raise ValueError(f'GazeData is missing the following required fields:\n{missing_fields_str}')
    
    def add_horizon_angles(self):
        """
        Add Azimuth and Elevation to GazeData
        
        Returns:
            GazeData: New instance with horizon angles added
        """
        ts = TimeSeriesBuilder.copy(self)
        
        # Extract components
        x = ts.Data['direction_x']  # FORWARD
        y = ts.Data['direction_y']  # LEFT
        z = ts.Data['direction_z']  # UP
        
        # Compute azimuth (angle in XY-plane from FORWARD)
        azimuth = np.arctan2(y, x)  # Angle in Radians
        
        # Compute elevation (angle above XY-plane)
        elevation = np.arctan2(z, np.sqrt(x**2 + y**2))  # Angle in Radians
        
        # Create dictionary and convert to DataFrame
        horizon_dict = {
            'azimuth': azimuth,
            'elevation': elevation
        }
        horizon_df = pd.DataFrame(horizon_dict)
        horizon_df = pd.concat([ts.Data[['time']], horizon_df], axis=1)
        
        # Create DataAttributes for new data
        data_attributes = pd.DataFrame(
            [['s', 'radians', 'radians'],
             ['linear', 'circular', 'circular'],
             [[-float('inf'), float('inf')], [-np.pi, np.pi], [-np.pi, np.pi]]],
            index=['Units', 'Manifold', 'Domain'],
            columns=horizon_df.columns
        )
        
        # Create missing data table
        missing_df=pd.DataFrame(columns=list(horizon_dict.keys()),data=np.array([gaze.IsMissing.direction_x.values,gaze.IsMissing.direction_x.values]).transpose())
        
        # Create a new TimeSeriesBuilder to hold horizon data
        ts_builder = TimeSeriesBuilder()
        ts_builder.add_Data(horizon_df)
        ts_builder.add_DataAttributes(data_attributes)
        ts_builder.add_IsMissing(missing_df)
        ts_horizon = ts_builder.build(GazeData)
        
        # Merge the original time series with the horizon angles time series
        return TimeSeries.merge(ts, ts_horizon)
    
    def detect_gaze_shifts(self, cfg=None):
        """
        Detect Saccades using Nystrom-Holmqvist method
        
        Args:
            cfg (dict, optional): Configuration dictionary with filter parameters.
                                  If not provided, default values will be used.
        
        Returns:
            tuple: (gaze_shift_event, velMag) where:
                  - gaze_shift_event is a DataFrame with columns 'type', 'start_time', 'stop_time'
                  - velMag is the magnitude of velocity
        """
        # Set default config if not provided
        if cfg is None:
            cfg = {
                'minEventDuration': 0.05,
                'velThresh': 1.5,
                'maxEventDuration': 3,
                'applySG': True,
                'sgLength': 0.2,
                'applyMed': True,
                'medLength': 0.2
            }
        
        # Validate Gaze Data
        self.check_data()
        
        # Prepare data for detectGazeShifts
        time = self.time / self.Metadata['Timescaler']  # conversion to seconds
        eye_unit_vector = np.column_stack([
            self.Data['direction_x'],
            self.Data['direction_y'],
            self.Data['direction_z']
        ])
        
        # Call detectGazeShifts function
        start_time, stop_time, velMag = detectGazeShifts(eye_unit_vector, time, cfg)
        
        # Construct an event table to store saccade start and stop times
        n_row = len(start_time)
        event_data = {
            'type': ['Saccade'] * n_row,
            'start_time': start_time,
            'stop_time': stop_time
        }
        gaze_shift_event = pd.DataFrame(event_data)
        return gaze_shift_event, velMag
    
    def detect_gaze_fixations(self, cfg=None):
        """
        Detect Fixations using an IVT method based on Nystrom-Holmqvist
        
        Args:
            cfg (dict, optional): Configuration dictionary with filter parameters.
                                  If not provided, default values will be used.
        Returns:
            tuple: (fixation_event, velMag) where:
                  - fixation_event is a DataFrame with columns 'type', 'start_time', 'stop_time'
                  - velMag is the magnitude of velocity
        """
        # Set default config if not provided
        if cfg is None:
            cfg = {
                'minEventDuration': 0.2,
                'velThresh': 10,
                'maxEventDuration': 2,
                'applySG': True,
                'sgLength': 0.2,
                'applyMed': True,
                'medLength': 0.2
            }
        
        # Validate Gaze Data
        self.check_data()
        
        # Prepare data for detectGazeFixations
        time = self.time / self.Metadata['Timescaler']
        eye_unit_vector = np.column_stack([
            self.Data['direction_x'],
            self.Data['direction_y'],
            self.Data['direction_z']
        ])
        
        # Call detectGazeFixations function
        start_time, stop_time, velMag = detectGazeFixations(eye_unit_vector, time, cfg)
        
        # Construct an event table to store fixation start and stop times
        n_row = len(start_time)
        event_data = {
            'type': ['Fixation'] * n_row,
            'start_time': start_time,
            'stop_time': stop_time
        }
        fixation_event = pd.DataFrame(event_data)
        
        return fixation_event, velMag
    
    def detect_blink_events(self, cfg=None):
        """
        Detects blinks by identifying the start and stop times of missing gaze data
        
        Args:
            cfg (dict, optional): Configuration dictionary with minimum and maximum event duration.
                                  If not provided, default values will be used.
        Returns:
            pandas.DataFrame: DataFrame with columns 'type', 'start_time', 'stop_time'
        """
        ts = TimeSeriesBuilder.copy(self)
        # Set default config if not provided
        if cfg is None:
            #TODO default settings captures almost all the data in sp01.It lists 288631 valid blinks out of 288684 samples. Is it possible we want to adjust the blink durations?
            cfg = {
                'minEventDuration': 0.010,  # seconds
                'maxEventDuration': 3       # seconds
            }
        time = ts.time / ts.Metadata['Timescaler']
        gaze_not_missing_ix=ts.Data.index.tolist()
        # Get indices for non-missing data and compute time gaps (blinks)
        if isinstance(ts.IsMissing,pd.DataFrame):
            print('good')
            gaze_missing_ix = ts.IsMissing[(~ts.IsMissing['location_x'])& (ts.IsMissing['direction_x'])].index.tolist()
            gaze_not_missing_ix=list(set(gaze_not_missing_ix)-set(gaze_missing_ix))
        # get the locations where time is not missing
        time_not_missing = time.loc[gaze_not_missing_ix].copy(deep=True).reset_index().drop(columns='index')
        time_not_missing=time_not_missing.reset_index()
        time_not_missing.drop(columns='index')
        time_gap = time_not_missing.time.diff().shift(-1)
        # Find valid blink events
        #valid_blinks = time_not_missing[time_not_missing.diff().shift(-1).between(cfg['minEventDuration'],cfg['maxEventDuration'])]
        valid_blinks = time_gap[time_gap.between(cfg['minEventDuration'],cfg['maxEventDuration'])]

        # Obtain start and stop times
        start_idx=valid_blinks.index.tolist()
        start_time = time_not_missing.loc[start_idx,'time'].values.tolist()
 
        stop_idx=[i+1 for i in valid_blinks.index.tolist()]
        #todo fix stop time issue
        stop_time = time_not_missing.loc[stop_idx,'time'].values.tolist()
        # Construct Event Table
        n_row = len(start_time)
        event_data = {
            #fix this row...   
            'type': ['Blink'] * n_row,
            'start_time': start_time,
            'stop_time': stop_time
        }
        blink_event = pd.DataFrame(event_data)
        return blink_event