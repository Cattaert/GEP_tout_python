#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pendant la rampe: les Ib oscillent-ils? Nombre de pics, décomposition."""
import sys, os, json, copy, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg
import gep_backend as gpb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]
FS = 1000.0
tn = np.arange(0.0, 6.0, 1.0/FS)

def pics(x, seuil_rel=0.2):
    """Compte les pics au-dessus de seuil_rel*max."""
    s = x.max()
    if s <= 0: return 0
    au_dessus = x > seuil_rel*s
    # comptage des groupes consécutifs
    return int(np.sum(np.diff(au_dessus.astype(int)) == 1)) + (1 if au_dessus[0] else 0)

b0 = gpb.PyBackend(MODEL)
if b0._model is None:
    b0._model = b0._build_model()
gto_params = {k: getattr(b0._model['gto']['Flx'], k)
              for k in ('T_ref','Ib_ref','a','T_norm','Ib_max','k_burst')}
dt = b0.dic_model['globals_parameters']['dt']

def gto_replay(T, k_burst_mult=1.0, dTdt_lissage=1):
    T_ref=gto_params['T_ref']; Ib_ref=gto_params['Ib_ref']
    a_exp=gto_params['a']; T_norm=gto_params['T_norm']
    Ib_max=gto_params['Ib_max']; k_burst=gto_params['k_burst']
    n=len(T); x_dyn=0.0
    Ib=np.zeros(n); Ibss=np.zeros(n); xd=np.zeros(n)
    for i in range(n):
        Ib_ss = Ib_ref*max(T[i],0.0)/T_ref
        B_eff = math.pow(max(T[i],1e-6)/T_norm, a_exp)
        tau_dyn = 0.45/max(B_eff, 1e-6)
        if i >= dTdt_lissage:
            dTdt = (T[i]-T[i-dTdt_lissage])/(dt*dTdt_lissage)
        else:
            dTdt = 0.0
        dTdt = max(-2000.0, min(2000.0, dTdt))
        burst = k_burst*k_burst_mult*max(dTdt, 0.0)
        x_dyn += dt*((burst - x_dyn)/max(tau_dyn, 1e-6))
        Ib[i] = min(max(Ib_ss + x_dyn, 0.0), Ib_max)
        Ibss[i] = Ib_ss; xd[i] = x_dyn
    return Ib, Ibss, xd

for ampl, vitesse in ((40.0, 30.0), (100.0, 300.0)):
    traj = rg.sim_servo(copy.deepcopy(p0), MODEL, ampl, vitesse, t_start=1.0)
    t = traj['time']
    fin = 1.0 + ampl/vitesse
    masq_t = (t >= 0.9) & (t <= fin + 1.0)
    print(f"\n===== rampe {ampl:.0f}° à {vitesse:.0f}°/s (fenêtre 0.9-{fin+1:.1f}s) =====")
    for muscle in ('Flx', 'Ext'):
        T = traj['muscles'][muscle+'Muscle']
        Ib = traj['ib'][muscle]
        Tr = np.interp(tn, t, T); Ir = np.interp(tn, t, Ib)
        masq = (tn >= 0.9) & (tn <= fin + 1.0)
        Tw, Iw = Tr[masq], Ir[masq]
        n_pics_T = pics(Tw); n_pics_Ib = pics(Iw)
        print(f"  {muscle}: T max={Tw.max():6.2f} N ({n_pics_T} pics) | "
              f"Ib max={Iw.max():6.1f} pps ({n_pics_Ib} pics) | "
              f"Ib fin={Iw[-50:].mean():6.2f} pps")
        # décomposition du GTO depuis T
        Ib_ref_r, Ibss_r, xd_r = gto_replay(Tr)
        print(f"      replay GTO: Ib ptp={np.ptp(Ib_ref_r[masq]):7.2f} | "
              f"Ib_ss ptp={np.ptp(Ibss_r[masq]):7.2f} | "
              f"x_dyn ptp={np.ptp(xd_r[masq]):7.2f} | "
              f"sans burst: Ib ptp={np.ptp(gto_replay(Tr, 0.0)[0][masq]):7.2f}")
