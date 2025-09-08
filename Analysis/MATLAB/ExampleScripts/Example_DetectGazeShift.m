%% Example_DetectGazeShift.m
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract number W911QX21D0004
% Contributors: Mike Nonte

%% Add STAIT to Path
stait_path = 'C:\Users\mnonte\Documents\MATLAB\STAIT\';
addpath(genpath(stait_path))

%% Clear Workspace
close all
clear
clc

%% Set Paths
path_level01 = '';
fname_gaze =  fullfile(path_level01, 'gazeData_main');

%% Load Data
gaze = GazeOriginSeries.read_stait(fname_gaze);

%% Check Data Against Requirements
gaze.check_data()

%% Detect Gaze Events
gaze_shift_event = gaze.detect_gaze_shifts;

%% Visualize
col_names = gaze.Data.Properties.VariableNames;
col_keep = {'time', 'direction_x', 'direction_y', 'direction_z'};
col_drop = col_names(~ismember(col_names, col_keep));

gaze_vel = gaze.drop(col_drop) ...
                   .resample(200) ...
                   .derivative();

time = double(gaze_vel.Data.time)/gaze_vel.Metadata.SampleRate;
M = direction_magnitude(gaze_vel);

figure
plot(time, M, 'k')
hold on
xline(gaze_shift_event.start_time, 'g--')
xline(gaze_shift_event.stop_time, 'r--')
xlim([0 30])
xlabel('Time (sec)')
ylabel('Velocity (norm)')

%% Custom processing functions
function M = direction_magnitude(ts)
    gaze_unit_vector = [ts.Data.direction_x, ...
          ts.Data.direction_y, ...
          ts.Data.direction_z];

    M = NaN(size(gaze_unit_vector,1),1);
    
    for i = 1:length(M)
        M(i) = norm(gaze_unit_vector(i,:));
    end
end