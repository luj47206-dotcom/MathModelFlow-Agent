function decision = select_chart_family(profile, task)
% Rank chart families from declared evidence role and verified data structure.
role = get_text(task, 'evidence_role', 'overview');
structure = profile.inferred_structure;
candidates = struct('chart_family', {}, 'score', {}, 'reason', {});
switch role
    case 'validation'
        candidates = add(candidates, 'actual_vs_predicted', 90, 'Validation role requires observed-versus-estimated evidence.');
        candidates = add(candidates, 'residual_diagnostic', 80, 'Residual structure complements fit comparison.');
    case 'sensitivity'
        candidates = add(candidates, 'sensitivity_line', 90, 'Parameter changes require a response trace.');
        candidates = add(candidates, 'sensitivity_heatmap', 75, 'Use only when two scanned parameters form a complete grid.');
    case 'relationship'
        candidates = add(candidates, 'scatter_regression', 90, 'Relationship evidence needs paired x-y observations.');
        candidates = add(candidates, 'correlation_matrix', 65, 'Use for several commensurable numeric variables.');
    case 'comparison'
        if has_paired_design(task)
            candidates = add(candidates, 'paired_difference', 95, 'Declared paired design should retain matched observations.');
        else
            candidates = add(candidates, 'grouped_dot_interval', 90, 'Comparison should show observations or uncertainty when available.');
        end
        candidates = add(candidates, 'grouped_bar', 60, 'Use only for aggregate values or when raw observations are unavailable.');
    otherwise
        candidates = add(candidates, 'trend_or_ranked_comparison', 80, 'Overview should reveal the dominant pattern first.');
        candidates = add(candidates, 'composition', 55, 'Use only for a small, complete composition.');
end
if strcmp(structure, 'time_series')
    candidates = add(candidates, 'time_series_line', 92, 'Verified ordered field supports a trend view.');
elseif strcmp(structure, 'matrix') && any(strcmp(role, {'overview', 'relationship', 'sensitivity'}))
    candidates = add(candidates, 'heatmap', 82, 'Several numeric columns permit a matrix view after scale review.');
elseif strcmp(structure, 'spatial')
    candidates = add(candidates, 'spatial_map', 88, 'Spatial semantics justify a coordinate-based view.');
end
[~, order] = sort([candidates.score], 'descend');
candidates = candidates(order);
decision.task_id = get_text(task, 'task_id', 'unknown');
decision.evidence_role = role;
decision.inferred_structure = structure;
decision.selected = candidates(1);
decision.candidates = candidates;
decision.rejected = rejection_notes(profile, task);
decision.requires_review = ~isempty(profile.warnings);
decision.warnings = profile.warnings;
end

function candidates = add(candidates, family, score, reason)
candidates(end+1) = struct('chart_family', family, 'score', score, 'reason', reason); %#ok<AGROW>
end

function value = get_text(item, field, fallback)
if isfield(item, field) && ~isempty(item.(field))
    value = char(string(item.(field)));
else
    value = fallback;
end
end

function ok = has_paired_design(task)
ok = isfield(task, 'data_semantics') && isfield(task.data_semantics, 'comparison_design') ...
    && strcmp(char(task.data_semantics.comparison_design), 'paired');
end

function notes = rejection_notes(profile, task)
notes = strings(0, 1);
if ~has_paired_design(task)
    notes(end+1, 1) = "Reject paired links unless pairing is declared and an id field is present.";
end
if ~strcmp(profile.inferred_structure, 'spatial')
    notes(end+1, 1) = "Reject 3D or map views without declared spatial semantics.";
end
notes(end+1, 1) = "Reject pie charts when a ranked or grouped comparison preserves the evidence better.";
notes = cellstr(notes);
end
