%% Example_ReadData.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Clear Workspace
close all
clear
clc

%% Set Paths
% Set path the STAIT Analysis
path_stait = '';

% Add STAIT Analysis and its subfolders to the MATLAB path. This will allow
% MATLAB to use all STAIT Analysis code.
addpath(genpath(path_stait))

path_level01 = '';

fname_head = fullfile(path_level01, 'headData');
fname_gaze_main =  fullfile(path_level01, 'gazeData_main');
fname_controller_right = fullfile(path_level01, 'controllerData_right');

%% Loading TimeSeries Data
% Any STAIT Level01 Timeseries file can be loaded as a TimeSeries object.
% The file_name argument takes a path to a parquet and json file containing
% the STAIT data and metadata, respectively. Both of these files should
% have an identical name other than the file extension.
head = TimeSeries.read_stait(fname_head);

%% Loading Tracker Data
% Data that represent 6DoF (position and orientation) tracking of an agent
% or object can be loaded as a TrackerSeries object. TrackerSeries is a
% subclass of TimeSeries and inherits its properties. TrackerSeries adds
% additional methods related to the analysis of position and orientation
% tracking data. Here tracking data from a VR headset and VR controller are
% loaded as TrackerSeries. Each dataset is loaded as an instance of the
% TrackerSeries Class. This means they have the same structure and have
% access to the same methods, but they are seperate from one another.
head = TrackerSeries.read_stait(fname_head);
controllerRight = TrackerSeries.read_stait(fname_controller_right);

% Running .check_data on TrackerSeries will ensure that the data contain all
% required data streams in the TrackerSeries STAIT Level01 definition. This
% is an example of running a Class Method. Class methods allow you to run
% predefined processes on the data. This can include checking data
% attributes, processing data and creating a new copy, and modifying the
% size of the data (ex: removing unwanted segments of time). Please refer
% to the STAIT Wiki for a list of all available methods and how to use
% them.
head.check_data;

%% Loading Gaze Data
% Data that represent agent gaze can be loaded as a GazeOriginSeries object.
% GazeOriginSeries is a subclass of TimeSeries and inherits its properties.
% GazeOriginSeries adds additional methods related to the analysis of gaze. Here
% the combined gaze data from a VR headset are loaded as GazeOriginSeries.
gaze = GazeOriginSeries.read_stait(fname_gaze_main);

% GazeOriginSeries also has a .check_data method:
gaze.check_data;


