"""Reproduce the fixed-device validation, circuit timing and supply integrals."""
from pathlib import Path
import numpy as np
import pandas as pd
from card import read_card, verify_derivatives
from fit import data, evaluate

BASE = Path(__file__).resolve().parent / "data"
PINS = ("gd", "gs", "d", "s", "b")


def read(name):
    return pd.read_csv(BASE / name, float_precision="round_trip")


def rms(values):
    return np.sqrt(np.mean(np.asarray(values)**2))


def matrix(table, prefix):
    return table[[f"{prefix}_C_{a}_{b}_fF" for a in PINS for b in PINS]].to_numpy().reshape(-1,5,5)


def device():
    params = read_card()
    a = read("atlas_operating_points.csv.gz")
    low = a[a.frequency_Hz == 1e6]
    train = low[low.fit_role == "train"]
    held = low[(low.fit_role == "validation") & (low.requested == 1)]
    keys = ["gate_V", "well_V", "drain_V", "source_V", "bulk_V"]
    assert len(held) == 1248 and len(train) == 6171
    assert not held.duplicated(keys).any() and held.merge(train, on=keys).empty
    print("Sample counts", a.groupby(["frequency_Hz","requested"]).size().to_dict())
    print("Reverse requested",len(low[(low.requested==1) & (low.V_d_s_V<0)]))
    x, ref, vd, gs, cs = data(held)
    pred, slopes, charges, caps = evaluate(x,*params)
    verify_derivatives(x,params)
    active = abs(ref)>1e-6
    print("Held out",len(held),"Id RMSE (uA)",rms(pred-ref)*1e6,"peak (uA)",max(abs(pred-ref))*1e6)
    print("Above 1 uA",sum(active),"absolute error percentiles",np.percentile(abs(pred[active]/ref[active]-1)*100,[50,95]))
    print("C RMSE (fF)",rms(caps-cs),"Gdd RMSE (uS)",rms(slopes[:,2]-gs[:,2])*1e6)
    print("Measured and fitted negative Gdd",sum(gs[:,2]<-1e-8),sum(slopes[:,2]<-1e-8))
    print("Minimum gate capacitances (fF)",np.min(caps[:,0,0]),np.min(caps[:,1,1]))
    print("Reverse-only and forward-only error (uA)",rms((pred-ref)[vd<0])*1e6,rms((pred-ref)[vd>0])*1e6)
    print("Held-out C self RMSE (fF)",np.sqrt(np.mean((caps-cs)**2,axis=0)).diagonal())
    print("Max row, column sums (fF)",abs(caps.sum(1)).max(),abs(caps.sum(2)).max())
    pairs=low.merge(a[a.frequency_Hz==1e9],on=keys+["sweep"])
    columns=[k for k in a if k.startswith("C_")]
    print("AC matched points",len(pairs),"max C difference (F)",max(abs(pairs[k+"_x"]-pairs[k+"_y"]).max() for k in columns))
    stack=read("stack.csv")
    xx=(stack[[p+"_V" for p in PINS[:4]]].to_numpy()-stack.b_V.to_numpy()[:,None])/.6
    fit=evaluate(xx,*params)[3]
    for tag in stack.v3_fit_role.unique():
        sel=stack.v3_fit_role==tag
        refc=matrix(stack,"atlas")[sel]
        print("Stack",tag,sum(sel),"C RMSE v2, v3 (fF)",rms(matrix(stack,"v2")[sel]-refc),rms(fit[sel]-refc))
    dc=read("dc.csv")
    xd=(dc[["gd_V","gs_V","Vd_V","Vs_V"]].to_numpy()-dc.Vb_V.to_numpy()[:,None])/.6
    approx=evaluate(xd,*params)[0]
    print("Max difference card vs Spectre v2 (A)",max(abs(approx-dc.cadence_v2_Id_A)))
    for mode,part in dc[dc.atlas_value=="direct"].groupby("mode"):
        last=part.iloc[-1]
        print("DC",mode,len(part),last.atlas_Id_A,last.cadence_v2_Id_A,100*(last.cadence_v2_Id_A/last.atlas_Id_A-1),"RMSE (A)",rms(part.cadence_v2_Id_A-part.atlas_Id_A))
    qscv=read("qscv.csv")
    pulse=read("transient.csv")
    for pin,other in [("gate","well"),("well","gate")]:
        for fixed in [.6,1.2]:
            sliced=low[(low.source_V==0)&(low.bulk_V==.6)&(low.drain_V==.6)&(low[other+"_V"]==fixed)]
            curves=[g.drop_duplicates(pin+"_V").sort_values(pin+"_V") for _,g in sliced.groupby("grid")]
            line=max([g for g in curves if g[pin+"_V"].min()==0 and g[pin+"_V"].max()==1.2],key=len)
            ac=np.trapezoid(line[f"C_{pin}_{pin}_F"],line[pin+"_V"])
            ramp=pulse[pulse.ramp==pin]
            ref=qscv[qscv.ramp==pin].dQ_C.iloc[-1] if fixed==.6 else ramp.iloc[np.argmin(abs(ramp.time_s-490e-12))]["dQ_"+pin+"_C"]
            print(pin,fixed,"AC, reference (fC)",ac*1e15,ref*1e15,"relative difference (%)",100*(ac/ref-1))
    return held,pred,stack,fit,dc


def crossings(t,y,level,up=True):
    side=y>=level
    idx=np.flatnonzero((~side[:-1] & side[1:]) if up else (side[:-1] & ~side[1:]))
    return t[idx]+(level-y[idx])*(t[idx+1]-t[idx])/(y[idx+1]-y[idx])


