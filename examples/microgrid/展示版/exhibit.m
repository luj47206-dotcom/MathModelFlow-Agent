function exhibit(f,id,T,cfg)
% 1000 by 562.5 vector layout, logical coordinates in a 16:9 figure.
c=palette();a=board(f);assert(cfg.dpi==300);
if id(2)=='S',tests(a,c,id,T);return;end
if id(2)=='1'
 [~,ix]=sort(mod(T.slot,144));T=T(ix,:);assert(isequal(T.slot,[144;(1:143)']));
 x=linspace(99,954,145);stepx=reshape([x(1:end-1);x(2:end)],[],1);dup=@(v)repelem(v,2);
elseif id(4)=='3'
 q=str2double(id(2));from="B";to="D";if q==2,from="A";to="A";end
 T=T(T.question==q & T.base_policy==from & T.main_policy==to,:);
end
if id(2)~='1' && ~strcmp(id,'F2_2') && id(4)~='4'
 T=sortrows(T,'plan_date');assert(height(T)==334 && numel(unique(T.plan_date))==334);
end
switch id
 case 'F1_1'
  v=[T.load_kw/6 T.pv_kw/6 T.plan_kwh];
  head(a,c,["外购电量 / MWh","负载耗电 / MWh","光伏发电 / MWh"],compose('%.2f',sum(v(:,[3 1 2]))/1000));
  tx(a,42,158,'每十分钟电量 / kWh',c.ink,'left',16,1);
  key(a,594,158,c.warm,"光伏");key(a,720,158,c.ink,"负载",'--');key(a,846,158,c.b,"外购",'-');
  Y=scale(a,c,0,1500,0:300:1500);
  shaded(a,stepx,Y(dup(v(:,2))),496+0*stepx,c.warm);
  rule(a,stepx,Y(dup(v(:,1))),c.ink,2.3,'--');rule(a,stepx,Y(dup(v(:,3))),c.b,2.4);hoursx(a,c);
 case 'F1_2'
  v=T.charge_kwh-T.discharge_kwh;w=[T.soc_in_kwh(1);T.soc_out_kwh]/1000;
  assert(abs(w(1)-w(end))<1e-7 && max(abs(T.soc_in_kwh/1000-w(1:end-1)))<1e-7);
  head(a,c,["午夜首尾电量 / MWh","充入电量 / MWh","放出电量 / MWh"],compose('%.2f',[w(end) sum(T.charge_kwh)/1000 sum(T.discharge_kwh)/1000]));
  tx(a,42,158,'(a)  每十分钟充放电量 / kWh',c.ink,'left',16,1);
  key(a,675,158,c.b,'充电');key(a,829,158,c.ink,'放电');
  Y=scale(a,c,-900,900,[-800 0 800],[193 307 99 954]);
  for j=1:144
   col=c.b;if v(j)<0,col=c.ink;end
   rect(a,x(j),Y(0),5.95,Y(v(j))-Y(0),col);
  end
  tx(a,42,346,'(b)  储电量 / MWh',c.ink,'left',16,1);
  Y=scale(a,c,0,12,[1.2 6 10.8],[370 498 99 954]);
  shaded(a,x,Y(w),Y(0)+zeros(size(w)),c.sky);rule(a,[99 954],[1 1]*Y(6),c.base,1.1,'--');
  rule(a,x,Y(w),c.b,2.7);dot(a,x([1 end]),Y(w([1 end])),c.b,10,'o');hoursx(a,c);
 case 'F1_3'
  cost=sum(T.total_yuan);save=sum(T.saving_yuan);
  head(a,c,["日费用降幅","开放前 / 元","开放后 / 元"],[compose('%.2f%%',100*save/(cost+save)),compose('%.2f',[cost+save cost])]);
  tx(a,42,158,'每十分钟购电量 / kWh',c.ink,'left',16,1);
  key(a,516,158,c.sky,"差额");key(a,658,158,c.gray,"开放前",'--');key(a,826,158,c.b,"开放后",'-');
  Y=scale(a,c,0,1500,0:300:1500);
  u=Y(dup(T.baseline_kwh));v=Y(dup(T.plan_kwh));shaded(a,stepx,u,v,c.sky);
  rule(a,stepx,u,c.gray,2.1,'--');rule(a,stepx,v,c.b,2.4);hoursx(a,c);
 case 'F2_1'
  p=monthly(T,T.plan_yuan)/1e4;e=monthly(T,T.emergency_yuan)/1e4;v=p+e;
  assert(max(abs(v-monthly(T,T.total_yuan)/1e4))<1e-7);
  head(a,c,["实付总额 / 万元","计划费用 / 万元","紧急费用 / 万元"],compose('%.2f',[sum(v) sum(p) sum(e)]));
  tx(a,42,158,'月度购电费用 / 万元',c.ink,'left',16,1);key(a,661,158,c.b,'计划费');key(a,819,158,c.red,'紧急费');
  Y=scale(a,c,0,200,0:50:200);x=monthx(a,c);
  for j=1:11
   rect(a,x(j)-23,Y(p(j)),46,496-Y(p(j)),c.b);rect(a,x(j)-23,Y(v(j)),46,Y(p(j))-Y(v(j)),c.red);
   tx(a,x(j),Y(v(j))-17,sprintf('%.1f',v(j)),c.ink,'center',14,1);
  end
 case 'F2_2'
  d=datetime(T.plan_date);ds=datetime(2025,[3 6 9 12],[20 21 23 21]);m=ismember(d,ds);assert(nnz(m)==576);
  W=T(d==ds(3) & T.slot>=121 & T.slot<=129,:);e=W.emergency_kwh;v=(W.load_kw-W.pv_kw)/6-W.net_hat_kwh;
  assert(abs(sum(e)-sum(T.emergency_kwh(m)))<1e-6 && height(W)==9);
  head(a,c,["四个指定日补购 / kWh","单格峰值 / kWh","峰值时刻"],[compose('%.2f',[sum(e) max(e)]),string(datetime(W.start(e==max(e))),'HH:mm')]);
  tx(a,42,158,'9 月 23 日晚间 / kWh',c.ink,'left',16,1);
  key(a,535,158,c.b,"净需求实际减预测",'-');key(a,817,158,c.red,"补购量");
  Y=scale(a,c,-60,245,[-50 0 50 100 150 200]);x=linspace(136,910,9);
  for j=1:9
   tx(a,x(j),531,string(datetime(W.start(j)),'HH:mm'),c.gray);
   if e(j)>1e-6
    rect(a,x(j)-22,Y(e(j)),44,Y(0)-Y(e(j)),c.red);
    tx(a,x(j),min(Y(e(j))-19,Y(v(j))-24),sprintf('%.1f',e(j)),c.red,'center',14,1);
   end
  end
  rule(a,x,Y(v),c.b,2.5);dot(a,x,Y(v),c.b,9,'o');
 case 'F3_1'
  v=monthly(T,T.BD_total_yuan)/1e4;w=monthly(T,T.CD_total_yuan)/1e4;
  head(a,c,["整体节费 B−D / 万元","重算节费 B−C / 万元","预报节费 C−D / 万元"],compose('%.2f',[sum(v) sum(v-w) sum(w)]));
  tx(a,42,158,'月度节费 / 万元',c.ink,'left',16,1);key(a,454,158,c.b,'整体  B−D');key(a,640,158,c.green,'新增  C−D');key(a,835,158,c.red,'增费');
  Y=scale(a,c,-.65,5.5,0:5);x=monthx(a,c);
  for i=1:11
   rect(a,x(i)-25,Y(v(i)),24,Y(0)-Y(v(i)),c.b);col=c.green;if w(i)<0,col=c.red;end
   rect(a,x(i)+3,Y(w(i)),22,Y(0)-Y(w(i)),col);
   tx(a,x(i)-12,Y(v(i))-18,sprintf('%.2f',v(i)),c.ink);
  end
 case 'F3_2'
  u=T.C_mae_pv_kw-T.D_mae_pv_kw;v=T.CD_total_yuan;bad=u>0&v<0;
  head(a,c,["误差改善但增费 / 日","预报误差改善 / 日","全部配对 / 日"],string([nnz(bad) nnz(u>0) height(T)]));
  tx(a,42,158,'日节费  C−D / 元',c.ink,'left',16,1);key(a,536,158,c.red,'误差改善但增费','^');key(a,812,158,c.b,'其他日期','o');
  Y=scale(a,c,-2500,2200,-2000:1000:2000,[202 463 112 950]);X=@(v)112+(v+50)*838/300;
  rect(a,X(0),Y(0),950-X(0),Y(-2500)-Y(0),'#FFF1ED');
  rule(a,[X(0) X(0)],[202 463],c.base,1,'--');rule(a,[112 950],[1 1]*Y(0),c.gray,.85);
  for v0=-50:50:250,tx(a,X(v0),488,string(v0),c.gray);end
  dot(a,X(u(~bad)),Y(v(~bad)),c.b,6,'o');dot(a,X(u(bad)),Y(v(bad)),c.red,7,'^');
  tx(a,528,532,'光伏平均绝对误差改善  C−D / kW',c.ink,'center',15);
 case 'F4_1'
  v=zeros(4,11);pol='ABCD';for j=1:4,v(j,:)=monthly(T,T.([pol(j) '_total_yuan']))'/1e4;end
  head(a,c,["D 较 A 节省 / 万元","A 日前实付 / 万元","D 滚动实付 / 万元"],compose('%.2f',[sum(v(1,:)-v(4,:)) sum(v(1,:)) sum(v(4,:))]));
  tx(a,42,158,'月度实付 / 万元',c.ink,'left',16,1);tx(a,955,158,'A  无预报      B  零点      C  重算      D  更新',c.gray,'right');
  x=monthx(a,c);
  for j=1:4
   y=224+(j-1)*57;tx(a,69,y,pol(j),c.ink,'center',16,1);
   for i=1:11
    tint=(v(j,i)-75)/130;
    cellval(a,c,x(i),y,75,53,v(j,i),tint,'%.1f',0);
   end
  end
  tx(a,53,471,'A−D',c.green,'center',14,1);
  for i=1:11,tx(a,x(i),471,sprintf('%.1f',v(1,i)-v(4,i)),c.green,'center',14,1);end
  rule(a,[44 957],[436 436],c.grid,1);
 case {'F2_3','F3_3','F4_3'}
  v=monthly(T,T.baseline_yuan)/1e4;w=monthly(T,T.main_yuan)/1e4;
  head(a,c,["整套方案费用降幅","基线 "+from+" / 万元","主方案 "+to+" / 万元"],[compose('%.2f%%',100*(1-sum(w)/sum(v))),compose('%.2f',[sum(v) sum(w)])]);
  tx(a,42,158,'月度实付 / 万元',c.ink,'left',16,1);key(a,516,158,c.base,"基线 "+from,'s');key(a,671,158,c.b,"主方案 "+to,'o');tx(a,954,158,'月降幅',c.green,'right',14,1);
  X=@(z)170+(z-min(w))*570/(max(v)-min(w));
  for j=1:11
   y=205+(j-1)*32;if mod(j,2),rect(a,32,y-15,934,30,'#F3F7FB');end
   tx(a,87,y,string(j+1)+"月",c.gray,'right');
   rule(a,X([w(j) v(j)]),[y y],'#96BBE4',3.4);dot(a,X(w(j)),y,c.b,10,'o');dot(a,X(v(j)),y,c.base,10,'s');
   tx(a,X(w(j))-17,y,sprintf('%.1f',w(j)),c.b,'right',14,1);tx(a,X(v(j))+17,y,sprintf('%.1f',v(j)),c.gray,'left');
   tx(a,954,y,sprintf('%.1f%%',100*(1-w(j)/v(j))),c.green,'right',14,1);
  end
 case {'F2_4','F3_4','F4_2'}
  calendargrid(a,c,id,T);
 case 'F4_4'
  A=T(T.policy=="A",:);D=T(T.policy=="D",:);assert(height(A)==334 && height(D)==334 && isequal(A.plan_date,D.plan_date));
  v=monthly(A,A.saving_yuan)/1e4;w=monthly(D,D.saving_yuan)/1e4;
  head(a,c,["D 净节费 / 万元","A 净节费 / 万元","增费日数  A / D"],[compose('%.2f',[sum(w) sum(v)]),compose('%d / %d',nnz(A.saving_yuan<0),nnz(D.saving_yuan<0))]);
  tx(a,42,158,'R2 减 R4 / 万元',c.ink,'left',16,1);key(a,515,158,c.base,'日前 A');key(a,732,158,c.b,'滚动 D');
  Y=scale(a,c,min(-1,min([v;w])-.5),max([v;w])*1.2,0:2:ceil(max([v;w])));x=monthx(a,c);
  for i=1:11
   rect(a,x(i)-26,Y(0),24,Y(v(i))-Y(0),c.base);rect(a,x(i)+2,Y(0),24,Y(w(i))-Y(0),c.b);
   tx(a,x(i)+14,Y(w(i))-17,sprintf('%.1f',w(i)),c.b,'center',14,1);
  end
end
end

function calendargrid(a,c,id,T)
cross=strcmp(id,'F4_2');
if cross
 u=T.fixed_CD_yuan;v=T.CD_total_yuan;
 head(a,c,["节费方向相反 / 日","固定价 C−D / 万元","波动价 C−D / 万元"],[string(nnz(u.*v<0)) money([sum(u) sum(v)])]);
 tx(a,42,158,'新增预报的日节费',c.ink,'left',16,1);
 key(a,362,158,c.b,'均节费');key(a,514,158,c.base,'均增费');key(a,666,158,c.red,'反向');rule(a,[669 683],[164 152],'white',1.5);key(a,809,158,c.sky,'含零值');
else
 pol="A";if id(2)=='3',pol="D";end
 T=T(T.policy==pol,:);v=(T.r2_yuan-T.r4_yuan)/1000;
 assert(max(abs(v-T.saving_yuan/1e3))<1e-7);
 head(a,c,[pol+" 净节费 / 万元","费用下降 / 日","费用上升 / 日"],[money(sum(v)*1000) string([nnz(v>0) nnz(v<0)])]);
 tx(a,42,158,'R2 减 R4 / 千元',c.ink,'left',16,1);
 key(a,302,158,c.red,'增费');rule(a,[305 319],[164 152],'white',1.5);key(a,426,158,c.lt,'0 至 2');key(a,570,158,c.b,'≥ 2');key(a,703,158,c.ink,'低负荷日','o');
end
dt=datetime(T.plan_date);assert(numel(unique(dt))==334 && height(T)==334);
for i=1:31,tx(a,108+(i-1)*28,203,string(i),c.gray);end
for i=2:12,tx(a,76,235+(i-2)*29,string(i)+"月",c.gray,'right');end
for i=1:334
 x=108+(day(dt(i))-1)*28;y=235+(month(dt(i))-2)*29;
 if cross
  if u(i)*v(i)<0,col=c.red;elseif u(i)*v(i)==0,col=c.sky;elseif v(i)>0,col=c.b;else,col=c.base;end
 else
  if v(i)<0,col=c.red;elseif v(i)<2,col=c.lt;else,col=c.b;end
 end
 rect(a,x-12.5,y-13,25,26,col);
 if (cross && v(i)*u(i)<0) || (~cross && v(i)<0)
  rule(a,[x-7 x+7],[y+7 y-7],'white',1.4);
 end
 if ~cross && T.group(i)=="low",dot(a,x,y,c.ink,6,'o');end
end
end

function cellval(a,c,x,y,w,h,v,t,fmt,div)
if isnan(v),tx(a,x,y,'—',c.base);return;end
if div,base=[0 .44 .36];if v*div<0,base=[.78 .23 .17];end
else,base=[.05 .31 .69];end
z=min(1,max(.07,abs(t)));color=1-z*(1-base);ink=c.ink;
if z>.61,ink='white';end
rect(a,x-w/2,y-h/2,w,h,color);
tx(a,x,y,sprintf(fmt,v),ink,'center',14,1);
end

function a=board(f)
a=axes('Parent',f,'Position',[0 0 1 1],'XLim',[0 1000],'YLim',[0 562.5],'YDir','reverse','Visible','off','Clipping','off');hold(a,'on');
end
function tx(a,x,y,str,col,varargin)
align='center';sz=14;wt='normal';
if nargin>5,align=varargin{1};end
if nargin>6,sz=varargin{2};end
if nargin>7,wt='bold';end
font='Microsoft YaHei';if all(double(char(str))<128),font='Arial';end
text(a,x,y,str,'Interpreter','none','HorizontalAlignment',align,'VerticalAlignment','middle','Color',col,'FontName',font,'FontSize',sz,'FontWeight',wt);
end
function rule(a,x,y,c,w,varargin)
ls='-';if ~isempty(varargin),ls=varargin{1};end
line(a,x,y,'Color',c,'LineWidth',w,'LineStyle',ls);
end
function rect(a,x,y,w,h,c)
patch(a,[x x+w x+w x],[y y y+h y+h],'w','FaceColor',c,'EdgeColor','none');
end
function dot(a,x,y,col,sz,m)
plot(a,x,y,'LineStyle','none','Marker',m,'MarkerSize',sz,'MarkerEdgeColor','white','MarkerFaceColor',col,'LineWidth',.85);
end
function head(a,c,names,values)
for j=1:3
 x=44+(j-1)*320;
 if j>1,rule(a,[x-29 x-29],[26 97],c.grid,1);end
 tx(a,x,32,names(j),c.gray,'left',14);
 cl=c.ink;if j==1,cl=c.b;end
 tx(a,x,80,values(j),cl,'left',30,1);
end
rule(a,[42 960],[119 119],c.grid,.9);
rule(a,[42 152],[119 119],c.b,2.7);
end
function key(a,x,y,col,name,varargin)
if isempty(varargin),rect(a,x,y-7,20,14,col);
else
 if strcmp(varargin{1},'--') || strcmp(varargin{1},'-'),rule(a,[x x+24],[y y],col,2.4,varargin{1});
 else,dot(a,x+10,y,col,11,varargin{1});end
end
tx(a,x+31,y,name,'#344D66','left',14);
end
function Y=scale(a,c,lo,hi,ticks,varargin)
top=206;bottom=496;left=99;right=954;
if ~isempty(varargin),z=varargin{1};top=z(1);bottom=z(2);left=z(3);right=z(4);end
Y=@(v) bottom-(v-lo)*(bottom-top)/(hi-lo);
for v=ticks
 col=c.grid;w=.7;if v==0,col='#879CAF';w=1;end
 rule(a,[left right],[1 1]*Y(v),col,w);tx(a,left-16,Y(v),sprintf('%g',v),c.gray,'right');
end
end
function x=monthx(a,c)
x=linspace(132,918,11);
for j=1:11,tx(a,x(j),531,string(j+1)+"月",c.gray);end
end
function hoursx(a,c)
for j=0:3:24,tx(a,99+j*855/24,531,sprintf('%02d:00',j),c.gray);end
end
function y=monthly(T,v)
y=accumarray(month(datetime(T.plan_date))-1,v);assert(numel(y)==11 && abs(sum(y)-sum(v))<1e-5);
end
function z=money(v)
z=compose('%.2f',v/1e4);
end
function shaded(a,x,y,base,color)
patch(a,[x(:);flipud(x(:))],[y(:);flipud(base(:))],'w','FaceColor',color,'EdgeColor','none');
end
function colors=palette()
colors=struct('ink','#102B46','gray','#4B6379','b','#125BC4','base','#8194A6','grid','#D8E3EF','lt','#89B9ED','green','#007B63','red','#C34134','warm','#F7D38F','sky','#DBEBFB');
end

function tests(a,c,id,T)
labs=["2A","3B","3C","3D","4A","4B","4C","4D"];
if any(strcmp(id,{'FS_1','FS_2'})),labs=["Q1" labs];end
grp=string(T.question)+T.policy;grp(T.question==1)="Q1";
[~,ix]=ismember(grp,labs);
switch id
 case 'FS_1'
  cases=["eff","end","micro","nov","step","low","high","shrink","expand","flat","perfect","oracle"];
  names=["效率","时标","微扰","末值","逐次","预报−","预报+","收窄","放大","恒价","净量","电价"];
  v=nan(9,12);
  for j=1:12
   for i=1:9
    m=ix==i & T.("case")==cases(j);if any(m),v(i,j)=mean(T.change_pct(m));end
   end
  end
  head(a,c,["情景记录 / 条","执行分支 / 条","假设情景 / 种"],string([height(T),numel(labs),numel(names)]));
  tx(a,41,156,'平均费用变化 / %',c.ink,'left',16,1);key(a,410,156,c.green,'降费');key(a,542,156,c.red,'增费');tx(a,959,156,'末两列为完美信息',c.gray,'right');
  for j=1:12
   x=121+72*(j-1)+10*(j>10);tx(a,x,202,names(j),c.ink);
   for i=1:9
    y=237+(i-1)*36;if j==1,tx(a,63,y,labs(i),c.ink,'center',14,1);end
    z=v(i,j);if abs(z)<.005,z=0;end
    fmt='%.2f';if abs(z)>99,fmt='%.0f';end
    cellval(a,c,x,y,69,33,z,log(1+abs(z)*10)/4,fmt,-1);
   end
  end
  rule(a,[810 810],[188 545],c.base,.9,'--');
 case 'FS_2'
  assert(all(T.max_soc==0)&all(T.max_balance>0));
  head(a,c,["最大平衡残差 / kWh","状态残差 / kWh","硬约束容差 / kWh"],[compose('%.2e',max(T.max_balance)),"0","1.00e-06"]);
  tx(a,42,158,'母线绝对残差 / kWh',c.ink,'left',16,1);tx(a,955,158,'对数刻度',c.gray,'right');
  X=@(x)124+(log10(x)+14)*100;
  for j=-14:2:-6
   x=X(10^j);rule(a,[x x],[197 495],c.grid,.8);tx(a,x,527,sprintf('1e%d',j),c.gray);
  end
  for i=1:9
   y=213+(i-1)*33;v=T.max_balance(ix==i);tx(a,83,y,labs(i),c.ink,'right',14,1);
   rule(a,[X(v) 924],[y y],c.sky,5);dot(a,X(v),y,c.b,11,'o');tx(a,X(v)+21,y,sprintf('%.2e',v),c.ink,'left');
  end
  rule(a,[924 924],[196 495],c.red,2,'--');tx(a,922,181,'容差',c.red);
 case 'FS_3'
  T=T(T.question>2,:);assert(height(T)==10 && all(T.policy=="D") && max(abs(T.ctrl_saving-T.ctrl_adjusted))<1e-6);
  head(a,c,["固定价零偏移 / 万元","波动价零偏移 / 万元","情景档位 / 个"],[money(T.ctrl_saving(T.shift_pct==0 & T.question==3)) money(T.ctrl_saving(T.shift_pct==0 & T.question==4)) "5"]);
  tx(a,42,158,'新增预报节费  C−D / 万元',c.ink,'left',16,1);
  key(a,630,158,c.b,'固定价');key(a,806,158,c.ink,'波动价');
  Y=scale(a,c,-41,15,-40:10:10);x=linspace(183,871,5);
  for j=1:5
   shift=j*5-15;tx(a,x(j),531,sprintf('%d%%',shift),c.gray,'center',15,1);
   for i=1:2
    z=T.ctrl_saving(T.question==2+i & T.shift_pct==shift)/1e4;cl=c.b;if i==2,cl=c.ink;end
    u=x(j)+(2*i-3)*36;rect(a,u-27,Y(0),54,Y(z)-Y(0),cl);
    co=cl;if z<0,co=c.red;end
    tx(a,u,Y(z)-sign(z)*18,sprintf('%.1f',z),co,'center',14,1);
   end
  end
 case 'FS_4'
  sel=T.window_mode=="matched" & T.period=="full" & T.day_group=="all";assert(nnz(sel)==48 && all(T.window(sel)==14));
  vs=["E2","K12","K23","K123","K1235","K12356"];z=nan(8,6,2);
  for i=1:8
   v=[T.total_yuan T.emergency_yuan];base=v(sel&ix==i&T.variant=="E0",:);
   for j=1:6
    m=sel&ix==i&T.variant==vs(j);if nnz(m)==1,z(i,j,:)=(base-v(m,:))/1e4;end
   end
  end
  head(a,c,["3D 即时充放节费 / 万元","3D 组合节费 / 万元","匹配窗口 / 日"],[compose('%.2f',[z(4,1,1) z(4,5,1)]) "14"]);
  for h=1:2
   lab=["(a)  总费节省 / 万元","(b)  紧急费节省 / 万元"];origin=130+(h-1)*444;
   tx(a,origin-28,157,lab(h),c.ink,'left',16,1);
   for j=1:6
    x=origin+(j-1)*70;tx(a,x,206,vs(j),c.gray,'center',14);
    for i=1:8
     y=243+40*(i-1);if h==1 && j==1,tx(a,58,y,labs(i),c.ink,'center',14,1);end
     v=z(i,j,h);fmt='%.1f';if abs(v)>=100,fmt='%.0f';end
     cellval(a,c,x,y,67,37,v,v/105,fmt,1);
    end
   end
  end
 case 'FS_5'
  z=zeros(8,3,2);
  for j=1:3
   if j<3,v=["E2" "K12"];m=T.window_mode=="matched" & T.variant==v(j);
   else
    v=repmat("K12",height(T),1);v(T.question==3)="K1235";v(T.question==4 & T.policy~="A")="K12356";
    m=T.window_mode=="self" & T.variant==v & T.window==7;
   end
   assert(all(accumarray(ix(m),1)==333));z(:,j,1)=accumarray(ix(m),T.prediction_mae(m),[],@mean);z(:,j,2)=accumarray(ix(m),T.first_unused_kwh(m),[],@mean);
  end
  head(a,c,["3D 起点误差降幅","E2 误差 / kWh","K12 误差 / kWh"],[compose('%.1f%%',100*(1-z(4,2,1)/z(4,1,1))) compose('%.1f',z(4,1:2,1))]);
  tx(a,94,158,'(a)  起点绝对误差 / kWh',c.ink,'left',16,1);tx(a,535,158,'(b)  首格未用量 / kWh',c.ink,'left',16,1);
  for h=1:2
   for j=1:3
    ns=["E2","K12","入选"];x=155+(h-1)*441+(j-1)*146;tx(a,x,206,ns(j),c.gray);
    for i=1:8
     y=243+40*(i-1);if h==1&&j==1,tx(a,52,y,labs(i),c.ink,'center',14,1);end
     v=z(i,j,h);cap=[820,27];cl=[c.base c.lt c.b];
     rect(a,x-61,y+10,122,5,'#E9EFF5');rect(a,x-61,y+10,122*v/cap(h),5,cl((j-1)*7+1:j*7));tx(a,x,y-4,sprintf('%.1f',v),c.ink,'center',14,1);
    end
   end
  end
 case 'FS_6'
  roles=["E0","E2","formal"];ds=["own","E2_dates"];z=zeros(8,3,2);assert(all(T.n_days==17));
  for h=1:2
   for j=1:3
    for i=1:8,z(i,j,h)=T.tail_mean_yuan(ix==i&T.role==roles(j)&T.date_set==ds(h))/1e4;end
   end
  end
  head(a,c,["3D 日均降费 / 元","4D 日均降费 / 元","高费用样本 / 日"],[compose('%.0f',1e4*(z([4 8],2,2)-z([4 8],3,2))') "17"]);
  for h=1:2
   lab=["(a)  各自最高日 / 万元","(b)  E2 同日 / 万元"];origin=148+(h-1)*443;
   tx(a,origin-55,157,lab(h),c.ink,'left',16,1);
   for j=1:3
    ns=["E0","E2","正式"];x=origin+(j-1)*144;tx(a,x,206,ns(j),c.gray);
    for i=1:8
     y=243+40*(i-1);if h==1&&j==1,tx(a,48,y,labs(i),c.ink,'center',14,1);end
     v=z(i,j,h);cellval(a,c,x,y,140,37,v,(v-6.2)/2.45,'%.3f',0);
    end
   end
  end
 case 'FS_7'
  terms=["M2","M1|M2","M3|M2","M1*M3","M5|123","M6|1235","window"];
  sel=T.period=="full" & T.day_group=="all" & strcmpi(string(T.eligible),"true");
  v=nan(8,7);
  for j=1:7
   for i=1:8
    m=sel & ix==i & T.contrast==terms(j);if any(m),v(i,j)=T.saving_yuan(m)/1e3;end
   end
  end
  assert(nnz(isfinite(v))==48);
  head(a,c,["3D 即时充放 / 千元","3D 预报融合 / 千元","3D 跨日估计 / 千元"],compose('%.1f',v(4,[1 3 2])));
  tx(a,42,156,'条件节费 / 千元',c.ink,'left',16,1);key(a,643,156,c.green,'节费');key(a,782,156,c.red,'增费');
  names=["即时充放","跨日估计","预报融合","交互","残差调整","价格调整","重选窗"];
  for j=1:7
   x=159+122*(j-1);tx(a,x,206,names(j),c.gray);
   for i=1:8
    y=243+40*(i-1);if j==1,tx(a,53,y,labs(i),c.ink,'center',14,1);end
    z=v(i,j);cellval(a,c,x,y,118,37,z,log(1+abs(z))/log(600),'%.1f',1);
   end
  end
end
end
