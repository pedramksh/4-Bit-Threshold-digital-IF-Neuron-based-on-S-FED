function schematics(root,out,c)
% Drawing coordinates are in a 100-unit-wide sheet. Net labels identify pins.
sf=fileread(fullfile(root,'S-FED','Spectre','sfed_cells.scs'));
mo=fileread(fullfile(root,'MOS','Spectre','PTM22_gates.scs'));
top=fileread(fullfile(root,'MOS','Spectre','IF_NEURON4bit_MOS_SYNC_RST.scs'));
verifyHierarchy(sf,[mo char(10) top]);
device(out,c);
architecture(out,c);
transistorPages(out,sf,mo,c);
logicSheets(out,c);
benchSheets(out,c);
end
function verifyHierarchy(sf,mo)
% All instances of the common logic hierarchy must have identical signal pins.
a=regexp(sf,'(?m)^\s*X(\w+) \(([^\)]+)\) (\w+)','tokens');
b=regexp(mo,'(?m)^\s*X(\w+) \(([^\)]+)\) (\w+)','tokens');
x={};y={};
for j=1:numel(a)
    v=a{j};
    if ~strcmp(v{3},'SFED_ADE')
        x{end+1}=[v{1} ' ' strrep(v{2},' bulk','') ' ' v{3}];
    end
end
for j=1:numel(b)
    v=b{j};y{end+1}=[v{1} ' ' v{2} ' ' strrep(v{3},'PTM22_','')];
end
assert(isequal(sort(x),sort(y)),'MOS and S-FED gate hierarchies differ');
fprintf('Verified %d shared logic instances.\n',numel(x));
end
function sheet(h)
figure('Visible','off','Color','w','Units','inches','Position',[.25 .25 6.75 .0675*h], ...
    'PaperUnits','inches','PaperPositionMode','manual','PaperPosition',[0 0 6.75 .0675*h],'PaperSize',[6.75 .0675*h],'Renderer','painters');
axes('Position',[0 0 1 1],'XLim',[0 100],'YLim',[0 h],'Visible','off','NextPlot','add');
grid off
end
function finish(out,name)
f=gcf;
assert(strcmp(get(gca,'XGrid'),'off') && strcmp(get(gca,'YGrid'),'off'));
print(f,fullfile(out,[name '.pdf']),'-dpdf','-painters');
print(f,fullfile(out,[name '.png']),'-dpng','-painters','-r420');
close(f);
fprintf('%s\n',name);
end
function label(x,y,txt,sz,align,clr,bold)
if nargin<5,align='center';end
if nargin<6,clr=[.11 .18 .26];end
if nargin<7,bold='normal';end
text(x,y,txt,'HorizontalAlignment',align,'VerticalAlignment','middle','FontSize',sz,'FontName','Arial','FontWeight',bold,'Color',clr,'Interpreter','none');
end
function head(x,y,txt)
label(x,y,txt,9.3,'left',[.09 .16 .25],'bold');
end
function wire(x,y,varargin)
if isempty(varargin),clr=[.14 .22 .30];else,clr=varargin{1};end
line(x,y,'LineWidth',.88,'Color',clr);
end
function dot(x,y)
plot(x,y,'.','MarkerSize',10,'Color',[.14 .22 .30]);
end
function arrow(x1,y1,x2,y2)
wire([x1 x2],[y1 y2]);
a=atan2(y2-y1,x2-x1);h=.9;w=.38;
patch([x2 x2-h*cos(a)-w*sin(a) x2-h*cos(a)+w*sin(a)],[y2 y2-h*sin(a)+w*cos(a) y2-h*sin(a)-w*cos(a)],[.14 .22 .30],'EdgeColor','none');
end
function rect(x,y,w,h,txt,fill,edge,sz)
rectangle('Position',[x y w h],'FaceColor',fill,'EdgeColor',edge,'LineWidth',.83);
if ~isempty(txt),label(x+w/2,y+h/2,txt,sz);end
end
function block(x,y,w,h,txt,kind,sz)
if nargin<7,sz=8.6;end
if kind==1,fill=[.92 .95 .99];e=[.22 .38 .58];else,fill=[.90 .96 .94];e=[.02 .41 .36];end
rect(x,y,w,h,txt,fill,e,sz);
end
function device(out,c)
sheet(26.7);
edge=[.46 .56 .65];white=[1 1 1];
rect(9,3,82,6,'Buried oxide, 145 nm',[.92 .95 .97],edge,9);
rect(9,9,29,4.1,'n+',[.86 .93 .99],c(1,:),9);
rect(9,13.1,29,2.6,'p+',[1 .90 .84],c(3,:),9);
rect(62,9,29,4.1,'p+',[1 .90 .84],c(3,:),9);
rect(62,13.1,29,2.6,'n+',[.86 .93 .99],c(1,:),9);
rect(38,9,24,6.7,'Si channel',[1 .96 .81],edge,9);
rect(9,15.7,82,.74,'',[.86 .91 .94],edge,8);
for j=1:2
    x=38+14.5*(j-1);rect(x,16.44,9.5,4.35,'',c(1,:),c(1,:),9);
    names={'Gd','Gs'};label(x+4.75,18.65,names{j},9,'center',white,'bold');
