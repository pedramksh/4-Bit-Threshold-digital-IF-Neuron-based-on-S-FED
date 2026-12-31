"""Evaluate the fitted current and charge equations in SI units, fC and fF."""
import numpy as np

PINS = ("gate", "well", "drain", "source", "bulk")
VREF = 0.6
CAP = np.log(0.1)
CURRENT_SCALE = 8.0
CURRENT_OFFSET = -18.0
Q_SCALE = 0.1


def data(rows):
    v = rows[[p+"_V" for p in PINS]].to_numpy()
    x = (v[:, :4] - v[:, 4:])/VREF
    current = rows.I_drain_A.to_numpy()
    vds = rows.V_d_s_V.to_numpy()
    g = rows[[f"G_drain_{p}_S" for p in PINS]].to_numpy()
    c = rows[[f"C_{p}_{q}_F" for p in PINS for q in PINS]].to_numpy().reshape(-1,5,5)*1e15
    return x, current, vds, g, c


def forward(x, params, save=False):
    a, b, d, e, f, linear, offset = params
    h = np.tanh(x@a+b)
    k = np.tanh(h@d+e)
    y = k@f + x@linear + offset
    dh = (1-h*h)[:,None,:]*a[None,:,:]
    dz = dh@d
    dk = (1-k*k)[:,None,:]*dz
    derivatives = dk@f+linear
    if save:
        return y, derivatives, (h,k,dh,dz,dk)
    return y, derivatives


def evaluate(x, wi, wq, bulk):
    """Return Id in A, its derivatives in S, Q in fC and its derivatives in fF."""
    y, dy = forward(x,wi)
    raw = y[:,0]*CURRENT_SCALE+CURRENT_OFFSET
    delta = raw-CAP
    smooth = np.sqrt(delta**2+1e-6)
    conductance = np.exp(.5*(raw+CAP-smooth))
    current = VREF*(x[:,2]-x[:,3])*conductance
    gm = (current*CURRENT_SCALE*.5*(1-delta/smooth)/VREF)[:,None]*dy[:,:,0]
    gm[:,2]+=conductance
    gm[:,3]-=conductance
    q, d = forward(x,wq)
    charges = np.zeros((len(x),5))
    charges[:,:3] = q*Q_SCALE
    charges[:,4] = x@bulk*VREF
    charges[:,3] = -charges.sum(axis=1)
    cap = np.zeros((len(x),5,5))
    cap[:,:3,:4] = d.transpose(0,2,1)*Q_SCALE/VREF
    cap[:,4,:4] = bulk
    cap[:,3,:4] = -cap[:,:,:4].sum(axis=1)
    cap[:,:,4] = -cap.sum(axis=2)
    return current,np.column_stack((gm,-gm.sum(axis=1))),charges,cap
