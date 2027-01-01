function [tasks,D]=inspect_inputs()
if ~isfolder('tmp'),mkdir('tmp');end
file='support/replay/plot_tasks_outcome.json';
assert(isfile(file),'Run python restore_plot_inputs.py after reproduce.py --all');
src=jsondecode(fileread(file));
tasks=src.tasks;
if iscell(tasks), tasks=vertcat(tasks{:}); end
for i=1:length(tasks)
 t=tasks(i); p=profile_plot_data(t.data_file,t.data_semantics);
 d=select_chart_family(p,t);
 d.profile=p; d.chart_id=t.chart_id; d.core_claim=t.core_claim; d.caption=t.naming.caption;
 d.downgrade='无';d.manual_check='需检查单栏、灰度、量纲和配对口径';
 if ~all(ismember(string(t.required_columns),string({p.columns.name})))
    d.warnings{end+1}='字段不一致';d.requires_review=true;
 end
 D(i)=d; %#ok<AGROW>
 fprintf('%s  %d records, %d warnings\n',t.chart_id,p.row_count,numel(d.warnings));
end
if any([D.requires_review])
 write_plot_decisions(D,'tmp/plot_warnings.json');error('数据语义待复核');
end
end