end
rect(7.4,9,1.6,6.7,'',c(1,:),c(1,:),8);rect(91,9,1.6,6.7,'',c(1,:),c(1,:),8);
rect(9,2.3,82,.7,'',c(1,:),c(1,:),8);
label(4.5,12.4,'D',10);label(95.5,12.4,'S',10);label(50,1.15,'Back electrode B',8.4);
X=[9 38 47.5 52.5 62 91];n={'30 nm','10','5','10','30 nm'};
for j=1:5
    wire([X(j) X(j) X(j+1) X(j+1)],[21.4 22.6 22.6 21.4],edge);
    label((X(j)+X(j+1))/2,24.25,n{j},8);
end
label(94.4,24.25,'nm',8);
label(22,19,'10 nm silicon',8.2);arrow(26,17.8,30,15.3);
label(77,19,'0.8 nm oxide',8.2);arrow(74,17.8,70,16.13);
finish(out,'Fig1');
end
function architecture(out,c)
sheet(29.4);
block(13,15.3,16.5,7.6,{'4-bit adder','Count + input'},1,8.5);
block(36.8,4.6,18.4,7.4,{'Comparator','Sum >= threshold'},1,8.25);
block(60.5,14.9,16.4,8.2,{'Count input','Sum or zero'},2,8.5);
block(60.5,4.1,16.4,7.2,{'Spike input','Flag if enabled'},2,8.3);
block(81.6,14.9,12.5,8.2,{'Count','register'},2,8.5);
block(81.6,4.1,12.5,7.2,{'Spike','register'},2,8.5);
label(.7,17.3,'Input',8.6,'left');arrow(7.5,17.3,13,17.3);
wire([96 96 10 10],[19 26.5 26.5 21.1]);arrow(10,21.1,13,21.1);
label(48,28,'Stored count feedback',8.5);
arrow(29.5,19,60.5,19);label(43,20.7,'Sum',8.5);
wire([33 33],[19 10]);arrow(33,10,36.8,10);dot(33,19);
label(19.5,6.7,'Threshold',8.5,'left');arrow(31,6.7,36.8,6.7);
arrow(55.2,7.7,60.5,7.7);wire([57.6 57.6],[7.7 16.5]);dot(57.6,7.7);arrow(57.6,16.5,60.5,16.5);
label(56,13.8,'Flag',8.2,'right');
arrow(76.9,19,81.6,19);arrow(76.9,7.7,81.6,7.7);
arrow(94.1,19,99,19);dot(96,19);arrow(94.1,7.7,99,7.7);
label(99,20.95,'Q',8.5,'right');label(99,9.4,'Spike',8.5,'right');
label(87.4,24.7,'Rising clock',8.2,'center',c(2,:));
wire([49 78.6 78.6],[1.6 1.6 12.8],c(3,:));arrow(68.7,1.6,68.7,4.1);
wire([78.6 68.7],[12.8 12.8],c(3,:));arrow(68.7,12.8,68.7,14.9);
dot(68.7,1.6);label(47,1.6,'Reset',8.4,'right',c(3,:));
finish(out,'Fig4');
end
function transistorPages(out,sf,mo,c)
for isFed=0:1
    if isFed,src=sf;else,src=mo;end
    sheet(49.7);
    if isFed
        head(2,47.3,'(a) Five-terminal S-FED');
        fed(30,41,'Gs','Gd','B','');
        wire([30 30],[43.3 44.3]);wire([30 30],[38.7 37.7]);
        label(30,45.4,'D',8.2);label(30,36.6,'S',8.2);
        label(57,42.6,'Gate order in the model',9,'left',c(1,:),'bold');
        label(57,39.7,'D, Gs, Gd, S, B',9,'left');
        label(57,36.9,'VBG = 0.6 V,  VDD = 1.2 V',8.5,'left');
    else
        head(2,47.3,'(a) Four-terminal symbols');
        for j=1:2
            x=23+49*(j-1);
            names={'NMOS','PMOS'};mos(x,41,j==2,'G','B','');
            wire([x x],[43.3 44.3]);wire([x x],[38.7 37.7]);
            if j==1,u='D';v='S';else,u='S';v='D';end
            label(x+1,44.3,u,8.2,'left');label(x+1,37.7,v,8.2,'left');
            label(x+10,41,names{j},9,'left',c(1,:),'bold');
        end
    end
    wire([2 98],[34.7 34.7],[.74 .8 .84]);
    head(2,32.6,'(b) Inverter');head(31,32.6,'(c) NAND');head(68,32.6,'(d) NOR');
    gateCircuit(src,isFed,'NOT_GATE',1);
    gateCircuit(src,isFed,'NAND_GATE',2);
    gateCircuit(src,isFed,'NOR_GATE',3);
    if isFed
        label(50,1.45,'Each device has a common back electrode VBG. Upper left gate is Gd, lower left gate is Gs.',8.3);
    else
        label(50,1.45,'PMOS bodies connect to VDD. NMOS bodies connect to ground. Both polarities use the same width.',8.3);
    end
    finish(out,sprintf('FigS%d',5+isFed));
