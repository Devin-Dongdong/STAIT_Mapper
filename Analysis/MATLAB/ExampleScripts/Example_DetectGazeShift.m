%% Example_DetectGazeShift.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte 

%% Clear Workspace
close all
clear
clc

%% Set Paths
% Note: assume all STAIT\Analysis\MATLAB\. folders, including ClassDefinitions and ExampleData are in PATH
%rootpath = 'C:\Users\mnonte\Documents\MATLAB\tools\STAIT\';
fname_gaze = 'level01_gazeData_comb';

%% Load Data and Create Instances of HeadData and GazeData
tic
gazeData = GazeData(fname_gaze);
toc

%% Check Data Against Requirements
gazeData.checkData

%% Detect Gaze Events
gaze_shift_event = gazeData.detectGazeShifts;

%% Visualize
time = double(gazeData.Data.time)/1e3;
gazeUV = [gazeData.Data.direction_x, ...
          gazeData.Data.direction_y, ...
          gazeData.Data.direction_z];
gazeVel = [zeros(1,3); diff(gazeUV)./diff(time)];

M = NaN(size(gazeVel,1),1);

for i = 1:length(M)
    M(i) = norm(gazeVel(i,:));
end

figure
plot(time, M, 'k')
hold on
xline(gazeData.Event.StartTime, 'g--')
xline(gazeData.Event.StopTime, 'r--')
xlim([0 30])
xlabel('Time (sec)')
ylabel('Velocity (norm)')
