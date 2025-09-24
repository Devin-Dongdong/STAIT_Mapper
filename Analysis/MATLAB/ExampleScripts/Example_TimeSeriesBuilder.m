%% Example_TimeSeriesBuilder.m
% In this example we first explain how to use the TimeSeriesBuilder to
% generate a new TimeSeries, then we show how TimeSeriesBuilder can be used
% to create a custom function that can be run on TimeSeries data using
% .pipe
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Add STAIT to path if not already on path
path_stait = 'C:\Users\mnonte\Documents\MATLAB\STAIT\';
addpath(genpath(path_stait))

%% Clean Up Workspace
close all
clear
clc

%% Set path to example data
path_head = 'C:\Users\mnonte\data\STAIT\example_data\Strike\level01\vr_head';

%% Changing data 


%% Creating New TimeSeries
% The TimeSeries class enforces several requirements on data format. This
% can make it difficult to build a TimeSeries object from scratch using the
% class constructor. To make the process of TimeSeries generation easier,
% STAIT uses the TimeSeriesBuilder class. This class checks data as it is
% added to ensure that when the TimeSeries constructor is called, valid
% data is passed. As a simple first example, we will copy an existing
% TimeSeries, remove the mean of each column of Ddata, and create a new
% TimeSeries using the mean-removed data.

% Load an existing TimeSeries
head = TimeSeries.read_stait(path_head);

% Create a copy of all TimeSeries Properties
Data = head.Data;
Metadata = head.Metadata;
IsAnomalous = head.IsAnomalous;
IsMissing = head.IsMissing;
DataAttributes = head.DataAttributes;
History = head.History;
ConstructorHandle = head.ConstructorHandle;

% Remove the mean from all data columns
Data{:,2:end} = bsxfun(@minus, Data{:,2:end}, mean(Data{:,2:end} ,1));

% Next we will build a new timeseries that contains the modified data. The
% first step in this process is to create a new TimeSeriesBuilder object:
ts_builder = TimeSeriesBuilder();

% TimeSeriesBuilder has methods to add all required components of a new
% TimeSeries object. These methods will check each component as it is added
% to ensure compliance with TimeSeries requirements:
ts_builder = ts_builder.add_Data(Data);
ts_builder = ts_builder.add_Metadata(Metadata);
ts_builder = ts_builder.add_IsAnomalous(IsAnomalous);
ts_builder = ts_builder.add_IsMissing(IsMissing);
ts_builder = ts_builder.add_DataAttributes(DataAttributes);
ts_builder = ts_builder.add_History(History);
ts_builder = ts_builder.add_ConstructorHandle(ConstructorHandle);

% Now that all the parts of a TimeSeries object have been added, we run the
% build method to create a new TimeSeries:
head_processed = ts_builder.build();

%% Copying Existing TimeSeries
% The above code takes several lines to perform a relatively simple
% processing step. Only the information in .Data was modified. To make
% TimeSeries creation easier when modifying an existing TimeSeries, the
% copy method can be used.

% Create a new TimeSeriesBuilder by copying the existing TimeSeries object:
ts_builder = TimeSeriesBuilder.copy(head);

% Create a copy of Data and modify it
Data = head.Data;
Data{:,2:end} = bsxfun(@minus, Data{:,2:end}, mean(Data{:,2:end} ,1));

% Add the modified Data to the builder
ts_builder = ts_builder.add_Data(Data);

% Build the new TimeSeries
head_processed = ts_builder.build();

%% Processing Data Using a Custom Function
% Now consider a case where you have a process that you would like to apply
% to several TimeSeries. Repeating the above code for each TimeSeries would
% be repetitive and if changes to the process are made later, edits would
% need to be made to every section where the original process was
% implemented. A simpler approach is to define a function that implements
% the process on the data and to apply it to the data using the .pipe
% method. In this example we will see how this can be used to apply the
% mean removal process from above to the original TimeSeries data and its
% derivative.

% Create a TimeSeries containing the derivative of the original TimeSeries
head_p = process.derivative(head);

% Apply the mean removal step to head and head_p using a function (see
% definition below
head_processed = head.pipe(@remove_col_mean);
head_p_processed = head_p.pipe(@remove_col_mean);

%% Functions
% MATLAB requires that functions defined within a script are placed at the
% end of the script

function ts_processed = remove_col_mean(ts)
    % Create a copy of Data and modify it
    Data = ts.Data;
    Data{:,2:end} = bsxfun(@minus, Data{:,2:end}, mean(Data{:,2:end} ,1));

    % Create a new TimeSeriesBuilder by copying the existing TimeSeries object:
    ts_builder = TimeSeriesBuilder.copy(ts);

    % Add the modified Data to the builder
    ts_builder = ts_builder.add_Data(Data);
    
    % Build the new TimeSeries
    ts_processed = ts_builder.build();

end