end
end
function gateCircuit(src,isFed,name,kind)
if isFed,tag=name;else,tag=['PTM22_' name];end
body=regexp(src,['subckt ' tag ' \([^\n]*\)([\s\S]*?)ends ' tag],'tokens','once');
rows=regexp(body{1},'(?m)^\s*([XM]\w+) \(([^)]+)\) (\w+)','tokens');
if kind==1
    xy=[13 23;13 11];rail=13;out=17;tail=26;yj=17;
elseif kind==2
    xy=[39 24;55 24;47 14.5;47 7.6];rail=47;out=19.5;tail=64;yj=19.5;
else
    xy=[82 26;82 19;90 10.5;74 10.5];rail=82;out=15;tail=98;yj=15;
    if isFed,xy(3:4,1)=[72.5 91];end
end
assert(size(xy,1)==numel(rows));
yTop=29.8;yBottom=4;
% The wire network is derived from the terminal net names, not image labels.
nets={};ports=zeros(length(rows)*2,2);
names={'vdd','gnd','out','node1'};
for j=1:length(rows)
    row=rows{j};p=strsplit(row{2});x=xy(j,1);y=xy(j,2);
    if isFed
        assert(strcmp(row{3},'SFED_ADE') && strcmp(p{5},'bulk'));
        hi=p{1};lo=p{4};
        fed(x,y,net(p{2}),net(p{3}),'VBG',sprintf('Q%d',j));
    else
        isP=strcmp(row{3},'pmos_lp_22');
        if isP,hi=p{3};lo=p{1};else,hi=p{1};lo=p{3};end
        assert(strcmp(p{4},'vdd')==isP);
        if isP,mark='P';else,mark='N';end
        id=regexp(row{1},'\d+','match','once');
        mos(x,y,isP,net(p{2}),net(p{4}),[mark id]);
    end
    nets{end+1}=hi;nets{end+1}=lo;
    ports(2*j-1,:)=[x y+2.3];ports(2*j,:)=[x y-2.3];
