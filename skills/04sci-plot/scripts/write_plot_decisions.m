function write_plot_decisions(decisions, outputPath)
% Write an auditable, UTF-8 plot decision report without changing manifests.
text = jsonencode(decisions, PrettyPrint=true);
fid = fopen(outputPath, 'w', 'n', 'UTF-8');
assert(fid ~= -1, 'Cannot create decision report: %s', outputPath);
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, '%s', text);
end
