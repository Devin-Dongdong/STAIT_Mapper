"""
process.py - Python equivalents of MATLAB +process functions used in examples

Implements a minimal subset required by example scripts:
- resample(TimeSeries, new_rate)
- add_azieli(TimeSeries)
- median_filt(TimeSeries, filt_ord, columns_to_process=None)
- derivative(TimeSeries, columns_to_process=None)

The functions operate on `TimeSeries` objects from ClassDefinitions and
return new TimeSeries instances.

Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
Contributors: Thomas Dang, Mike Nonte

Python port: October 2025
Contributors: Jon Touryan
"""

import os
import sys
from copy import deepcopy
from typing import List, Optional

import numpy as np
import pandas as pd
from scipy.signal import medfilt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ClassDefinitions'))
from TimeSeries import TimeSeries


def _get_timescaler(ts: TimeSeries) -> float:
    if isinstance(ts.Metadata, dict) and 'Timescaler' in ts.Metadata:
        return float(ts.Metadata['Timescaler'])
    return 1000.0  # default ms


def resample(ts: TimeSeries, new_rate: float) -> TimeSeries:
    """
    Resample the TimeSeries to a uniform grid at `new_rate` Hz.
    - Uses linear interpolation for Data columns.
    - Uses nearest neighbor for IsMissing/IsAnomalous when present.
    """
    assert isinstance(new_rate, (int, float)) and new_rate > 0
    tscale = _get_timescaler(ts)
    t = ts.Data['time'].to_numpy(dtype=float)
    t_s = t / tscale
    start = t_s[0]
    stop = t_s[-1]
    step = 1.0 / float(new_rate)
    # inclusive end if aligns; otherwise arange up to stop
    new_t_s = np.arange(start, stop + 0.5 * step, step)
    new_t = (new_t_s * tscale).astype(float)

    data_cols = [c for c in ts.Data.columns if c != 'time']
    new_data = {'time': new_t}
    for c in data_cols:
        y = ts.Data[c].to_numpy(dtype=float)
        # handle all-NaN columns gracefully
        if np.all(np.isnan(y)):
            new_y = np.full_like(new_t, np.nan, dtype=float)
        else:
            # build mask for valid values
            m = ~np.isnan(y)
            # if not enough valid points, fill with NaN
            if np.count_nonzero(m) < 2:
                new_y = np.full_like(new_t, np.nan, dtype=float)
            else:
                new_y = np.interp(new_t, t, y, left=np.nan, right=np.nan)
        new_data[c] = new_y

    Data = pd.DataFrame(new_data, columns=['time'] + data_cols)

    # Nearest neighbor for boolean tables
    def _resample_bool_table(tbl: pd.DataFrame) -> Optional[pd.DataFrame]:
        if not isinstance(tbl, pd.DataFrame):
            return None
        arr = tbl.to_numpy(dtype=float)
        out = np.empty((len(new_t), arr.shape[1]), dtype=float)
        for j in range(arr.shape[1]):
            y = arr[:, j]
            # nearest neighbor via argmin of |t - new_t|
            idx = np.searchsorted(t, new_t, side='left')
            idx = np.clip(idx, 0, len(t) - 1)
            # choose closer between idx and idx-1
            idx_left = np.clip(idx - 1, 0, len(t) - 1)
            choose_left = (idx > 0) & (np.abs(new_t - t[idx_left]) <= np.abs(new_t - t[idx]))
            chosen = np.where(choose_left, idx_left, idx)
            out[:, j] = y[chosen]
        out = pd.DataFrame(out.astype(bool), columns=list(tbl.columns))
        return out

    IsMissing = _resample_bool_table(ts.IsMissing)
    IsAnomalous = _resample_bool_table(ts.IsAnomalous)

    Metadata = deepcopy(ts.Metadata) if isinstance(ts.Metadata, dict) else {}
    Metadata['SampleRate'] = float(new_rate)

    return TimeSeries(Data=Data, Metadata=Metadata, IsMissing=IsMissing, IsAnomalous=IsAnomalous, DataAttributes=deepcopy(ts.DataAttributes), History=deepcopy(ts.History))


