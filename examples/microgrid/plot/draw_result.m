function draw_result(f,id,T,c)
b=c.main;g=c.baseline;r=c.negative;u=c.positive;l=c.mainLight;k='#344856';
if id(2)=='S', diagnostics(f,id,T,c);return;end
if id(2)=='1'
 [~,idx]=sort(mod(T.slot,144));T=T(idx,:);x=(0:144)'/6;
 assert(isequal(T.slot,[144;(1:143)']));
elseif ~strcmp(id,'F2_2')
 if id(4)=='3'
  q=str2double(id(2)); a="B";z="D";if q==2,a="A";z="A";end
  T=T(T.question==q & T.base_policy==a & T.main_policy==z,:);
 end
 T=sortrows(T,'plan_date');dt=datetime(T.plan_date);x=day(dt,'dayofyear');
 if id(4)~='4',assert(height(T)==334 && numel(unique(x))==334);end
end
switch id
 case 'F1_1'
  ax=frame(f);xx=reshape([x(1:end-1) x(2:end)]',[],1);area(ax,xx,repelem(T.pv_kw/6,2),'FaceColor','#F5D797','EdgeColor','none');step(ax,x,T.load_kw/6,k,'--');step(ax,x,T.plan_kwh,b,'-');
  key(ax,{'光伏','负载','外购'});clockaxis(ax);ylabel(ax,'时段电量 / kWh');
 case 'F1_2'
  assert(abs(T.soc_in_kwh(1)-T.soc_out_kwh(end))<1e-6 && max(abs(diff([T.soc_in_kwh;T.soc_out_kwh(end)])-T.soc_out_kwh+T.soc_in_kwh))<1e-6);
  ax=panel(f,1);bar(ax,x(1:end-1)+1/12,T.charge_kwh-T.discharge_kwh,1,'FaceColor',b,'EdgeColor','none');
  ylabel(ax,'充放 / kWh'); xlim(ax,[0 24]);xticks(ax,0:6:24);xticklabels(ax,{});ylim(ax,[-1000 1000]);yticks(ax,[-800 0 800]);
  ax=panel(f,2);plot(ax,x,[T.soc_in_kwh(1);T.soc_out_kwh]/1000,'Color',b);yline(ax,6,'--','Color',g);clockaxis(ax);ylabel(ax,'储电 / MWh');ylim(ax,[0 12]);yticks(ax,[1.2 6 10.8]);
 case 'F1_3'
  ax=frame(f);step(ax,x,T.baseline_kwh,g,'--');step(ax,x,T.plan_kwh,b,'-');clockaxis(ax);
  key(ax,{'开放前',sprintf('开放后（省 %.0f 元）',sum(T.saving_yuan))});ylabel(ax,'购电量 / kWh');
  fprintf('Daily savings %.2f\n',sum(T.saving_yuan));
 case 'F2_1'
  assert(max(abs(T.plan_yuan+T.emergency_yuan-T.total_yuan))<1e-6);
  ax=frame(f);h=area(ax,x,[T.plan_yuan T.emergency_yuan]/1e4,'EdgeColor','none');h(1).FaceColor=l;h(2).FaceColor=r;
  plot(ax,x,T.total_yuan/1e4,'Color',k,'LineWidth',.75);key(ax,{'计划费','紧急费','实付'});monthsplot(ax);ylabel(ax,'日费用 / 万元');
 case 'F2_2'
  ax=panel(f,1);ax.Position=[.22 .62 .735 .26];days=["03-20" "06-21" "09-23" "12-21"];
  for i=1:4
   W=sortrows(T(datetime(T.plan_date)==datetime("2025-"+days(i)),:),'start');
   assert(height(W)==144 && isequal(W.slot,(1:144)'));
   h=(i-1)*144+W.slot; err=(W.load_kw-W.pv_kw)/6-W.net_hat_kwh;
   p=plot(ax,h,err,'Color',b,'LineWidth',1.15);m=W.emergency_kwh>1e-6;
   if any(m),assert(i==3);Z=W;plot(ax,mean(h(m)),180,'v','Color',r,'MarkerFaceColor',r,'MarkerSize',5);end
   if i<4,xline(ax,i*144+.5,':','Color',g);end
  end
  yline(ax,0,'-','Color',g);xlim(ax,[0 577]);xticks(ax,72:144:576);xticklabels(ax,days);ylabel(ax,'偏差 / kWh');ylim(ax,[-400 220]);yticks(ax,[-300 0 150]);
  ax=panel(f,2);ax.Position=[.22 .19 .735 .235];idx=121:129;
  bar(ax,idx,Z.emergency_kwh(idx),.65,'FaceColor',r,'EdgeColor','none');
  ylabel(ax,'补购 / kWh');xlabel(ax,'9 月 23 日时刻');xlim(ax,[120.5 129.5]);xticks(ax,[121 124 127 129]);xticklabels(ax,{'20:10','20:40','21:10','21:30'});ylim(ax,[0 235]);yticks(ax,[0 100 200]);
  assert(abs(sum(Z.emergency_kwh(idx))-sum(Z.emergency_kwh))<1e-6);
 case 'F4_2'
  ax=frame(f);X=T.fixed_CD_yuan;Y=T.CD_total_yuan;opp=X.*Y<0;
  xline(ax,0,'--','Color',g);yline(ax,0,'--','Color',g);
  p=points(ax,X(~opp),Y(~opp),b,'o');s=points(ax,X(opp),Y(opp),r,'^');
  key(ax,[p s],{'同向或持平',sprintf('反向 %d 日',nnz(opp))});
  xlim(ax,[-2600 2200]);ylim(ax,[-3300 3800]);xlabel(ax,'固定价 C−D / 元');ylabel(ax,'波动价 C−D / 元');
 case 'F3_1'
  ax=frame(f);y=T.CD_total_yuan;assert(max(abs(y-(T.C_total_yuan-T.D_total_yuan)))<1e-6);
  v=accumarray(month(dt)-1,T.BD_total_yuan)/1e4;w=accumarray(month(dt)-1,y)/1e4;
  h=bar(ax,2:12,[v,w],.88,'EdgeColor','none');h(1).FaceColor=b;h(2).FaceColor='flat';h(2).CData=repmat([.03 .5 .4],11,1);h(2).CData(w<0,:)=repmat([.76 .22 .19],sum(w<0),1);
  key(ax,h,{'整体 B−D','新增预报 C−D'});xticks(ax,2:12);xlim(ax,[1.4 12.6]);ylim(ax,[-.5 5]);xlabel(ax,'2025 年月份');ylabel(ax,'月节费 / 万元');
 case 'F3_2'
  ax=frame(f);u1=T.C_mae_pv_kw-T.D_mae_pv_kw;v=T.CD_total_yuan;bad=u1>0 & v<0;patch(ax,[0 250 250 0],[0 0 -2650 -2650],'w','FaceColor','#FFF0EA','EdgeColor','none');xlim(ax,[-50 250]);
  xline(ax,0,'--','Color',g);yline(ax,0,'--','Color',g);
  p=points(ax,u1(~bad),v(~bad),b,'o');s=points(ax,u1(bad),v(bad),r,'^');
  ylim(ax,[-2650 2250]);xlabel(ax,'光伏 MAE 差（C−D）/ kW');ylabel(ax,'日费用差（C−D）/ 元');key(ax,[p s],{'其他日期','误差降而费升'});
 case 'F4_1'
  ax=frame(f);marks='os^d';cl={k,g,l,b};pol='ABCD';
  for j=1:4
   v=accumarray(month(dt),T.([pol(j) '_total_yuan']))/1e4;
   plot(ax,(2:12)+(j-2.5)*.21,v(2:end),marks(j),'Color',cl{j},'MarkerFaceColor',cl{j},'MarkerSize',6);
  end
  key(ax,{'A','B','C','D'});xticks(ax,2:12);xlim(ax,[1.45 12.55]);xlabel(ax,'2025 年月份');ylabel(ax,'月费用 / 万元');
 case {'F2_3','F3_3','F4_3'}
  ax=frame(f);X=accumarray(month(dt)-1,T.baseline_yuan,[],@mean)/1e3;Y=accumarray(month(dt)-1,T.main_yuan,[],@mean)/1e3;
  j=2:12;plot(ax,[X Y]',[j;j],'Color','#96BBE4','LineWidth',2.4);
  p=plot(ax,X,j,'s','Color',g,'MarkerFaceColor',g);s=plot(ax,Y,j,'o','Color',b,'MarkerFaceColor',b);
  key(ax,[p s],{char("基线 "+a),char("主方案 "+z)});ax.YDir='reverse';yticks(ax,j);ylim(ax,[1.4 12.6]);xlim(ax,[20 120]);xlabel(ax,'日均实付 / 千元');ylabel(ax,'2025 年月份');
 case {'F2_4','F3_4'}
  pol="A";if id(2)=='3',pol="D";end
  W=T(T.policy==pol,:);v=(W.r2_yuan-W.r4_yuan)/1000;z=datetime(W.plan_date);
  assert(numel(unique(z))==334 && max(abs(W.saving_yuan/1000-v))<1e-6);
  ax=frame(f);ax.YDir='reverse';ax.YGrid='off';ax.TickLength=[0 0];
  for j=1:334
    xx=day(z(j));yy=month(z(j));col=b;if v(j)<0,col=r;elseif v(j)<2,col=l;end
    rectangle(ax,'Position',[xx-.47 yy-.45 .94 .9],'EdgeColor','none','FaceColor',col);
    if v(j)<0,plot(ax,xx+[-.32 .32],yy+[.32 -.32],'w-','LineWidth',.9);end
    if W.group(j)=="low",plot(ax,xx,yy,'o','MarkerSize',3.2,'Color','white','MarkerFaceColor',k,'LineWidth',.4);end
  end
  xlim(ax,[.5 31.5]);ylim(ax,[1.5 12.5]);yticks(ax,2:12);xticks(ax,[1 5 10 15 20 25 31]);
  xlabel(ax,'日期 / 日');ylabel(ax,'2025 年月份');
  for j=1:3,cl={r,l,b};h(j)=plot(ax,nan,nan,'s','Color',cl{j},'MarkerFaceColor',cl{j});end
  key(ax,h,{'增费','节费 <2 千元','≥2 千元'});
 case 'F4_4'
  pol=["A","D"];if id(2)=='2',pol="A";elseif id(2)=='3',pol="D";end
  for j=1:numel(pol)
   if numel(pol)==1,ax=frame(f);else,ax=panel(f,j);end
   m=T.policy==pol(j);assert(sum(m)==334 && numel(unique(x(m)))==334);
   v=(T.r2_yuan-T.r4_yuan)/1e3;assert(max(abs(v-T.saving_yuan/1000))<1e-6);
   yline(ax,0,'-','Color',k);hi=m & T.group=="high";lo=m & T.group=="low";assert(nnz(hi|lo)==334);
   p=points(ax,x(hi),v(hi),b,'o');s=points(ax,x(lo),v(lo),g,'^');monthsplot(ax);
   ylabel(ax,pol(j)+" 节费 / 千元");
   if j==1,key(ax,[p s],{'高负荷','低负荷'});end
   if numel(pol)>1
    ylim(ax,[-12 16]);yticks(ax,[-10 0 10]);
    if j==1,ax.Position=[.205 .56 .74 .28];xlabel(ax,'');xticklabels(ax,{});end
   end
  end
end
end

function a=frame(f)
a=axes(f);hold(a,'on');finish_competition_axes(a);a.FontSize=14;a.LabelFontSizeMultiplier=16/14;
end
function a=panel(f,j)
a=frame(f);a.Position=[.205 .56-(j-1)*.37 .74 .30];tag(f,j,.012,.84-(j-1)*.37);
end
function tag(f,j,x,y)
annotation(f,'textbox',[x y .10 .09],'String',sprintf('(%c)',96+j),'EdgeColor','none','FontSize',18,'FontWeight','bold','Margin',0);
end
function key(a,varargin)
L=legend(a,varargin{:},'Orientation','horizontal','Location','northoutside','Box','off','FontSize',14,'AutoUpdate','off');L.ItemTokenSize=[21 12];
end
function p=points(a,x,y,cl,m)
p=scatter(a,x,y,23,'Marker',m,'MarkerFaceColor',cl,'MarkerEdgeColor','none','MarkerFaceAlpha',.68);
end
function monthsplot(a)
xlim(a,[31 366]);xticks(a,day(datetime(2025,2:2:12,1),'dayofyear'));xticklabels(a,string(2:2:12));xlabel(a,'2025 年月份');
end
function step(a,x,v,cl,ls)
stairs(a,x,[v;v(end)],ls,'Color',cl,'LineWidth',1.8);
end
function clockaxis(a)
xlim(a,[0 24]);xticks(a,0:6:24);xlabel(a,'自然日时刻 / h');
end

function diagnostics(f,id,T,c)
b=c.main;g=c.baseline;r=c.negative;u=c.positive;k='#344856';
labs=["2A","3B","3C","3D","4A","4B","4C","4D"];
if ismember(string(id),["FS_1","FS_2"]),labs=["Q1" labs];end
grp=string(T.question)+T.policy;grp(T.question==1)="Q1";
[~,ix]=ismember(grp,labs);
switch id
 case 'FS_1'
  cats=["eff","end","micro","nov","step","low","high","shrink","expand","flat","perfect","oracle"];
  names=["效率","时标","微扰","末值","逐次","预报−","预报+","收窄","放大","恒价","净量已知","电价已知"];
  a=frame(f);a.Position=[.235 .13 .73 .74];a.YDir='reverse';a.TickLength=[0 0];a.YGrid='off';
  xlim(a,[.5 9.5]);ylim(a,[.5 12.5]);xticks(a,1:9);xticklabels(a,labs);yticks(a,1:12);yticklabels(a,names);
  yline(a,10.5,':','Color',g);
  for j=1:12
   for i=1:9
    m=ix==i & T.("case")==cats(j);if ~any(m),continue;end
    val=mean(T.change_pct(m));assert(nnz(m)==1+3*(i~=1));
    col=g;mk='o';sz=4;
    if abs(val)>=.005
     if val<0,col=u;mk='v';else,col=r;mk='^';end
     sz=5+2*(abs(val)>=.1)+2*(abs(val)>=1)+2*(abs(val)>=5);
    end
    plot(a,i,j,mk,'Color',col,'MarkerFaceColor',col,'MarkerSize',sz);
   end
  end
  h(1)=plot(a,nan,nan,'v','Color',u,'MarkerFaceColor',u);
  h(2)=plot(a,nan,nan,'o','Color',g,'MarkerFaceColor',g);
  h(3)=plot(a,nan,nan,'^','Color',r,'MarkerFaceColor',r);
  key(a,h,{'降费','约零','增费'});a.Position=[.235 .12 .73 .75];
 case 'FS_2'
  assert(all(T.max_soc==0) && all(T.max_balance>0));
  for j=1:2
   a=side(f,j,labs,.8);
   if j==1
    a.XScale='log';xlim(a,[1e-14 5e-6]);xticks(a,[1e-13 1e-10 1e-6]);v=T.max_balance;
    xlabel(a,'母线 / kWh');
   else
    v=T.max_soc;xlim(a,[-.12e-6 1.12e-6]);xticks(a,[0 1e-6]);a.XAxis.Exponent=0;xticklabels(a,{'0','10^{-6}'});xlabel(a,'储能 / kWh');
   end
   plot(a,v,ix,'o','MarkerFaceColor',b,'Color',b);xline(a,1e-6,'--','Color',r,'LineWidth',1.5);
  end
 case 'FS_3'
  a=frame(f);T=T(T.question>=3,:);assert(height(T)==10 && all(T.policy=="D") && max(abs(T.ctrl_saving-T.ctrl_adjusted))<1e-6);
  x=-10:5:10;v=zeros(5,2);for j=1:2,W=sortrows(T(T.question==j+2,:),'shift_pct');assert(isequal(W.shift_pct,x'));v(:,j)=W.ctrl_saving/1e4;end
  h=bar(a,x,v,.85,'EdgeColor','none');h(1).FaceColor=b;h(2).FaceColor=k;xticks(a,x);xlim(a,[-13 13]);ylim(a,[-40 14]);xlabel(a,'日内光伏预报偏移 / %');ylabel(a,'C−D 节费 / 万元');key(a,h,{'固定价','波动价'});
 case 'FS_4'
  variants=["E0","E2","K12","K23","K123","K1235","K12356"];
  sel=T.window_mode=="matched" & T.period=="full" & T.day_group=="all";
  assert(nnz(sel)==48 && all(T.window(sel)==14));
  a=frame(f);a.Position=[.19 .095 .8 .79];a.YDir='reverse';a.YGrid='off';a.TickLength=[0 0];
  xlim(a,[.5 8.5]);ylim(a,[.5 7.5]);yticks(a,1:7);yticklabels(a,variants);xticks(a,1:8);xticklabels(a,labs);
  for i=1:8
   for j=1:7
    m=sel & ix==i & T.variant==variants(j);if ~any(m),continue;end
    assert(nnz(m)==1);v=[T.total_yuan(m),T.emergency_yuan(m)]/1e4;
    for z=1:2
     y=j+(2*z-3)*.237;
     if z==1,base=[.25 .48 .67];s=(v(z)-1320)/230;else,base=[.45 .45 .45];s=(v(z)-20)/98;end
     rectangle(a,'Position',[i-.49 y-.237 .98 .474],'EdgeColor','none','FaceColor',1-(.08+.4*s)*(1-base));
     text(a,i,y,sprintf('%.0f',v(z)),'FontSize',14,'Color',k,'HorizontalAlignment','center');
    end
   end
  end
  annotation(f,'textbox',[.1 .90 .9 .096],'String','上行 总费    下行 紧急费（万元）','HorizontalAlignment','center','FontSize',14,'EdgeColor','none');
 case {'FS_5','FS_6'}
  switch id
   case 'FS_5'
    names=["E2","K12","入选"];sym='s^d';cols={k,'#739EBC',b};top=.79;
    labels=["误差 / kWh","未用 / kWh"];lim=[0 930;5 30];ticks={[0 400 800],[10 20 30]};
   case 'FS_6'
    names=["E0","E2","正式"];sym='osd';cols={g,k,b};top=.79;
    labels=["各自 / 万元","同日 / 万元"];lim=[6.3 8.6;6.3 8.6];ticks={[6.5 7.5 8.5],[6.5 7.5 8.5]};
    assert(height(T)==48 && all(T.n_days==17));
  end
  for j=1:2
   a=side(f,j,labs,top);xlim(a,lim(j,:));xticks(a,ticks{j});xlabel(a,labels(j));
   for i=1:numel(names)
    switch id
     case 'FS_5'
      if i<3,m=T.window_mode=="matched" & T.variant==names(i);
      else
       chosen=repmat("K12",height(T),1);chosen(T.question==3)="K1235";chosen(T.question==4 & T.policy~="A")="K12356";
       m=T.window_mode=="self" & T.variant==chosen & T.window==7;
      end
      val=[T.prediction_mae T.first_unused_kwh];y=(1:8)';
      assert(all(accumarray(ix(m),1)==333) && height(unique(T(m,{'question','policy','plan_date'})))==8*333);
      x=accumarray(ix(m),val(m,j),[],@mean);
     case 'FS_6'
      role=["E0","E2","formal"];ds=["own","E2_dates"];m=T.role==role(i)&T.date_set==ds(j);assert(nnz(m)==8);
      x=T.tail_mean_yuan(m)/1e4;y=ix(m);
    end
    assert(all(x>=lim(j,1) & x<=lim(j,2)));
    offset=(i-(numel(names)+1)/2)*(.70/(numel(names)-1));
    face=cols{i};if i==1,face='white';end
    h(i)=plot(a,x,y+offset,sym(i),'Color',cols{i},'LineWidth',1.15,'MarkerFaceColor',face,'MarkerSize',5.7);
   end
  end
  L=legend(a,h,names,'Box','off','Orientation','horizontal','FontSize',14,'AutoUpdate','off');L.ItemTokenSize=[12 10];
  L.NumColumns=min(4,numel(names));drawnow;L.Units='normalized';p=L.Position;L.Position=[.5-p(3)/2 .99-p(4) p(3:4)];
 case 'FS_7'
  a=frame(f);a.Position=[.115 .21 .86 .755];a.YDir='reverse';a.TickLength=[0 0];a.YGrid='off';
  terms=["M2","M1|M2","M3|M2","M1*M3","M5|123","M6|1235","window"];
  sel=T.period=="full" & T.day_group=="all" & strcmpi(string(T.eligible),"true");
  xlim(a,[.5 7.5]);ylim(a,[.5 8.5]);xticks(a,1:7);xticklabels(a,{'M2','M1','M3','交互','M5','M6','选窗'});yticks(a,1:8);yticklabels(a,labs);
  xlabel(a,'条件节费 / 千元');
  for i=1:8
   for j=1:7
    m=sel & ix==i & T.contrast==terms(j);
    if ~any(m),continue;end
    assert(nnz(m)==1);v=T.saving_yuan(m)/1000;
    if v>0,base=[.31 .55 .39];else,base=[.71 .29 .29];end
    weight=.07+.34*log1p(abs(v))/log(600);
    rectangle(a,'Position',[j-.485 i-.485 .97 .97],'EdgeColor','none','FaceColor',1-weight*(1-base));
    fmt='%.0f';if abs(v)<10,fmt='%.1f';end
    text(a,j,i,sprintf(fmt,v),'FontSize',14,'HorizontalAlignment','center','Color',k);
   end
  end
  assert(nnz(sel & ismember(T.contrast,terms))==48);
end
end

function a=side(f,j,labs,top)
a=frame(f);a.Position=[.135+(j-1)*.455 .21 .365 top-.21];
a.YDir='reverse';a.TickLength=[0 0];ylim(a,[.45 numel(labs)+.55]);yticks(a,1:numel(labs));
if j==1,yticklabels(a,labs);else,yticklabels(a,{});end
tag(f,j,.11+(j-1)*.455,top+.005);
end
