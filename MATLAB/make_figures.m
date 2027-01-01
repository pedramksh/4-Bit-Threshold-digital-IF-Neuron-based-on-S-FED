function make_figures(root,out)
% Recreate every manuscript and supplement illustration using MATLAB R2015b.
% root contains the S-FED, MOS and validation directories of the archive.
here=fileparts(mfilename('fullpath'));
if nargin<1
    root=fileparts(here);
    if ~exist(fullfile(root,'validation','data'),'dir')
        tmp=tempname;
        mkdir(tmp);
        unzip(fullfile(root,'Supplementary data and code.zip'),tmp);
        root=tmp;
    end
end
if nargin<2, out=fullfile(fileparts(here),'Figures'); end
if ~exist(out,'dir'),mkdir(out);end
set(0,'DefaultFigureVisible','off');
set(0,'DefaultAxesXGrid','off','DefaultAxesYGrid','off','DefaultAxesZGrid','off');
set(0,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial');
set(0,'DefaultAxesFontSize',8,'DefaultAxesBox','off','DefaultAxesTickDir','out');
set(0,'DefaultAxesLineWidth',.6,'DefaultLineLineWidth',1.15);
set(0,'DefaultTextInterpreter','none','DefaultAxesTickLabelInterpreter','none');
data=fullfile(root,'validation','data');
card=fullfile(root,'S-FED','SFED_Model','v3','SFED_25nm.scs');
f=fileread(card);
pairs=regexp(f,'(\w+)=([0-9.eE+\-]+)','tokens');
k=struct();
for i=1:numel(pairs),k.(pairs{i}{1})=str2double(pairs{i}{2});end
assert(numel(fieldnames(k))==2321);
cs=readtable(fullfile(data,'dc.csv'));
s=readtable(fullfile(data,'stack.csv'));
inv=readtable(fullfile(data,'inverter_trace.csv'));
op=readz(data,'atlas_operating_points');
held=op(strcmp(op.fit_role,'validation') & op.requested==1,:);
V=[held.gate_V held.well_V held.drain_V held.source_V];
x=bsxfun(@minus,V,held.bulk_V)/k.vref;
y=net(k,'i',28,1,x);
a=k.log_offset+k.log_scale*y;
I=held.V_d_s_V.*exp(.5*(a+k.log_limit-sqrt((a-k.log_limit).^2+1e-6)));
assert(height(held)==1248 && abs(sqrt(mean((I-held.I_drain_A).^2))*1e6-.73548806)<1e-6);
[cm,ref]=charge(k,x,held,false);
assert(abs(rms2(cm-ref)-.01388301757)<1e-7);
xs=bsxfun(@minus,[s.gd_V s.gs_V s.d_V s.s_V],s.b_V)/k.vref;
[sm,sr]=charge(k,xs,s,true);
v2=s{:,strncmp(s.Properties.VariableNames,'v2_C_',5)};
assert(size(v2,2)==25);
i=strcmp(s.v3_fit_role,'held_out');
assert(sum(i)==25 && abs(rms2(sm(i,:)-sr(i,:))-.004021293)<1e-7);
c=readz(data,'cmos_1');d=readz(data,'sfed_1');
colors=[.13 .25 .43;.02 .43 .36;.76 .28 .08;.37 .43 .48];
check_logic(root);
schematics(root,out,colors);
currentPlot(out,held,I,cs,colors);
inverter(out,s,sr,v2,sm,inv,colors);
states(out,data,colors);
energy(out,c,d,colors);
additional(out,data,op,held,cm,ref,s,sm,sr,cs,c,d,colors);
thresholdEight(out,data,colors);
fprintf('Figures written in %s\n',out);
end

function a=readz(dir,name)
tmp=tempname;
mkdir(tmp);
f=gunzip(fullfile(dir,[name '.csv.gz']),tmp);
a=readtable(f{1});
delete(f{1});rmdir(tmp);
end
function err=rms2(a)
err=sqrt(mean(a(:).^2));
end
function [y,D]=net(k,tag,n,m,x)
A=zeros(4,n);B=zeros(n,n);C=zeros(n,m);b=zeros(1,n);c=b;
R=zeros(4,m);e=zeros(1,m);
for j=1:n
    p=sprintf('%sa_%02d_',tag,j-1);q=sprintf('%sb_%02d_',tag,j-1);
    b(j)=k.([p 'b']);c(j)=k.([q 'b']);
    for l=1:4,A(l,j)=k.([p sprintf('w%02d',l-1)]);end
    for l=1:n,B(l,j)=k.([q sprintf('w%02d',l-1)]);end
end
for j=1:m
    p=sprintf('%sout%d_',tag,j-1);
    e(j)=k.([p 'b']);
    for l=1:4,R(l,j)=k.([p sprintf('x%02d',l-1)]);end
    for l=1:n,C(l,j)=k.([p sprintf('h%02d',l-1)]);end
end
h=tanh(bsxfun(@plus,x*A,b));
z=tanh(bsxfun(@plus,h*B,c));
y=bsxfun(@plus,z*C+x*R,e);
if nargout>1
    D=zeros(size(x,1),4,m);
    for l=1:4
        dh=bsxfun(@times,1-h.^2,A(l,:));
        D(:,l,:)=bsxfun(@plus,((1-z.^2).*(dh*B))*C,R(l,:));
    end
end
end
function [M,R]=charge(k,x,t,stack)
[~,D]=net(k,'q',32,3,x);
C=zeros(size(x,1),5,5);
C(:,1:3,1:4)=permute(D,[1 3 2])*k.qscale*1e15/k.vref;
for j=1:4,C(:,5,j)=k.(sprintf('cback%d',j-1));end
C(:,4,1:4)=-sum(C(:,:,1:4),2);
C(:,:,5)=-sum(C,3);
M=reshape(permute(C,[1 3 2]),size(x,1),25);
if stack
    R=t{:,strncmp(t.Properties.VariableNames,'atlas_C_',8)};
else
    R=t{:,strncmp(t.Properties.VariableNames,'C_',2)}*1e15;
end
end

function f=page(h)
f=figure('Visible','off','Color','w','Units','inches','Position',[.25 .25 6.75 h], ...
    'PaperUnits','inches','PaperPositionMode','manual','PaperPosition',[0 0 6.75 h],'PaperSize',[6.75 h],'Renderer','painters');
end
function done(f,out,id)
a=findall(f,'Type','axes');
for j=1:length(a)
    grid(a(j),'off');
    assert(strcmp(a(j).XGrid,'off')&&strcmp(a(j).YGrid,'off'));
end
print(f,fullfile(out,[id '.pdf']),'-dpdf','-painters');
print(f,fullfile(out,[id '.png']),'-dpng','-r420','-painters');
close(f);
fprintf('%s\n',id);
end
function ax=panel(p,ttl,xx,yy,xl,yl)
ax=axes('Position',p,'NextPlot','add','Color','w','LineWidth',.6,'TickLength',[.013 .013]);
grid off;box off;
if ~isempty(xx),xlim(xx);end
if ~isempty(yy),ylim(yy);end
xlabel(strrep(xl,'uA',[char(181) 'A']),'FontSize',8.3);ylabel(strrep(yl,'uA',[char(181) 'A']),'FontSize',8.3);
if ~isempty(ttl),text(0,1.055,ttl,'Units','normalized','FontWeight','bold','FontSize',9,'HorizontalAlignment','left','VerticalAlignment','bottom');end
end
function legendAt(h,labels,pos)
L=legend(h,labels,'Location',pos,'FontSize',7.8,'Box','off');
set(L,'Interpreter','none');
end
function textAt(x,y,str,clr,sz)
text(x,y,str,'Color',clr,'FontSize',sz,'HorizontalAlignment','center','VerticalAlignment','middle');
end
function currentPlot(out,t,I,v,c)
f=page(2.03);
panel([.098 .225 .375 .658],'(a) Withheld bias points',[-750 750],[-750 750],'ATLAS current (muA)','Model current (muA)');
plot([-750 750],[-750 750],'--','Color',c(3,:),'LineWidth',.85);
plot(t.I_drain_A*1e6,I*1e6,'o','MarkerSize',2.1,'LineWidth',.4,'Color',c(1,:));
textAt(-375,535,'1,248 biases',c(4,:),8);
panel([.585 .225 .394 .658],'(b) Forward drain sweeps',[-.02 1.25],[-20 640],'Drain voltage (V)','Drain current (muA)');
for mode='BCD'
    u=v(strcmp(v.mode,mode),:);
    at=strcmp(u.atlas_value,'direct');
    l=plot(u.Vd_V,u.cadence_v2_Id_A*1e6,'-','Color',c(2,:));
    m=plot(u.Vd_V(at),u.atlas_Id_A(at)*1e6,'o','Color',c(1,:),'MarkerSize',3,'LineWidth',.7,'MarkerFaceColor','white');
end
legendAt([m l],{'ATLAS','Spectre'},'northwest');
textAt(1.12,602,'C',c(1,:),8);textAt(.94,245,'D',c(1,:),8);textAt(1.1,110,'B',c(1,:),8);
done(f,out,'Fig2');
end
function inverter(out,s,sr,v2,sm,inv,c)
f=page(2.18);
panel([.088 .21 .39 .67],'(a) Stack capacitance error',[.45 3.55],[0 20],'','Matrix RMSE (aF)');
labs={'in_range_check','fit','held_out'};
z=zeros(3,2);
for i=1:3
  m=strcmp(s.v3_fit_role,labs{i});
  z(i,:)=[rms2(v2(m,:)-sr(m,:)) rms2(sm(m,:)-sr(m,:))]*1e3;
end
b=bar(1:3,z,.83,'EdgeColor','none');set(b(1),'FaceColor',c(1,:));set(b(2),'FaceColor',c(2,:));
set(gca,'XTick',1:3,'XTickLabel',{'In range','Fit','Withheld'});
legendAt(b,{'v2','v3'},'northwest');
panel([.59 .21 .39 .67],'(b) Inverter at 25 GHz',[0 40],[-.32 1.58],'Time (ps)','Voltage (V)');
g=inv(strcmp(inv.source,'ATLAS'),:);h=inv(strcmp(inv.source,'Cadence'),:);
a=plot(g.time_s*1e12,g.spike_out,'-','Color',c(1,:));
b=plot(h.time_s*1e12,h.spike_out,'--','Color',c(3,:));
d=plot(h.time_s*1e12,h.spike_in,':','Color',c(4,:));
legendAt([a b d],{'ATLAS','Cadence','Input'},'east');
done(f,out,'Fig3');
end
function T=events(t,y,level,up)
if up,ix=find(y(1:end-1)<level & y(2:end)>=level);
else,ix=find(y(1:end-1)>=level & y(2:end)<level);end
T=t(ix)+(level-y(ix)).*(t(ix+1)-t(ix))./(y(ix+1)-y(ix));
end
function [clock,spikes,counts,flag,ideal,ok]=decode(z,V,theta)
if nargin<3,theta=3;end
t=z.time_s*1e9;
clock=events(t,z.clock,V/2,true);spikes=events(t,z.spike_out,V/2,true);
per=median(diff(clock));obs=min(clock+.8*per,t(end));
in=interp1(t,z.spike_in,clock)>V/2;
n=cumsum(in);
ideal=mod(n,theta);
flag=interp1(t,z.spike_out,obs)>V/2;
counts=zeros(size(obs));fire=false(size(obs));
for j=0:3
    counts=counts+2^j*(interp1(t,z.(sprintf('Q%d',j)),obs)>V/2);
end
for j=1:length(clock),fire(j)=any(spikes>=clock(j) & spikes<clock(j)+per);end
ok=counts==ideal & flag==(in & ideal==0) & fire==(in & ideal==0);
if theta==8
    assert(length(clock)==68 && sum(in)==32);
else
    assert(length(clock)==37 && sum(in)==17);
end
end

function thresholdEight(out,data,c)
% Score the original ADE records at every clock, including idle cycles.
f=page(4.4);
names={'sfed_4_theta8','sfed_4p5_theta8','sfed_5_theta8'};
titles={'(a) 4 GHz','(b) 4.5 GHz','(c) 5 GHz'};
matches=[68 27 36];
firstError=[0 16 12];
for j=1:3
    w=readz(data,names{j});
    [clock,spikes,q,~,ideal,ok]=decode(w,1.2,8);
    assert(sum(ok)==matches(j));
    if j==1
        assert(all(q(16:16:64)==6) && all(q(19:16:67)==0));
        assert(numel(spikes)==4 && all(abs(spikes-clock(19:16:67)-.02393)<.00001));
    else
        assert(isempty(spikes) && find(~ok,1)==firstError(j));
    end
    % Each plotted state is the one following the idle edge after that input.
    idle=6:2:68;
    bottom=.744-.315*(j-1);
    panel([.085 bottom .89 .19],titles{j},[0 32.45],[-.7 7.9],'','Count');
    if j>1
        a=stairs(0:32,[0;ideal(idle)],'--','Color',c(4,:),'LineWidth',.95);
    end
    b=stairs(0:32,[0;q(idle)],'Color',c(1,:),'LineWidth',1.25);
    set(gca,'YTick',[0 2 4 6],'XTick',0:4:32);
    if j==1
        h=plot(8:8:32,q(19:16:67),'o','MarkerSize',4,'Color',c(2,:),'MarkerFaceColor',c(2,:));
        L=legend([b h],{'Ideal and Cadence','Firing'},'Orientation','horizontal','Box','off','FontSize',7.8);
    else
        lost=find(q(idle)==0 & q(idle-1)>0);
        h=plot(lost,q(idle(lost)),'o','MarkerSize',4,'Color',c(3,:),'MarkerFaceColor',c(3,:));
        L=legend([a b h],{'Ideal','Cadence','Early clear'},'Orientation','horizontal','Box','off','FontSize',7.8);
    end
    set(L,'Units','normalized','Position',[.435 bottom+.189 .54 .047]);
    if j==3,xlabel('Sampled input number');end
end
done(f,out,'FigS19');
end
function states(out,data,c)
f=page(2.69);
names={'sfed_9','cmos_2'};titles={'(a) S-FED at 9 GHz','(b) CMOS at 2 GHz'};
levels=[1.2 .95];
for i=1:2
    z=readtable(fullfile(data,[names{i} '.csv']));
    [clock,~,q,~,ideal,ok]=decode(z,levels(i));
    assert(sum(ok)==[37 11]*[i==1;i==2]);
    pos=.085+.488*(i-1);
    t=(z.time_s*1e9-clock(5))/median(diff(clock));
    count=zeros(size(t));
    for j=0:3,count=count+2^j*(z.(sprintf('Q%d',j))>=levels(i)/2);end
    values={z.spike_in>=levels(i)/2,count,z.spike_out>=levels(i)/2};
    ylabels={'Input','Count','Output'};height=[.185 .246 .182];bottom=[.708 .395 .155];
    for j=1:3
        panel([pos bottom(j) .405 height(j)],'',[-.99 8.85],[-.16 1.24],'',ylabels{j});
        if j==2,ylim([-.5 7.6]);set(gca,'YTick',[0 2 4 6]);else,set(gca,'YTick',[0 1]);end
        if j==1
            text(-.9,1.82,titles{i},'FontWeight','bold','FontSize',9);
            for l=0:4,textAt(l*2,1.26,num2str(l+1),c(1,:),8);end
        end
        if j==2,stairs(-1:9,[0;ideal(5:13);ideal(13)],'--','Color',c(1,:),'LineWidth',.9);end
        if j==1,clr=c(4,:);else,clr=c(i+1,:);end
        stairs(t,double(values{j}),'Color',clr,'LineWidth',1.25);
        set(gca,'XTick',0:8,'FontSize',7.7);
        if j<3,set(gca,'XTickLabel',[]);else,xlabel('Clock periods from first input sample','FontSize',8);end
    end
    assert(all(q(5:2:13)==[1;2;0;1;2]) || i==2);
end
done(f,out,'Fig5');
end
function [t,P,clock,out]=rails(w,level)
t=w.time_s*1e9;
P=level*(w.VDD_A+w.VTheta_A)*1e6;
if level==1.2,P=P+.6*w.VBulk_A*1e6;end
[clock,out,~,~,~,ok]=decode(w,level);
assert(all(ok));
end
function E=integ(t,P,a,b)
x=[a;t(t>a&t<b);b];
E=trapz(x,interp1(t,P,x))/1000;
end
function energy(out,m,s,c)
f=page(2.15);
[tm,pm,cm,om]=rails(m,.95);[ts,ps,cs,os]=rails(s,1.2);
em=zeros(1,6);es=em;
for j=1:5,em(j+1)=integ(tm,pm,3.75,3.75+6*j);es(j+1)=integ(ts,ps,3.75,3.75+6*j);end
assert(abs(em(end)-9.227144)<1e-5 && abs(es(end)-3.874592)<1e-5);
panel([.092 .21 .38 .66],'(a) Cumulative supply energy',[0 5.14],[0 10],'Completed firings','Energy (pJ)');
b=plot(0:5,em,'s--','MarkerSize',3.6,'Color',c(1,:),'MarkerFaceColor',c(1,:));
a=plot(0:5,es,'o-','MarkerSize',3.6,'Color',c(2,:),'MarkerFaceColor',c(2,:));
legendAt([a b],{'S-FED','CMOS'},'northwest');
panel([.59 .21 .39 .66],'(b) First firing at 1 GHz',[-20 160],[-.2 1.42],'Time from sampling edge (ps)','Output voltage (V)');
plot((ts-cs(9))*1e3,s.spike_out,'Color',c(2,:));plot((tm-cm(9))*1e3,m.spike_out,'--','Color',c(1,:));
plot((os(1)-cs(9))*1e3,.6,'o','MarkerFaceColor',c(2,:),'Color',c(2,:),'MarkerSize',3);
plot((om(1)-cm(9))*1e3,.475,'s','MarkerFaceColor',c(1,:),'Color',c(1,:),'MarkerSize',3);
textAt(3,.72,'24.0 ps',c(2,:),8);textAt(113,.42,'87.2 ps',c(1,:),8);
done(f,out,'Fig6');
end
function additional(out,data,op,held,cm,ref,s,sm,sr,dc,mos,sfed,c)
f=page(3.36);
q=readtable(fullfile(data,'qscv.csv'));tr=readtable(fullfile(data,'transient.csv'));
tags={'gate','well'};labels={'Drain-side gate','Source-side gate'};
for j=1:2
    pt=tags{j};t=q(strcmp(q.ramp,pt),:);
    panel([.11+.488*(j-1) .605 .38 .30],sprintf('(%c) %s, quasi-static',96+j,labels{j}),[0 1.2],[0 .36],'Gate voltage (V)','Charge change (fC)');
    plot(t.voltage_V,t.dQ_C*1e15,'Color',c(j,:));
    panel([.11+.488*(j-1) .135 .38 .283],sprintf('(%c) %s, transient',98+j,labels{j}),[0 1000],[-.02 .35],'Time (ps)','Charge change (fC)');
    w=tr(strcmp(tr.ramp,pt),:);plot(w.time_s*1e12,w.(['dQ_' pt '_C'])*1e15,'Color',c(j,:));
end
done(f,out,'FigS1');
f=page(3.48);
for j=1:4
    m=char(65+j);t=dc(strcmp(dc.mode,m),:);at=strcmp(t.atlas_value,'direct');
    panel([.105+.49*mod(j-1,2) .594-.46*floor((j-1)/2) .38 .302],sprintf('(%c) Mode %s',96+j,m),[0 1.2],[],'Drain voltage (V)','Current (muA)');
    factor=1e6;
    if j==4,factor=1e12;ylabel('Current (pA)');else,ylim([-20 630]);end
    a=plot(t.Vd_V,t.cadence_v2_Id_A*factor,'Color',c(2,:));
    b=plot(t.Vd_V(at),t.atlas_Id_A(at)*factor,'o','Color',c(1,:),'MarkerFaceColor','white','MarkerSize',3);
    if j==1,legendAt([b a],{'ATLAS','Spectre'},'northwest');end
end
done(f,out,'FigS2');
f=page(2.33);
panel([.11 .21 .37 .67],'(a) Withheld voltage tuples',[-1.2 1.2],[],'Drain-to-source voltage (V)','Matrix RMSE (aF)');
err=sqrt(mean((cm-ref).^2,2))*1e3;
plot(held.V_d_s_V,err,'o','MarkerSize',2.4,'Color',c(1,:),'LineWidth',.48);
panel([.606 .21 .37 .67],'(b) Upper stack, high gate biases',[1.2 1.55],[],'Source voltage (V)','Source diagonal (fF)');
i=strcmp(s.sweep,'upper_high');x=s.sweep_V(i);
a=plot(x,sr(i,19),'o','MarkerSize',3.6,'Color',c(1,:));
b=plot(x,s.v2_C_s_s_fF(i),'--','Color',c(3,:));
d=plot(x,sm(i,19),'-','Color',c(2,:));
legendAt([a b d],{'ATLAS','v2','v3'},'best');
done(f,out,'FigS3');
f=page(2.18);
vv=readtable(fullfile(data,'inverter.csv'));g=vv(strcmp(vv.source,'Cadence v3'),:);r=vv(strcmp(vv.source,'Matched ATLAS'),:);
panel([.105 .21 .38 .65],'(a) Propagation delay',[.5 10.5],[1.34 1.5],'Cycle','Delay (ps)');
a=plot(g.cycle,g.falling_delay_ps,'o-','Color',c(1,:),'MarkerSize',3);b=plot(g.cycle,g.rising_delay_ps,'s-','Color',c(2,:),'MarkerSize',3);
plot([1 10],r.falling_delay_ps*[1 1],'--','Color',c(1,:));plot([1 10],r.rising_delay_ps*[1 1],'--','Color',c(2,:));
textAt(6.8,1.443,'Rising',c(2,:),8);textAt(6.8,1.37,'Falling',c(1,:),8);
panel([.60 .21 .38 .65],'(b) Output extrema',[.5 10.5],[-.28 1.58],'Cycle','Voltage (V)');
a=plot(g.cycle,g.max_out_V,'s-','Color',c(1,:),'MarkerSize',3);b=plot(g.cycle,g.min_out_V,'o-','Color',c(2,:),'MarkerSize',3);
plot([1 10],r.max_out_V*[1 1],'--','Color',c(1,:));plot([1 10],r.min_out_V*[1 1],'--','Color',c(2,:));
legendAt([a b],{'Maximum','Minimum'},'east');
done(f,out,'FigS4');
for j=1:2
    if j==1,w=mos;level=.95;nm='CMOS';else,w=sfed;level=1.2;nm='S-FED';end
    f=page(3.5);
    tags={'reset','clock','spike_in','Q0','Q1','spike_out'};labels={'Reset','Clock','Input','Q0','Q1','Output'};
    for l=1:6
        panel([.115 .12+(6-l)*.137 .87 .112],'',[0 37],[-.14 level+.17],'',labels{l});
        plot(w.time_s*1e9,w.(tags{l}),'Color',c(j,:),'LineWidth',.95);
        set(gca,'YTick',[0 level],'FontSize',7.5,'XTick',0:5:35);
        if l==1,text(0,1.25,[nm ', 1 GHz, threshold 3'],'Units','normalized','FontWeight','bold','FontSize',9.5);end
        if l<6,set(gca,'XTickLabel',[]);else,xlabel('Time (ns)');end
    end
    done(f,out,sprintf('FigS%d',14+j));
end
f=page(3.04);
names={'sfed_9','sfed_10','cmos_1','cmos_2'};
for j=1:4
    nm=names{j};level=1.2;
    if j>2,level=.95;end
    if j==3,w=mos;else,w=readtable(fullfile(data,[nm '.csv']));end
    [clk,~,q,flag,ideal,ok]=decode(w,level);
    ttl={'(a) S-FED, 9 GHz','(b) S-FED, 10 GHz','(c) CMOS, 1 GHz','(d) CMOS, 2 GHz'};
    panel([.095+.486*mod(j-1,2) .60-.46*floor((j-1)/2) .386 .285],ttl{j},[1 37],[-.6 7.9],'Rising edge','Count');
    stairs(1:37,ideal,'--','Color',c(4,:),'LineWidth',.9);
    stairs(1:37,q,'Color',c(2,:),'LineWidth',1.25);
    plot(find(flag),q(flag),'o','MarkerSize',3,'Color',c(3,:),'MarkerFaceColor',c(3,:));
    set(gca,'YTick',[0 2 4 6],'XTick',[1 9 17 25 33 37]);
end
done(f,out,'FigS17');
f=page(2.35);
[tm,pm,cm,om]=rails(mos,.95);[ts,ps,cs,os]=rails(sfed,1.2);
panel([.10 .20 .39 .67],'(a) First firing edge',[-20 180],[-3.5 3.5],'Time from clock edge (ps)','Supply power (mW)');
a=plot((tm-cm(9))*1e3,pm*1e-3,'--','Color',c(1,:));
b=plot((ts-cs(9))*1e3,ps*1e-3,'Color',c(2,:));
legendAt([a b],{'CMOS','S-FED'},'southeast');
panel([.595 .20 .385 .67],'(b) Energy in each interval',[.5 5.5],[0 2.1],'Firing interval','Energy (pJ)');
me=zeros(5,2);
for j=1:5
    t0=3.75+6*(j-1);me(j,:)=[integ(tm,pm,t0,t0+6) integ(ts,ps,t0,t0+6)];
end
b=bar(1:5,me,.85,'EdgeColor','none');set(b(1),'FaceColor',c(1,:));set(b(2),'FaceColor',c(2,:));
set(gca,'XTick',1:5);done(f,out,'FigS18');
end
