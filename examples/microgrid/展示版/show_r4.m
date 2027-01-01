function show_r4(ids)
% Run from R4 with matlab -batch "addpath('plot','展示版'); show_r4"
assert(isfile('solve/plot_tasks_outcome.json'),'Run at R4 project root');
cfg=sci_plot_style();
cfg.figureSize.wide=[.1 .1 32/3 6]; % 独立展示版，论文画布保持不变
if ~isfolder('tmp/show_qa'),mkdir('tmp/show_qa');end
[T,D]=inspect_inputs();
for i=1:numel(T)
 T(i).output_dir=strrep(T(i).output_dir,'plot/outcome','展示版/图集');
 t=T(i); [kind,reason]=choice(t.chart_id);
 D(i).edition='展示版 16:9';
 D(i).algorithm_selection=D(i).selected;
 D(i).selected=struct('chart_family',kind,'reason',reason);
 D(i).rejected{end+1}=['不沿用小幅论文图的密集刻度。' reason];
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
 exhibit(f,id,x,cfg);
 dest=fullfile(t.output_dir,string(t.suggested_file));
 editable=replace(dest,'.png','.fig');
 drawnow;f.Visible='on';drawnow;savefig(f,editable);
 set(f,'PaperUnits','inches','PaperPosition',[0 0 32/3 6],'PaperSize',[32/3 6],'InvertHardcopy','off');
 print(f,char(dest),'-dpng','-r300');
 if isfield(t,'vector_export') && t.vector_export
  exportgraphics(f,replace(dest,'.png','.pdf'),'ContentType','vector','BackgroundColor','white');
 end
 close(f);
 test=validate_plot_output(dest,editable,t.width_hint);
 assert(test.png_readable && test.dpi_ok && test.width_ok && test.fig_openable,'Output validation failed for %s',id);
 g=openfig(editable,'new','invisible');assert(~isempty(findall(g,'Type','axes')));close(g);
 test.chart_id=id;test.font='Microsoft YaHei / Arial';assert(all(abs(test.pixel_size-[3200 1800])<=1));
 if ~isfolder('tmp'),mkdir('tmp');end
 write_plot_decisions(test,fullfile('tmp/show_qa',[id '_qa.json']));
end
if nargin && ~all(arrayfun(@(t) isfile(fullfile(t.output_dir,t.suggested_file)),T)),return;end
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
 case 'F1_1',type='step and area';r='以光伏面积衬托负载与购电时序，十分钟数据统一为电量。';
 case 'F1_2',type='linked storage tracks';r='(a) 正负方向对应充电与放电。(b) 储电量与日界状态共用同一时轴。';
 case 'F1_3',type='paired step difference';r='同一自然日对照开放前后的购电，色块展示两条轨迹的间距。';
 case 'F2_1',type='monthly stacked columns';r='334 天按月汇总，计划费与紧急费的合计是实付额。';
 case 'F2_2',type='event profile';r='筛查全部四个指定日，局部放大唯一发生补购的一晚，原日轨迹见论文版。';
 case 'F3_1',type='monthly incremental bars';r='同日分别算 B−D 和 C−D 再按月求和，负值保留方向。';
 case 'F3_2',type='highlighted quadrant';r='突出精度改善但费用增加的一组，按日配对，不作线性因果拟合。';
 case 'F4_1',type='strategy grid';r='按月显示四分支实付，另给出相对 A 的差额，分开金额和相对收益。';
 case 'F4_2',type='daily sign calendar';r='在日历上直接定位两价制收益异号的记录，零值单列。';
 case {'F2_3','F3_3','F4_3'},type='monthly paired range';r='逐日配对后按月汇总，线段显示整套方案的费用距离，保留日增费计数。';
 case {'F2_4','F3_4','F4_4'},type='saving calendar';r='同一分支旧版减新版，反向色块标识增费，保留全部日期及负荷标签。';
 if strcmp(id,'F4_4'),r='A 日前策略与 D 分批策略分别按月统计同日净节费及增费日，分支内计算。';end
 case 'FS_1',type='scenario matrix';r='同起点情景日均费率变化，分列净量及价格已知，不把压力测试连成连续曲线。';
 case 'FS_2',type='log tolerance distance';r='用对数距离表示母线误差与容差的数量级，零状态误差在统计栏单列。';
 case 'FS_3',type='signed response columns';r='五个离散偏移点分组，保留节费和增费方向，末态校正逐点复核。';
 case 'FS_4',type='paired effect matrix';r='(a) 相对 E0 的总费节省。(b) 相对 E0 的紧急费节省。仅取匹配窗口。';
 case 'FS_5',type='paired estimator plot';r='(a) 首格起点误差。(b) 首格未用量。两种同窗估计与正式选窗分列。';
 case 'FS_6',type='tail risk matrix';r='(a) 各自最高的 17 日。(b) 按 E2 的同一组日期。两侧分别列三条路径。';
 case 'FS_7',type='conditional contributions';r='条件节费按模块分列，交互与选窗单列。';
end
end
