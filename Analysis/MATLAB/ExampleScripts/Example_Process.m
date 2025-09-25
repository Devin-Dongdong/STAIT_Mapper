%% Example_Process.m
% In this set of examples, we will demonstrate how to use functions in the
% Process namespace. These functions provide the ability to apply common
% signal processing algorithms to the data contained in a TimeSeries
% object. These methods are designed to automatically handle common issues
% in the processing of XR data, such as changes in data manifold
% (linear/circular/spherical). Additionally, these methods will
% automatically update Metadata and DataAttributes describing the data,
% which improves data interpretability.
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

%% Understanding Namespaces
% MATLAB has many useful built-in functions for processing data that are
% represented in MATLAB's builtin types. When developing new functions,
% problems can arise when new functions have a name that shadows that of an
% existing function. In such cases, when a function is called, MATLAB will
% default to using the most recently added version of a function. For
% example, MATLAB has a function named 'pca'. If a toolbox has its own
% function named 'pca' and this toolbox is added to the MATLAB path, future
% calls to 'pca' will only use the implementation from the toolbox. If
% other parts of a script rely on the MATLAB implementation of 'pca',
% unexpected errors may arrise. 
% One method to avoid function shadowing is to use namespaces. Namespaces
% organize functions into a set that can only be accessed when that set is
% referenced or added to the global namespace. That means that a new
% function in a toolbox can have the same name as a function implemented
% elsewhere (builtin MATLAB function or a function in another toolbox), but
% shadowing does not occur as the function can only be accessed by
% explicitly referencing the namespace in which it is contained. Here is an
% example of how we can call a resampling function from the process
% namespace:

% Load an example dataset for testing:
head = TrackerSeries.read_stait(path_head);

% To resample the data using the 'resample' function in the 'process'
% namespace, we use a dot-indexing format. First we use the name of the
% namespace, in this case, 'processing'. This namespace is added to the
% path with the rest of the STAIT toolbox, but the functions contained
% within the namespace are not directly added. To access these functions,
% it is necessary to first reference the namespace ('process') and then the
% function within that namespace that we want to use ('reference')
% After the dot, we use the name of the function within process to call 
% that function. 
head_resampled = process.resample(head, 200);

% All functions within process follow a pattern where the function receives
% a TimeSeries object (and sometimes other arguments) and returns a new
% TimeSeries object. 

% Notice that we can now still use the existing MATLAB function 'resample':
y = resample(randn(1e3,1), 1, 10);

%% Things to Avoid
% MATLAB namespaces allow for import statements similar to Python. We
% strongly discourage using this capability as it can introduce shadowing
% of function names. For example, the following statement imports all
% functions in the process namespace:
import process.*

% We can now directly call the resample function within the process
% namespace:
head_resampled = resample(head, 200);

% While this seems advantageous at first, notice that now the builtin
% MATLAB function 'resample' cannot be used:
try
    y = resample(randn(1e3,1), 1, 10);
catch
    warning('Error during call to resample')
end

% Namespace imports are local to the context in which they are called -
% that means that an import does not add the functions within a namespace
% to the global namespace. Managing contexts in which a function is defined
% as its built-in version and contexts in which the imported function is
% used can be complicated and lead to errors. For this reason we strongly
% discourage the use of import statements when using STAIT namespaces and
% instead recommend calling STAIT functions using the full
% namespace.function convention.

clear process

%% Making Code More Compact with .pipe
% STAIT TimeSeries have a .pipe method similar to that implemented in the
% pandas Python library. The pipe method allows a user to chain together
% several processing steps rathers than performing each step on a separate
% line. Here is an example:

% Approach 1: Perform each step on a new line
head = TrackerSeries.read_stait(path_head);
head_resampled = process.resample(head,200);
head_w_eul = process.add_euler(head_resampled, 'XYZ');
head_w_eul_p = process.derivative(head_w_eul);

% Approach 2: 'Nest' processing steps:
head = process.derivative(process.add_euler(process.resample(TrackerSeries.read_stait(path_head), 200), 'XYZ'));

% Approach 3: Chain processing steps using .pipe
head = TrackerSeries.read_stait(path_head) ...
                    .pipe(@process.resample, 200) ...
                    .pipe(@process.add_euler, 'XYZ') ...
                    .pipe(@process.derivative);

% In cases where additional analyses are to be performed on the
% intermediate steps of a set of processes, Approach 1 can be beneficial.
% For example, you could visually compare a signal before an after each
% step of the set of processes. In cases where this is not necessary,
% Approach 1 adds several variables to the workspace that are never used
% again. This can quickly cause issues with memory.
% Approach 2 solves the memory issue, but relies on a complex nesting
% pattern that is not easily readible and could easily produce an error in
% argument order. 
% Approach 3 demonstrates how .pipe can be used to create compact, readible
% code without generating unnecessary intermediate sets of data. 

% The argument order for .pipe is to first provide a function handle to the
% function that is to be applied. This should be a reference to a function
% that receives a TimeSeries object as input and that returns a TimeSeries
% object as output. After this, provide the arguments for that function.
% The .pipe method is especially useful when prototyping a new TimeSeries
% processing function.

%% Specifying which Columns to Process
% Nearly all functions in the process namespace will accept an argument
% pair of 'ColumnsToProcess', cell_array where the cell array contains the
% names of the columns to process. Processes that modify the number of
% samples in a dataset (ex: resample) do not support this argument, as
% changing the length of some, but not all, columns of a TimeSeries is not
% possible. 

% If the 'ColumnsToProcess' argument is not used, all columns (except time)
% of .Data will be processed

% Load head tracking data
head = TrackerSeries.read_stait(path_head);

% Smooth the location columns only:
head_smooth_loc = process.median_filt(head, 5001, 'ColumnsToProcess', ...
    {'location_x', 'location_y', 'location_z'});

% Plot the original and processed location_x and forward_x columns to show
% that only the location columns were processed:
figure
tiledlayout(2,1,'tilespacing', 'tight')
nexttile
plot(head.Data.time, head.Data.location_x, 'k')
hold on
plot(head_smooth_loc.Data.time, head_smooth_loc.Data.location_x, 'r--')
hold off
grid on

nexttile
plot(head.Data.time, head.Data.forward_x, 'k')
hold on
plot(head_smooth_loc.Data.time, head_smooth_loc.Data.forward_x, 'r--')
hold off
grid on