end
assert(all(ismember(nets,names)));
for k=1:length(names)
    idx=find(strcmp(nets,names{k}));if isempty(idx),continue;end
    coords=ports(idx,:);
    if k==1
        yy=yTop;
    elseif k==2
        yy=yBottom;
    elseif k==3
        yy=yj;
    else
        assert(size(coords,1)==2 && coords(1,1)==coords(2,1));
        wire(coords(:,1),coords(:,2));continue;
    end
    for i=1:length(idx)
        wire([coords(i,1) coords(i,1)],[coords(i,2) yy]);
    end
    xx=[coords(:,1);rail];
    if k==3,xx=[xx;tail];end
    wire([min(xx) max(xx)],[yy yy]);
    if numel(idx)>1
        for i=1:numel(idx),dot(coords(i,1),yy);end
        dot(rail,yy);
    end
end
wire([rail-1.7 rail+1.7],[yTop yTop]);label(rail,yTop+1.22,'VDD',8);
ground(rail,yBottom);label(tail+.55,out,'Y',8.5,'left');
end
function val=net(name)
key={'in','in1','in2','gnd','vdd','bulk'};
txt={'A','A','B','0','VDD','VBG'};
i=find(strcmp(key,name));assert(numel(i)==1);val=txt{i};
end
function ground(x,y)
wire([x-1.18 x+1.18],[y y]);wire([x-.76 x+.76],[y-.55 y-.55]);wire([x-.34 x+.34],[y-1.1 y-1.1]);
end
function mos(x,y,p,g,b,id)
clr=[.12 .2 .29];blue=[.1 .27 .47];
wire(x+[0 0 -1.45],y+[2.3 1.22 1.22]);wire(x+[0 0 -1.45],y+[-2.3 -1.22 -1.22]);
wire(x+[-1.45 -1.45],y+[-1.78 1.78]);wire(x+[-2.12 -2.12],y+[-1.64 1.64]);
if p
    a=linspace(0,2*pi,48);
    wire(x-2.55+.43*cos(a),y+.43*sin(a));wire(x+[-4.4 -2.98],[y y]);
    sg=1;
else
    wire(x+[-4.4 -2.12],[y y]);sg=-1;
