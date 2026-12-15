function report = validate_plot_output(pngPath, figPath, widthHint)
% Check technical output readiness; visual-semantic review remains mandatory.
if nargin < 3 || isempty(widthHint)
    widthHint = 'wide';
end
info = imfinfo(pngPath);
targetWidths = struct('half', 3.4, 'wide', 5.4, 'full', 6.8);
if ~isfield(targetWidths, widthHint)
    widthHint = 'wide';
end
minimumPixels = round(targetWidths.(widthHint) * 300);
report.png_readable = info.Width > 0 && info.Height > 0;
if isfield(info, 'XResolution') && info.XResolution > 0
    resolution = info.XResolution;
    if isfield(info, 'ResolutionUnit') && strcmpi(char(info.ResolutionUnit), 'Meter')
        resolution = resolution / 39.37007874;
    end
    report.dpi_ok = resolution >= 299.5;
    report.physical_width_inches = info.Width / resolution;
    report.dpi = resolution;
else
    report.dpi_ok = false;
    report.physical_width_inches = 0;
end
report.width_ok = report.physical_width_inches >= 0.75 * targetWidths.(widthHint);
report.pixel_size = [info.Width, info.Height];
report.minimum_width_pixels = minimumPixels;
report.minimum_physical_width_inches = 0.75 * targetWidths.(widthHint);
report.fig_openable = false;
try
    f = openfig(figPath, 'invisible');
    report.fig_openable = isvalid(f);
    close(f);
catch exception
    report.fig_error = exception.message;
end
report.manual_checks = { ...
    'Inspect final-size preview for text overlap and clipping.', ...
    'Inspect grayscale preview for category separation.', ...
    'Confirm the chart supports the declared core_claim without causal overreach.'};
end
