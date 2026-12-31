"""Verify the exported coefficient card and compare against withheld ATLAS rows."""
import re
from pathlib import Path
import numpy as np
from fit import evaluate, VREF, CURRENT_OFFSET, CURRENT_SCALE, CAP, Q_SCALE

ROOT = Path(__file__).resolve().parents[1] / "S-FED/SFED_Model/v3"


def read_card():
    source=(ROOT/"SFED.va").read_text()
    card=(ROOT/"SFED_25nm.scs").read_text()
    pairs=re.findall(r"\b(\w+)=([+\-0-9.eE]+)",card)
    params={k:float(v) for k,v in pairs}
    names=re.findall(r"parameter real (\w+) =",source)
    names.remove('sfed_mult')
    assert len(params)==len(pairs)==len(names) and set(names)==set(params)
    assert "model SFED_ADE sfed_core" in card and "module sfed_core(d, gs, gd, s, b)" in source
    for name,value in [("vref",VREF),("qscale",Q_SCALE*1e-15),("log_offset",CURRENT_OFFSET),
                       ("log_scale",CURRENT_SCALE),("log_limit",CAP)]:
        assert params[name]==value
    def read_net(prefix,outputs):
        def read_layer(tag,inputs):
            count = len([s for s in names if re.fullmatch(tag+r"_\d+_b",s)])
            kernel = np.array([[params[f"{tag}_{j:02d}_w{i:02d}"] for j in range(count)]
                               for i in range(inputs)])
            bias = np.array([params[f"{tag}_{j:02d}_b"] for j in range(count)])
            return kernel, bias
        a,b = read_layer(prefix+"a",4)
        d,e = read_layer(prefix+"b",a.shape[1])
        def output_weights(label,count):
            return np.array([[params[f"{prefix}out{j}_{label}{i:02d}"] for j in range(outputs)]
                             for i in range(count)])
        f,linear = output_weights("h",d.shape[1]),output_weights("x",4)
        offset = np.array([params[f"{prefix}out{j}_b"] for j in range(outputs)])
        return [a,b,d,e,f,linear,offset]
    wi,wq,bulk = read_net("i",1),read_net("q",3),np.array([params[f"cback{i}"] for i in range(4)])
    return wi,wq,bulk


def verify_derivatives(x,params):
    i,g,q,c=evaluate(x,*params)
    assert np.max(abs(q.sum(axis=1)))<1e-12
    assert np.max(abs(c.sum(axis=1)))<1e-12 and np.max(abs(c.sum(axis=2)))<1e-12
    assert np.max(abs(g.sum(axis=1)))<1e-12
    for index in range(5):
        perturb=np.zeros(4)
        if index==4:
            perturb[:]=-1
        else:
            perturb[index]=1
        delta=1e-6
        left=evaluate(x-delta*perturb/VREF,*params)
        right=evaluate(x+delta*perturb/VREF,*params)
        g_fd=(right[0]-left[0])/(2*delta)
        c_fd=(right[2]-left[2])/(2*delta)
        np.testing.assert_allclose(g[:,index],g_fd,atol=5e-11,rtol=1e-6)
        np.testing.assert_allclose(c[:,:,index],c_fd,atol=1e-7,rtol=1e-6)
    print("Charge conservation and all five analytic derivative columns passed finite differences")