end
wire(x+[-1.45 3.05],[y y]);
tip=x-1.45+.83*(sg==1);
patch([tip tip-.73*sg tip-.73*sg],[y y+.35 y-.35],clr,'EdgeColor','none');
label(x-4.8,y,g,8,'right',blue);label(x+3.45,y,b,8,'left',blue);
if ~isempty(id),label(x+1.12,y+1.73,id,7.4,'left',clr,'bold');end
end
function fed(x,y,gs,gd,b,id)
blue=[.1 .27 .47];
wire([x x],y+[2.3 1.4]);wire([x x],y+[-2.3 -1.1]);
patch(x+[-1.7 1.7 0],y+[1.4 1.4 -1.1],[1 1 1],'EdgeColor',[.14 .22 .3],'LineWidth',.86);
wire(x+[-1.6 1.6],y+[-1.1 -1.1]);
wire(x+[-2.05 -2.05],y+[-.9 1.23]);wire(x+[-4.3 -2.05],y+[.83 .83]);
wire(x+[-4.3 -2.05],y+[-.51 -.51]);wire(x+[2 2],y+[-.8 1.15]);wire(x+[2 3.6],y+[.15 .15]);
label(x-4.7,y+1.03,gd,7.55,'right',blue);label(x-4.7,y-.88,gs,7.55,'right',blue);
label(x+3.8,y+.15,b,7.45,'left',blue);
if ~isempty(id),label(x+1.65,y+2.1,id,7.4,'left',[.12 .2 .29],'bold');end
end
function logicSheets(out,c)
% Repeated pin labels denote common electrical nets. All logic uses the
% same hierarchy for MOS and for S-FED. Rail pins are implicit here.
sheet(42);
head(2,40,'(a) Exclusive OR from four NAND gates');
gate(18,31.5,13,'NAND 1',{'A','B'},{'n1'});
gate(42,35,13,'NAND 2',{'A','n1'},{'n2'});
gate(42,28,13,'NAND 3',{'B','n1'},{'n3'});
gate(73,31.5,13,'NAND 4',{'n2','n3'},{'Y'});
wire([2 98],[23.5 23.5],[.74 .8 .84]);
head(2,21.3,'(b) Half adder');
gate(18,14,15,'XOR',{'A','B'},{'Sum'});
gate(18,6.5,15,'NAND',{'A','B'},{'n'});
gate(54,6.5,15,'NOT',{'n'},{'Carry'});
label(56,14.5,'Sum = A XOR B',9,'left',c(1,:));
label(56,11.6,'Carry = A AND B',9,'left',c(1,:));
finish(out,'FigS7');
sheet(43);
head(2,40.7,'(a) Full adder');
gate(13,33,19,'Half adder 1',{'A','B'},{'s1','c1'});
gate(50,33,19,'Half adder 2',{'s1','Cin'},{'Sum','c2'});
gate(50,24.8,15,'NOR',{'c1','c2'},{'n'});
gate(77,24.8,10,'NOT',{'n'},{'Cout'});
wire([2 98],[20.5 20.5],[.74 .8 .84]);
head(2,18.3,'(b) Four-bit ripple-carry adder');
for j=0:3
    x=11+22*j;
    block(x,6.2,15,5.5,['Full adder ' num2str(j)],1,8.5);
    for v=0:1
        a=x+4.3+v*6.4;arrow(a,14.7,a,11.7);
        if v==0,txt=['A' num2str(j)];else,txt=['B' num2str(j)];end
        label(a,15.9,txt,8);
    end
    arrow(x+7.5,6.2,x+7.5,3.3);label(x+7.5,2.2,['S' num2str(j)],8);
    if j<3
        arrow(x+15,8.95,x+22,8.95);
        label(x+18.5,10.5,['c' num2str(j+1)],8);
    end
end
arrow(2,8.95,11,8.95);label(5.5,10.5,'Cin',8);arrow(92,8.95,99,8.95);label(95,10.5,'Cout',8);
finish(out,'FigS8');
sheet(57);
head(2,55,'(a) Bit equality and prefix terms');
gate(13,48,10,'XOR',{'Ai','Bi'},{'xi'});
gate(37,48,10,'NOT',{'xi'},{'ei'});
gate(65,48,13,'AND',{'e3','e2'},{'e32'});
gate(13,40,10,'AND',{'e1','e0'},{'e10'});
gate(37,40,10,'AND',{'e32','e1'},{'e321'});
gate(65,40,13,'AND',{'e32','e10'},{'eq'});
wire([2 98],[35.3 35.3],[.74 .8 .84]);
head(2,33,'(b) Most-significant-bit priority');
lab={'1','e3','e32','e321'};
for j=0:3
    b=3-j;y=27.1-6.6*j;
    k=num2str(b);
    gate(12,y,14,'Greater',{lab{j+1},['A' k],['nB' k]},{['t' k]});
    gate(47,y,14,'Less',{lab{j+1},['nA' k],['B' k]},{['l' k]});
    label(79,y,['Bit ' k],8.5,'left',c(1,:),'bold');
