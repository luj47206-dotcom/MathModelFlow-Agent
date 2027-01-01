function render_r4(ids)
% Run from R4 with matlab -batch "addpath('plot'); render_r4"
assert(isfile('solve/plot_tasks_outcome.json'),'Run at R4 project root');
cfg=sci_plot_style();
[T,D]=inspect_inputs();
for i=1:numel(T)
 t=T(i); [kind,reason]=choice(t.chart_id);
 D(i).algorithm_selection=D(i).selected;
 D(i).selected=struct('chart_family',kind,'reason',reason);
 D(i).rejected{end+1}=['不采用仅列汇总的图形或无依据的拟合。' reason];
 if strcmp(t.chart_id,'FS_6')
  D(i).import_note='日期清单内含竖线，已按原文件显式用逗号分隔，核对 48 行 16 列。';
  assert(D(i).profile.column_count==16 && D(i).profile.row_count==48);
 end
 [~,fn,ex]=fileparts(t.data_file);
 assert(strcmp(t.suggested_file,[t.chart_id '_' t.naming.file_slug '.png']));
 C(i)=struct('chart_id',t.chart_id,'file',t.suggested_file,'type',kind,...
 'caption',t.naming.caption,'argument_role',t.argument_role,'core_claim',t.core_claim,...
 'evidence_role',t.evidence_role,'data_source',[fn ex],'width_hint',t.width_hint,'naming',t.naming);
end
dirs=unique(string({T.output_dir}));
for out=dirs
 if ~isfolder(out),mkdir(out);end
 m=strcmp({T.output_dir},out);
 write_plot_decisions(D(m),fullfile(out,'plot_decisions.json'));
end
for i=1:numel(T)
 t=T(i); id=t.chart_id;
 if nargin && ~ismember(string(id),string(ids)),continue;end
 fprintf('Drawing %s\n',id);
 x=readtable(t.data_file,'Delimiter',',','ReadVariableNames',true,'Encoding','UTF-8','VariableNamingRule','preserve','TextType','string');
 assert(height(x)==D(i).profile.row_count);
 f=figure('Color','white','Units','inches','Position',cfg.figureSize.(t.width_hint),'Visible','off','Name',id,'NumberTitle','off');
 draw_result(f,id,x,cfg);
 dest=fullfile(t.output_dir,string(t.suggested_file));
 editable=replace(dest,'.png','.fig');
 drawnow;f.Visible='on';drawnow;savefig(f,editable);
 exportgraphics(f,dest,'BackgroundColor','white','Resolution',cfg.dpi);
 if isfield(t,'vector_export') && t.vector_export
  exportgraphics(f,replace(dest,'.png','.pdf'),'ContentType','vector','BackgroundColor','white');
 end
 close(f);
 test=validate_plot_output(dest,editable,t.width_hint);
 assert(test.png_readable && test.dpi_ok && test.width_ok && test.fig_openable,'Output validation failed for %s',id);
 g=openfig(editable,'new','invisible');assert(~isempty(findall(g,'Type','axes')));close(g);
 test.chart_id=id;test.font=cfg.fontName;
 if ~isfolder('tmp'),mkdir('tmp');end
 write_plot_decisions(test,fullfile('tmp',[id '_qa.json']));
end
for out=dirs
 m=strcmp({T.output_dir},out);q=T(find(m,1)).problem;
 if startsWith(q,'Q'),q=str2double(q(2:end));end
 manifest=struct('schema_version','1.1','question',q,'mode','outcome',...
 'generated_at',char(datetime('now','Format',"yyyy-MM-dd'T'HH:mm:ss")),'charts',C(m),'tables',[]);
 for a=C(m), assert(isfile(fullfile(out,a.file))); end
 write_plot_decisions(manifest,fullfile(out,'charts_manifest.json'));
end
end

function [type,r]=choice(id)
switch id
 case 'F1_1',type='step with area';r='同格折算电量后，光伏填色，负载与外购量用阶梯线区分。';
 case 'F1_2',type='signed bars and state';r='(a) 充放电流量的时段与方向。(b) 储能状态是否回到午夜初值。';
 case 'F1_3',type='paired step';r='两条同格阶梯保留时段，标明全日配对费用差。';
 case 'F2_1',type='stacked area';r='分项完整可加，以两层面积上沿表示实付总额，保留逐日尖峰。';
 case 'F2_2',type='segmented time series';r='(a) 四个指定日的十分钟净需求偏差和发生补购的日期。(b) 九月补购集中在哪些时点、数量多大。';
 case 'F4_2',type='paired quadrant scatter';r='累计曲线掩盖同日符号反转，改用同一天的两个价制节费坐标，对照零线。';
 case 'F3_1',type='monthly paired columns';r='逐日配对再分月汇总，保留新增信息贡献为负的月份。';
 case 'F3_2',type='quadrant scatter';r='同日计算误差与费用的两个差值，标识误差降而费升的观测。';
 case 'F4_1',type='monthly grouped points';r='同一月内比较四分支总账，错位显示接近的月费。';
 case {'F2_3','F3_3','F4_3'},type='paired monthly daily means';r='先配对 334 天再按月计算日均实付，连接同月日均费用，保留日级例外计数在出图报告。';
 case {'F2_4','F3_4'},type='paired daily calendar';r='同一分支每日旧版减新版，斜线为增费，圆点为低负荷日。';
 case 'F4_4',type='paired daily differences';r='同分支先作旧减新，点形区分高低负荷，保留零线以下的增费日。';
 if strcmp(id,'F4_4'),r=[r '(a) 无预报 A 的日差。(b) 滚动更新 D 的日差。'];end
 case 'FS_1',type='signed dot matrix';r='类别无连续关系，分支与情景交叉，显示指定日变化率算术平均，完美信息隔开。';
 case 'FS_2',type='log residual';r='(a) 母线绝对残差与容差的数量级。(b) 状态残差含零，使用线性坐标。';
 case 'FS_3',type='discrete response columns';r='实付与校正结果逐点核对，偏移量只取五个回放情景，避免插值暗示阈值。';
 case 'FS_4',type='paired value matrix';r='同窗年度总费和紧急费分上下行，组合点重叠，改用数值矩阵。无效组合留空。';
 case 'FS_5',type='grouped dots';r='(a) 起点估计绝对误差均值。(b) 首格未用量均值。各分支排除初始化日。';
 case 'FS_6',type='grouped dots';r='(a) 各策略自己的最高费用日。(b) E2 同一组日期的费用。';
 case 'FS_7',type='signed matrix';r='按条件对照逐项展示节费，交互和重选窗口独立列示，未生效项留空。';
end
end
