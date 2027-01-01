function check_logic(root)
% Evaluate the actual hierarchical connections as ideal Boolean networks.
% This check is distinct from the analog transient and compact-model tests.
s=fileread(fullfile(root,'S-FED','Spectre','sfed_cells.scs'));
mo=fileread(fullfile(root,'MOS','Spectre','PTM22_gates.scs'));
cells=regexp(s,'subckt (\w+) \(([^\)]+)\)([\s\S]*?)ends \w+','tokens');
for i=1:numel(cells)
    t=cells{i};d.(t{1}).pins=strsplit(t{2});
    d.(t{1}).rows=regexp(t{3},'(?m)^\s*X(\w+) \(([^\)]+)\) (\w+)','tokens');
end
for key={'NOT_GATE','NAND_GATE','NOR_GATE'}
    tag=key{1};
    pos=regexp(mo,['subckt PTM22_' tag ' \([^\n]*\)([\s\S]*?)ends PTM22_' tag],'tokens','once');
    dev=regexp(pos{1},'(?m)^\s*M(\w+) \(([^\)]+)\) (\w+)','tokens');
    u=d.(tag).rows;
    assert(length(u)==length(dev));
    for j=1:numel(u)
        v=u{j};p=strsplit(v{2});m=dev{j};q=strsplit(m{2});
        if strcmp(m{3},'pmos_lp_22')
            assert(isequal(p,{q{3},'gnd',q{2},q{1},'bulk'}) && strcmp(q{4},'vdd'));
        else
            assert(isequal(p,{q{1},q{2},'vdd',q{3},'bulk'}) && strcmp(q{4},'gnd'));
        end
    end
end
[a,b,ci]=ndgrid(0:15,0:15,0:1);
a=a(:);b=b(:);ci=ci(:);
in=struct('cin',ci);
for j=0:3
    in.(sprintf('a%d',j))=bitget(a,j+1);
    in.(sprintf('b%d',j))=bitget(b,j+1);
end
r=compute(d,'RIPPLE_ADDER4',in);
sumout=16*double(r.cout);
for j=0:3,sumout=sumout+2^j*double(r.(sprintf('s%d',j)));end
assert(all(sumout==a+b+ci));
r=compute(d,'COMPARATOR4bit',in);
assert(all(r.gt==(a>b)) && all(r.lt==(a<b)) && all(r.eq==(a==b)));
fprintf('Verified 512 adder and 256 comparator combinations.\n');
[theta,Q,x,R]=ndgrid(1:15,0:14,0:1,0:1);
i=Q<theta;theta=theta(i);Q=Q(i);x=x(i);R=R(i);
in=struct('spike_in',x,'rst',R,'clk',zeros(size(x)));
for j=0:3
    in.(sprintf('state%d',j))=bitget(Q,j+1);
    in.(sprintf('qb%d',j))=1-bitget(Q,j+1);
    in.(sprintf('t%d',j))=bitget(theta,j+1);
end
in.fire_q=zeros(size(x));in.fire_qb=1-in.fire_q;
state=compute(d,'IF_NEURON4bit_SYNC_RST',in);
next=zeros(size(x));
for j=0:3
    next=next+2^j*double(state.(sprintf('d%d',j)));
    assert(all(state.(sprintf('q%d',j))==(bitget(Q,j+1)&~R)));
end
assert(numel(next)==480 && all(next==mod(Q+x,theta).*(1-R)));
assert(all(state.fire_d==((Q+x==theta)&~R)));
in.fire_q=state.fire_d;in.fire_qb=~in.fire_q;
for j=0:3,in.(sprintf('qb%d',j))=1-bitget(next,j+1);end
state=compute(d,'IF_NEURON4bit_SYNC_RST',in);
assert(all(state.spike_out==((Q+x==theta)&~R)));
for j=0:3,assert(all(state.(sprintf('q%d',j))==bitget(next,j+1)));end
fprintf('Verified 480 valid reset, state, threshold and input combinations.\n');
end
function n=compute(d,cellname,n)
n.gnd=0;n.vdd=1;n.bulk=0;
rows=d.(cellname).rows;
for i=1:numel(rows)
    row=rows{i};gate=row{3};ports=strsplit(row{2});
    if strcmp(gate,'DFF'),continue;end
    if strcmp(gate,'NOT_GATE')
        n.(ports{2})=~n.(ports{1});
    elseif strcmp(gate,'NAND_GATE')
        n.(ports{3})=~(n.(ports{1}) & n.(ports{2}));
    elseif strcmp(gate,'NOR_GATE')
        n.(ports{3})=~(n.(ports{1}) | n.(ports{2}));
    else
        target=d.(gate).pins;
        u=struct;
        for j=1:numel(ports)
            if isfield(n,ports{j}),u.(target{j})=n.(ports{j});end
        end
        u=compute(d,gate,u);
        for j=1:numel(ports)
            if isfield(u,target{j}),n.(ports{j})=u.(target{j});end
        end
    end
end
end
