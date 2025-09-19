%% Example_ReadData.m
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
path_controller_right = 'C:\Users\mnonte\data\STAIT\example_data\Strike\level01\vr_controller_right';
path_gaze = 'C:\Users\mnonte\data\STAIT\example_data\Strike\level01\vr_gaze_main';

%% Loading TimeSeries Data
% Any STAIT Level01 Timeseries file can be loaded as a TimeSeries object.
% The file_name argument takes a path to a parquet and json file containing
% the STAIT data and metadata, respectively. Both of these files should
% have an identical name other than the file extension.
head = TimeSeries.read_stait(path_head);

%% Loading Tracker Data
% Data that represent 6DoF (position and orientation) tracking of an agent
% or object can be loaded as a TrackerSeries object. TrackerSeries is a
% subclass of TimeSeries and inherits its properties. TrackerSeries adds
% additional methods related to the analysis of position and orientation
% tracking data. Here tracking data from a VR headset and VR controller are
% loaded as TrackerSeries. Each dataset is loaded as an instance of the
% TrackerSeries Class. This means they have the same structure and have
% access to the same methods, but they are seperate from one another.
head = TrackerSeries.read_stait(path_head);
controller_right = TrackerSeries.read_stait(path_controller_right);

% Running .check_standard on TrackerSeries will ensure that the data 
% contain all required data streams in the TrackerSeries STAIT Level01 
% definition. This is an example of running a Class Method. Class methods 
% allow you to run predefined processes on the data. This can include 
% checking data attributes and modifying the shape of the data. Please 
% refer to the STAIT Wiki for a list of all available methods and how to 
% use them.
head.check_standard();

%% Loading Gaze Data
% Data that represent agent gaze can be loaded as a GazeOriginSeries object.
% GazeOriginSeries is a subclass of TimeSeries and inherits its properties.
% GazeOriginSeries adds additional methods related to the analysis of gaze. Here
% the combined gaze data from a VR headset are loaded as GazeOriginSeries.
gaze = GazeOriginSeries.read_stait(path_gaze);

% GazeOriginSeries also has a .check_data method:
gaze.check_standard();


