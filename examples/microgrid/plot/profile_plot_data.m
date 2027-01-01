function profile = profile_plot_data(csvPath, dataSemantics)
% Profile CSV structure without assigning scientific meaning to column names.
if nargin < 2 || isempty(dataSemantics)
    dataSemantics = struct();
end
T = readtable(csvPath, 'Delimiter', ',', 'ReadVariableNames',true,'Encoding','UTF-8', 'VariableNamingRule', 'preserve', 'TextType', 'string');
names = string(T.Properties.VariableNames);
columns = repmat(struct('name', '', 'kind', '', 'missing_rate', 0, ...
    'unique_count', 0, 'monotonic', false), numel(names), 1);
numericNames = strings(0, 1);
for i = 1:numel(names)
    value = T.(names(i));
    columns(i).name = char(names(i));
    columns(i).missing_rate = sum(ismissing(value)) / max(height(T), 1);
    columns(i).unique_count = numel(unique(value(~ismissing(value))));
    columns(i).kind = class(value);
    if isnumeric(value) || islogical(value)
        finiteValue = value(isfinite(value));
        columns(i).monotonic = numel(finiteValue) > 1 && all(diff(finiteValue) >= 0);
        numericNames(end+1, 1) = names(i); %#ok<AGROW>
    end
end
profile.csv_file = char(csvPath);
profile.row_count = height(T);
profile.column_count = width(T);
profile.columns = columns;
profile.numeric_fields = cellstr(numericNames);
profile.matrix_candidate = numel(numericNames) >= 3;
profile.time_candidate = cellstr(names([columns.monotonic]));
lowerNames = lower(names);
uncertaintyMask = contains(lowerNames, "std") | contains(lowerNames, "se") ...
    | contains(lowerNames, "ci") | contains(lowerNames, "error") ...
    | contains(lowerNames, "upper") | contains(lowerNames, "lower");
profile.uncertainty_candidates = cellstr(names(uncertaintyMask));
profile.data_semantics = dataSemantics;
profile.inferred_structure = infer_structure(profile, dataSemantics);
profile.warnings = infer_warnings(profile, dataSemantics);
end

function structure = infer_structure(profile, semantic)
if isfield(semantic, 'structure') && ~isempty(semantic.structure)
    structure = char(semantic.structure);
elseif ~isempty(profile.time_candidate)
    structure = 'time_series';
elseif profile.matrix_candidate
    structure = 'matrix';
else
    structure = 'other';
end
end

function warnings = infer_warnings(profile, semantic)
warnings = strings(0, 1);
if profile.row_count == 0
    warnings(end+1, 1) = "CSV has no rows.";
end
if isfield(semantic, 'comparison_design') && strcmp(char(semantic.comparison_design), 'paired') ...
        && ~isfield(semantic, 'id_field')
    warnings(end+1, 1) = "Paired comparison has no id_field; do not draw paired links until pairing is verified.";
end
if isfield(semantic, 'x_field') && ~ismember(string(semantic.x_field), string({profile.columns.name}))
    warnings(end+1, 1) = "Declared x_field is absent from CSV.";
end
warnings = cellstr(warnings);
end