end
label(50,2.3,'gt = t3 OR t2 OR t1 OR t0     |     lt = l3 OR l2 OR l1 OR l0',8.6);
finish(out,'FigS9');
sheet(55);
head(2,53,'(a) Input and clock inversion');
gate(15,47,12,'NOT',{'D'},{'d_b'});
gate(56,47,12,'NOT',{'CLK'},{'clk_b'});
wire([2 98],[42.2 42.2],[.74 .8 .84]);
head(2,40.2,'(b) First latch, transparent while CLK is low');
gate(15,33.8,12,'NAND',{'D','clk_b'},{'s1'});
gate(15,26.8,12,'NAND',{'d_b','clk_b'},{'r1'});
gate(55,33.8,12,'NAND',{'s1','m_qb'},{'m_q'});
gate(55,26.8,12,'NAND',{'r1','m_q'},{'m_qb'});
label(83,30.3,{'Cross-coupled','first latch'},8.3,'left',c(1,:));
wire([2 98],[21.6 21.6],[.74 .8 .84]);
head(2,19.6,'(c) Second latch, transparent while CLK is high');
gate(15,13,12,'NAND',{'m_q','CLK'},{'s2'});
gate(15,6,12,'NAND',{'m_qb','CLK'},{'r2'});
gate(55,13,12,'NAND',{'s2','qb'},{'q'});
gate(55,6,12,'NAND',{'r2','q'},{'qb'});
label(83,9.5,{'Cross-coupled','output latch'},8.3,'left',c(1,:));
finish(out,'FigS10');
sheet(51);
head(2,49,'(a) Threshold decision and register inputs');
gate(12,42,12,'NOR',{'gt','eq'},{'ge_n'});
gate(46,42,12,'NOT',{'ge_n'},{'ge'});
gate(12,34.4,12,'NOR',{'ge_n','rst'},{'fire_d'});
gate(46,34.4,12,'NOR',{'ge','rst'},{'keep_sum'});
wire([2 98],[29.3 29.3],[.74 .8 .84]);
head(2,27.2,'(b) Counter path for bit i');
gate(14,20.3,10,'NAND',{'si','keep_sum'},{'zi'});
gate(35,20.3,9,'NOT',{'zi'},{'di'});
gate(54,20.3,10,'DFF',{'di','clk'},{'statei','qbi'});
gate(82,20.3,9,'NOR',{'qbi','rst'},{'qi'});
wire([2 98],[15.2 15.2],[.74 .8 .84]);
head(2,13.1,'(c) Spike path and output enable');
gate(12,6.5,10,'DFF',{'fire_d','clk'},{'fire_q','fire_qb'});
gate(42,6.5,9,'NOT',{'rst'},{'rst_n'});
gate(65,6.5,10,'NAND',{'fire_q','rst_n'},{});
wire([75 88],[6.5 6.5]);label(81.5,8.5,'spike_n',7.7,'center',c(1,:));
gate(88,6.5,8,'NOT',{},{});
wire([96 98 98],[6.5 6.5 2.8]);label(97,2.8,'spike_out',7.9,'right',c(1,:));
finish(out,'FigS11');
end
function gate(x,y,w,name,ins,outs)
h=5.6;
if numel(ins)==3,h=6.15;end
block(x,y-h/2,w,h,name,1,8.4);
clr=[.09 .24 .42];
for j=1:numel(ins)
    v=y+(numel(ins)+1-2*j)*1.05;
    wire([x-2.3 x],[v v]);label(x-2.8,v,ins{j},7.8,'right',clr);
end
for j=1:numel(outs)
    v=y+(numel(outs)+1-2*j)*1.05;
    wire([x+w x+w+2.3],[v v]);label(x+w+2.8,v,outs{j},7.8,'left',clr);