def inverter():
    traces=read("inverter_trace.csv")
    for src,group in traces.groupby("source"):
        t=group.time_s.to_numpy()*1e12
        vin=group.spike_in.to_numpy()
        vout=group.spike_out.to_numpy()
        delays=[crossings(t,vout,.6,not up)[0]-crossings(t,vin,.6,up)[0] for up in (True,False)]
        print("Inverter",src,"fall, rise delays (ps)",delays,"output range (V)",min(vout),max(vout))
    return traces


def neuron(tag, theta=3):
    full_trace = tag.endswith("_1") or theta == 8
    w=read(tag+(".csv.gz" if full_trace else ".csv"))
    sfed=tag.startswith("sfed")
    supply=1.2 if sfed else .95
    mid=supply/2
    t=w.time_s.to_numpy()*1e9
    def edges(pin,up=True,level=mid):
        return crossings(t,w[pin].to_numpy(),level,up)
    clk=edges("clock")
    period=np.median(np.diff(clk))
    assert np.allclose(np.diff(clk),period,rtol=1e-5)
    inputs=edges("spike_in")
    output=edges("spike_out")
    fall=edges("spike_out",False)
    ih=np.interp(clk,t,w.spike_in)>=mid
    n=np.cumsum(ih)
    if "reset" in w:
        assert np.array_equal(np.interp(clk,t,w.reset)>mid,np.arange(len(clk))<3)
    ideal=n%theta
    fire=ih & (ideal==0)
    obs=np.minimum(clk+.8*period,t[-1])
    q=sum((np.interp(obs,t,w["Q"+str(bit)])>=mid)*(2**bit) for bit in range(4))
    high=np.interp(obs,t,w.spike_out)>=mid
    rises=np.array([np.count_nonzero((output>=start)&(output<start+period)) for start in clk])
    firing=rises>0
    match=(ideal==q)&(fire==high)&(rises==fire)
    samples=32 if theta==8 else 17
    assert len(clk)==(68 if theta==8 else 37) and sum(ih)==samples
    assert np.array_equal(np.flatnonzero(ih),np.arange(4,len(clk),2))
    # The threshold-eight record ends during a new pulse, before its sampling edge.
    if theta==8:
        assert len(inputs)==samples+1 and clk[-1]<inputs[-1]<t[-1]<clk[-1]+period
        assert not np.any(output<clk[0])
    else:
        assert len(inputs)==samples
    lead=clk[ih]-inputs[:samples]
    hold=edges("spike_in",False)-clk[ih]
    print(tag,"GHz",round(1/period,4),"threshold",theta,"setup, hold (ps)",np.round([lead.mean()*1000,hold.mean()*1000],3),"match",sum(match),"firings",n[firing],"first counts",q[ih][:5])
    if match.all():
        print("Clock-to-output ps",np.mean(output-clk[fire])*1000)
    if tag.endswith("_1"):
        assert match.all() and len(output)==len(fall)==5
        power=supply*(w.VDD_A+w.VTheta_A)
        if sfed:
            power+=.6*w.VBulk_A
        def integral(a,b):
            grid=np.r_[a,t[(t>a)&(t<b)],b]
            return np.trapezoid(np.interp(grid,t,power),grid)*1e3
        energy=integral(3.75,33.75)
        print("Mean supply power (uW)",energy*1000/30,"energy/spike (pJ)",energy/5,"full (pJ)",integral(0,37))
        print("Intervals (pJ)",[integral(3.75+6*k,9.75+6*k) for k in range(5)])
        print("Pulse width, input delay, reset delay (ps)",1000*np.array([np.mean(fall-output),np.mean(output-inputs[n[fire]-1]),np.mean(edges("Q1",False)-clk[fire])]))
    return locals()


def threshold_eight():
    # Check both the successful sequence and the observed early clears.
    for rate,ghz,first_clear in (("4",4,None),("4p5",4.5,6),("5",5,4)):
        result=neuron("sfed_"+rate+"_theta8",theta=8)
        assert np.isclose(1/result["period"],ghz,rtol=1e-6)
        q,active,ok=result["q"],result["ih"],result["match"]
        if first_clear is None:
            assert ok.all() and np.array_equal(result["n"][result["firing"]],[8,16,24,32])
            assert np.all(q[15::16]==6) and np.all(q[18::16]==0)
            print("Counts after idle edges following inputs 6, 14, 22, 30",q[15::16])
        else:
            j=np.flatnonzero(~ok)[0]
            assert not active[j] and result["n"][j]==first_clear
            assert q[j-1]==first_clear and q[j]==0 and len(result["output"])==0
            print("First mismatch on edge",j+1,"at",round(result["clk"][j],6),"ns, early clear after input",first_clear)


def truth_table():
    count=0
    for theta in range(1,16):
        for state in range(16):
            for spike in range(2):
                for reset in range(2):
                    value=state+spike
                    total=value&15
                    ge=total>=theta
                    fired=ge and not reset
                    next_state=0 if ge or reset else total
                    if state<theta:
                        assert fired==(value==theta and not reset)
                        assert next_state==(0 if reset else value%theta)
                        count+=1
    print("Ideal valid fixed-threshold transitions",count)


if __name__=="__main__":
    device()
    inverter()
    truth_table()
    for tag in ("cmos_1","sfed_1","cmos_2","cmos_3","cmos_4","cmos_9","sfed_5","sfed_6","sfed_7","sfed_8","sfed_9_slow","sfed_9","sfed_10"):
        neuron(tag)
    threshold_eight()
