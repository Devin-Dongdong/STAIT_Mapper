%% rewrap.m
% Low-level function to 're-wrap' data after unwrap has been applied.
% Accepts arrray of data and tolerance value for wrapping
%
% Developed by DCS Corp for DEVCOM Army Research Laboratory under contract 
% number W911QX21D0004
% Contributors: Mike Nonte

function omega = rewrap(omega, tol)
if nargin < 2
    tol = pi;
end

idx_high = find(omega > tol);
while ~isempty(idx_high)
    omega(idx_high) = omega(idx_high) - 2*tol;
    idx_high = find(omega > tol);
end

idx_low = find(omega < -tol);
while ~isempty(idx_low)
    omega(idx_low) = omega(idx_low) + 2*tol;
    idx_low = find(omega < -tol);
end
