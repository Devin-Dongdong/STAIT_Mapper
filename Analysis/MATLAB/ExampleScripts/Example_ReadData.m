%% Example_ReadData.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte 

%% Clear Workspace
close all
clear
clc

%% Set Paths
rootpath = 'C:\Users\DCS\OneDrive\Documents\MATLAB\STAIT\Analysis\MATLAB\';
fname_head = [rootpath, 'ExampleData\level01_headData'];
fname_gaze_main = [rootpath, 'ExampleData\level01_gazeData_comb'];
fname_gaze_right = [rootpath, 'ExampleData\level01_gazeData_right'];
fname_gaze_left = [rootpath, 'ExampleData\level01_gazeData_left'];
fname_controller_right = [rootpath, 'ExampleData\level01_controllerData_right'];
fname_controller_left = [rootpath, 'ExampleData\level01_controllerData_left'];

%% Add Class Definitions to the Path
%restoredefaultpath
%addpath([rootpath, 'ClassDefinitions'])

%% Load Data and Create Instances of TrackerData and GazeData
tic
head = TrackerData(fname_head);
gazeMain = GazeData(fname_gaze_main);
gazeRight = GazeData(fname_gaze_right);
gazeLeft = GazeData(fname_gaze_left);
controllerRight = TrackerData(fname_controller_right);
controllerLeft = TrackerData(fname_controller_left);
toc

%% Check Data Against Requirements
head.checkData
gazeMain.checkData
gazeRight.checkData
controllerRight.checkData
controllerLeft.checkData

%% Plot Data
head.plotLocation