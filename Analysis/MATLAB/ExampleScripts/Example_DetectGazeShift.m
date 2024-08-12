%% Example_DetectGazeShift.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract
% number W911QX21D0004
% Contributors: Mike Nonte 

%% Clear Workspace
close all
clear
clc

%% Set Paths
rootpath = 'C:\Users\mnonte\Documents\MATLAB\tools\STAIT\';
fname_gaze = [rootpath, 'ExampleData\level01_gazeData_main'];

%% Add STAIT Toolbox to the Path
restoredefaultpath
addpath(genpath(rootpath))

%% Load Data and Create Instances of HeadData and GazeData
tic
gazeData = GazeData(fname_gaze);
toc

%% Check Data Against Requirements
gazeData.checkData

%% Detect Gaze Events
gaze_shift_event = gazeData.detectGazeShifts;

%%
time = double(gazeData.data.time)/1e3;
gazeUV = [gazeData.data.direction_x, ...
          gazeData.data.direction_y, ...
          gazeData.data.direction_z];
gazeVel = [zeros(1,3); diff(gazeUV)./diff(time)];

M = NaN(size(gazeVel,1),1);

for i = 1:length(M)
    M(i) = norm(gazeVel(i,:));
end

figure
plot(time, M, 'k')
hold on
xline(gazeData.event.StartTime, 'g--')
xline(gazeData.event.StopTime, 'r--')
xlim([0 30])