def add_azieli(ts: TimeSeries) -> TimeSeries:
    """
    Compute horizontal coordinates from direction/forward unit vectors.
    Adds columns: 'azimuth' and 'elevation' in degrees.
    Assumes coordinate frame: X=forward, Y=left, Z=up.
    """
    cols = set(ts.Data.columns)
    if {'direction_x', 'direction_y', 'direction_z'}.issubset(cols):
        x = ts.Data['direction_x'].to_numpy(dtype=float)
        y = ts.Data['direction_y'].to_numpy(dtype=float)
        z = ts.Data['direction_z'].to_numpy(dtype=float)
    elif {'forward_x', 'forward_y', 'forward_z'}.issubset(cols):
        x = ts.Data['forward_x'].to_numpy(dtype=float)
        y = ts.Data['forward_y'].to_numpy(dtype=float)
        z = ts.Data['forward_z'].to_numpy(dtype=float)
    else:
        raise ValueError('To compute azimuth and elevation, a forward or direction vector is required')

    azimuth = np.degrees(np.arctan2(y, x))
    elevation = np.degrees(np.arctan2(z, np.sqrt(x**2 + y**2)))

    # Add az/el to Data
    Data = ts.Data.copy(deep=True)
    Data['azimuth'] = azimuth
    Data['elevation'] = elevation
    # Add az/el to DataAttributes
    DataAttributes = deepcopy(ts.DataAttributes)
    DataAttributes['azimuth'] = ['deg','circular','[-180,180]']
    DataAttributes['elevation'] = ['deg','circular','[-180,180]']    

    # Update IsMissing: mark az/el missing if any source component missing
    IsMissing = deepcopy(ts.IsMissing)
    if isinstance(IsMissing, pd.DataFrame):
        source_cols = []
        if {'direction_x', 'direction_y', 'direction_z'}.issubset(cols):
            source_cols = ['direction_x', 'direction_y', 'direction_z']
        else:
            source_cols = ['forward_x', 'forward_y', 'forward_z']
        if all(c in IsMissing.columns for c in source_cols):
            idx_missing = IsMissing[source_cols].any(axis=1).to_numpy()
            IsMissing = IsMissing.copy(deep=True)
            IsMissing['azimuth'] = idx_missing
            IsMissing['elevation'] = idx_missing

    return TimeSeries(Data=Data, Metadata=deepcopy(ts.Metadata), IsMissing=IsMissing, DataAttributes=DataAttributes, History=deepcopy(ts.History))


def median_filt(ts: TimeSeries, filt_ord: int, columns: Optional[List[str]] = None) -> TimeSeries:
    """
    Apply median filter with odd kernel size `filt_ord` to specified columns.
    If columns_to_process is None, process all non-time columns.
    """
    assert isinstance(filt_ord, int) and filt_ord > 0
    if filt_ord % 2 == 0:
        filt_ord += 1  # enforce odd kernel size
    Data = ts.Data.copy(deep=True)
    cols = [c for c in Data.columns if c != 'time'] if not columns else list(columns)
    for c in cols:
        y = Data[c].to_numpy(dtype=float)
        if np.all(np.isnan(y)):
            continue
        Data[c] = medfilt(y, kernel_size=filt_ord)
    return TimeSeries(Data=Data, Metadata=deepcopy(ts.Metadata), IsMissing=deepcopy(ts.IsMissing), DataAttributes=deepcopy(ts.DataAttributes), History=deepcopy(ts.History))