end
end
function benchSheets(out,c)
sheet(56);
for j=1:2
    y=40.7-(j-1)*26.8;
    if j==1
        head(2,y+12.5,'(a) CMOS testbench');
        name='CMOS neuron';v='0.95 V';term='Body ties in cells';
    else
        head(2,y+12.5,'(b) S-FED testbench');
        name='S-FED neuron';v='1.2 V';term='Bulk = 0.6 V';
    end
    block(38,y-8.5,25,16.5,{name,'4-bit IF with reset'},2,9);
    names={'Clock','Input','Reset'};ports={'clk','spike_in','rst'};
    for k=1:3
        yy=y+5.5-5.5*(k-1);
        block(4,yy-1.85,15,3.7,names{k},1,8.4);
        arrow(19,yy,38,yy);label(36.8,yy+1.3,ports{k},7.8,'right');
    end
    wire([43 43],[y+8 y+10]);label(43,y+11.2,['VDD ' v],8.1);
    wire([59 59],[y+8 y+10]);label(59,y+11.2,'Ground',8.1);
    if j==2,wire([44 44],[y-8.5 y-10]);end
    label(44,y-11.3,term,8,'center',c(1,:));
    wire([54 54],[y-8.5 y-11.5]);wire([54 65],[y-11.5 y-11.5]);label(67,y-11.5,['t1, t0 = ' v],8,'left');
    wire([60 60],[y-8.5 y-9]);wire([60 65],[y-9 y-9]);label(67,y-8.9,'t3, t2 = 0 V',8,'left');
    for k=1:2
        yy=y+4.5-8*(k-1);
        arrow(63,yy,81,yy);
        if k==1,txt='q3 ... q0';else,txt='spike_out';end
        label(72,yy+1.5,txt,8.1);
        block(81,yy-2.5,15,5,'Probe',1,8.5);
    end
end
wire([1 99],[27.95 27.95],[.74 .8 .84]);
finish(out,'FigS12');
sheet(47);
head(2,45,'State transition at a rising edge');
block(34,37,32,5,'Read reset, input and stored count',1,8.5);
diamond(50,30,15,5,'Reset high?');
arrow(50,37,50,35);
block(74,27.5,23,5,{'Clear count','Suppress spike'},2,8.5);
arrow(65,30,74,30);label(69,31.5,'Yes',8);
arrow(50,25,50,21.6);label(52.3,23.4,'No',8);
block(34,16.5,32,5.1,'Add input to stored count',1,8.6);
diamond(50,9.8,17,5,'Sum >= threshold?');
arrow(50,16.5,50,14.8);
block(74,6.8,23,6,{'Clear count','Register spike'},2,8.5);
arrow(67,9.8,74,9.8);label(70.5,11.3,'Yes',8);
block(3,6.8,23,6,{'Store sum','Suppress spike'},2,8.5);
arrow(33,9.8,26,9.8);label(29,11.3,'No',8);
label(50,2.1,'All register updates occur on the same rising edge.',8.4);
finish(out,'FigS13');
sheet(49);
head(2,47,'Characterization and validation sequence');
block(4,36,25,7.5,{'Pilot deck','Contact and sign checks'},1,8.6);
block(37,36,26,7.5,{'Optimized deck','8,694 records'},1,8.6);
block(71,36,25,7.5,{'Disjoint voltage sets','Train and hold out'},1,8.6);
arrow(29,39.75,37,39.75);arrow(63,39.75,71,39.75);
block(71,22.8,25,7.5,{'Current and charge','Model card'},2,8.6);
block(37,22.8,26,7.5,{'Stack sweeps','Charge refinement'},2,8.6);
block(4,22.8,25,7.5,{'Withheld biases','Matrix and DC checks'},2,8.6);
arrow(83.5,36,83.5,30.3);arrow(71,26.55,63,26.55);arrow(37,26.55,29,26.55);
block(4,9.5,25,7.5,{'Matched inverter','Transient check'},1,8.6);
block(37,9.5,26,7.5,{'Synchronous neuron','Score every edge'},1,8.6);
block(71,9.5,25,7.5,{'Common 1 GHz run','Supply integration'},1,8.6);
arrow(16.5,22.8,16.5,17);arrow(29,13.25,37,13.25);arrow(63,13.25,71,13.25);
label(50,4.2,'Only successful traces with the same stimulus enter the energy comparison.',8.6);
finish(out,'FigS14');
end
function diamond(x,y,w,h,txt)
patch(x+[0 w 0 -w],y+[h 0 -h 0],[.96 .97 .98],'EdgeColor',[.25 .38 .52],'LineWidth',.9);
label(x,y,txt,8.6);
end