def derivative(ts: TimeSeries, columns: Optional[List[str]] = None) -> TimeSeries:
    """
    Compute first-order time derivative (per second) for specified columns.
    Places NaN at the first sample of each processed column.
    """
    tscale = _get_timescaler(ts)
    t = ts.Data['time'].to_numpy(dtype=float) / tscale
    Data = ts.Data.copy(deep=True)
    cols = [c for c in Data.columns if c != 'time'] if not columns else list(columns)
    for c in cols:
        y = Data[c].to_numpy(dtype=float)
        dy = np.empty_like(y, dtype=float)
        dy[0] = np.nan
        if len(y) > 1:
            dy[1:] = np.diff(y) / np.diff(t)
        Data[c] = dy

    IsMissing = deepcopy(ts.IsMissing)
    if isinstance(IsMissing, pd.DataFrame):
        for c in cols:
            if c in IsMissing.columns:
                IsMissing.loc[IsMissing.index[0], c] = True

    # Update DataAttributes units if present by appending '/s'
    DataAttributes = deepcopy(ts.DataAttributes)
    try:
        if isinstance(DataAttributes, pd.DataFrame):
            for c in cols:
                if c in DataAttributes.columns:
                    u = DataAttributes.at['Units', c]
                    if isinstance(u, str):
                        DataAttributes.at['Units', c] = u + '/s'
    except Exception:
        pass

    return TimeSeries(Data=Data, Metadata=deepcopy(ts.Metadata), IsMissing=IsMissing, DataAttributes=DataAttributes, History=deepcopy(ts.History))


def unwrap_angles(ts: TimeSeries, columns: Optional[List[str]] = None) -> TimeSeries:
    """
    Unwrap angles (in degrees) to remove discontinuities at ±180°.
    
    Robust to NaNs: temporarily ignores NaNs while unwrapping contiguous
    valid segments, then restores NaNs to their original positions.
    Uses numpy.unwrap after converting to radians, then converts back to degrees.
    If columns is None, processes all non-time columns that appear to be angles.
    
    Args:
        ts: TimeSeries with angle columns in degrees
        columns: List of column names to unwrap. If None, unwraps all non-time columns.
    
    Returns:
        New TimeSeries with unwrapped angle columns
    
    Example:
        gaze = process.unwrap_angles(gaze, columns=['azimuth', 'elevation'])
    """
    Data = ts.Data.copy(deep=True)
    cols = [c for c in Data.columns if c != 'time'] if not columns else list(columns)
    
    for c in cols:
        if c not in Data.columns:
            raise ValueError(f'Column {c} not found in TimeSeries.Data')

        # Get angle values in degrees
        angles_deg = Data[c].to_numpy(dtype=float)

        # Treat inf as NaN for robust handling
        angles_deg = np.where(np.isfinite(angles_deg), angles_deg, np.nan)

        # Mask of finite (valid) samples
        valid = np.isfinite(angles_deg)
        if valid.sum() < 2:
            # Nothing to unwrap (0/1 valid sample) – keep as-is
            continue

        # Unwrap only the valid contiguous segments
        out = angles_deg.copy()
        # Find contiguous runs of valid points
        # indices where a new segment starts
        runs = []
        if valid[0]:
            start = 0
        else:
            start = None
        for i in range(1, len(valid)):
            if valid[i] and (not valid[i-1]):
                start = i
            elif (not valid[i]) and valid[i-1] and start is not None:
                runs.append((start, i))
                start = None
        if start is not None and valid[-1]:
            runs.append((start, len(valid)))

        for a, b in runs:
            seg_deg = angles_deg[a:b]
            seg_rad = np.deg2rad(seg_deg)
            seg_unwrapped = np.unwrap(seg_rad)
            out[a:b] = np.rad2deg(seg_unwrapped)

        Data[c] = out
    
    return TimeSeries(Data=Data, Metadata=deepcopy(ts.Metadata), IsMissing=deepcopy(ts.IsMissing), 
                     DataAttributes=deepcopy(ts.DataAttributes), History=deepcopy(ts.History))


