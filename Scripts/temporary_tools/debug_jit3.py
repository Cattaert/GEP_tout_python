#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit3.py — Réplication Python pur des 3 premiers pas du kernel,
comparée au backend, pour isoler bug de logique vs bug numba."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

b = gpb.PyBackend(MODEL)
b.set_params(params)
traj_ref = b.run(collect_all_neurons=True)

st = jb.extract(gpb.PyBackend(MODEL), params=params)
fp, fs = st['fib_params'].copy(), st['fib_state'].copy()
sp_L0, sp_S = st['sp_L0'], st['sp_S']
sp_ia = st['sp_ia'].copy()
mech = st['mech_s'].copy()
vm = st['vm'].copy()
i_set, i_go = st['i_set'], st['i_go']
gamma_idx, fib_map = st['gamma_idx'], st['fib_of_gamma']
dt, t_go = st['dt'], st['t_go']
ms = st['m_state'].copy()
gs = st['g_state'].copy()
n_n = len(st['n_names'])
is_aff, tau_n, rm_n, v_rest = st['is_aff'], st['tau_n'], st['rm_n'], st['v_rest']
inputs, n_in = st['inputs'], st['n_in']
s_g = st['s_g'].copy(); s_Isyn = st['s_Isyn'].copy()
s_Veq, s_gmax, s_thr, s_sat = st['s_Veq'], st['s_gmax'], st['s_thr'], st['s_sat']
s_pre, s_post = st['s_pre'], st['s_post']
mp = st['m_params']
ia_aff_idx, ib_aff_idx = st['ia_aff_idx'], st['ib_aff_idx']
g_freq_sat, g_I50, g_n_exp = st['gamma_freq_sat'], st['gamma_I50'], st['gamma_n']
lim = 130.0 * math.pi / 180.0

for step in range(4):
    t = step * dt
    for k in range(2):
        vm[ia_aff_idx[k]] = 45.0 * sp_ia[k] - 65.0
        v = -70.0 + gs[k, 2] / 5.0
        vm[ib_aff_idx[k]] = max(-70.0, min(v, 30.0))
    for gi in range(4):
        ni = gamma_idx[gi]
        ig = i_go[ni] if t >= t_go else 0.0
        i_tot = i_set[ni] + ig
        vm[ni] += ((i_tot * rm_n[ni] - vm[ni] + v_rest[ni]) / tau_n[ni]) * dt
        i_eff = max(0.0, i_tot)
        freq = g_freq_sat * math.pow(i_eff, g_n_exp) / \
            (math.pow(i_eff, g_n_exp) + math.pow(g_I50, g_n_exp))
        for fi in range(2):
            frow = fib_map[gi, fi]
            if frow >= 0:
                fs[frow, 3] = freq
    for si in range(2):
        L = mech[12 + si] / sp_L0[si]
        dL = mech[8 + si] / sp_L0[si]
        d2L = mech[10 + si] / sp_L0[si]
        dyn_ia = bag2_ia = chain_ia = 0.0
        for fi in range(3):
            row = si * 3 + fi
            Ksr = fp[row,0]; Kpr = fp[row,1]; tau_f = fp[row,2]
            beta = fp[row,3]; beta_dyn = fp[row,4]; beta_stat = fp[row,5]
            L0pr = fp[row,6]; L0sr = fp[row,7]; Lnsr = fp[row,8]
            G = fp[row,9]; M = fp[row,10]; F_gamma = fp[row,12]
            C_short = fp[row,13]; C_len = fp[row,14]
            p_f = fp[row,16]; f2a = fp[row,17]
            gf = fs[row, 3]
            if tau_f == 0.0:
                f_g = math.pow(gf,p_f)/(math.pow(gf,p_f)+math.pow(f2a,p_f))
                fs[row, 2] = f_g
            else:
                dfg = (math.pow(gf,p_f)/(math.pow(gf,p_f)+math.pow(f2a,p_f))
                       - fs[row,2]) / tau_f
                fs[row, 2] += dfg * dt
                f_g = fs[row, 2]
            B = beta + beta_dyn*f_g + beta_stat*f_g
            T = fs[row,0]; dT = fs[row,1]
            C = C_short if dL < 0.0 else C_len
            d2T = (Ksr/M)*(C*B*(dL - T/Ksr)
                           + Kpr*(L - L0sr - T/Ksr - L0pr)
                           + M*d2L + F_gamma*f_g - T)
            dT += dt*d2T; T += dt*dT
            fs[row,0] = T; fs[row,1] = dT
            ia_c = G*(T/Ksr - (Lnsr - L0sr))
            if fi == 0: dyn_ia = ia_c
            elif fi == 1: bag2_ia = ia_c
            else: chain_ia = ia_c
        stat_ia = bag2_ia + chain_ia
        sp_ia[si] = (stat_ia + sp_S[si]*dyn_ia) if stat_ia > dyn_ia \
            else (dyn_ia + sp_S[si]*stat_ia)
    for ni in range(n_n):
        if is_aff[ni] == 1: continue
        i_inj = sum(s_Isyn[inputs[ni, j]] for j in range(n_in[ni])
                    if inputs[ni, j] >= 0)
        ig = i_go[ni] if t >= t_go else 0.0
        i_tot = i_inj + i_set[ni] + ig
        vm[ni] += ((i_tot*rm_n[ni] - vm[ni] + v_rest[ni]) / tau_n[ni]) * dt
    for si in range(len(s_Veq)):
        v_pre = vm[s_pre[si]]
        g = 0.0
        if v_pre > s_thr[si]:
            g = s_gmax[si] if v_pre > s_sat[si] else \
                s_gmax[si]*(v_pre - s_thr[si])/(s_sat[si] - s_thr[si])
        s_g[si] = g
        s_Isyn[si] = g * (-vm[s_post[si]] + s_Veq[si])
    for ki in range(2):
        V = vm[st['mus_pre'][ki]]
        B, Kpe, Kse = mp[ki,0], mp[ki,1], mp[ki,2]
        mat, steep, x_off = mp[ki,3], mp[ki,4], mp[ki,5]
        y_off, L_rest, L_width = mp[ki,6], mp[ki,7], mp[ki,8]
        L = mech[12 + ki]
        A = mat/(1.0 + math.exp(steep*(x_off - V/1000.0))) + y_off
        A = max(0.0, min(A, 400.0))
        A *= 1.0 - ((L - L_rest)**2 / (L_width**2))
        T = ms[ki,0]
        T += (Kse/B*(B*mech[8+ki] - (1.0+Kpe/Kse)*T + A))*dt
        ms[ki,0] = max(T, 0.0); ms[ki,1] = A
    for ki in range(2):
        T = ms[ki,0]
        T_ref, Ib_ref, a_exp, T_norm = (gp_ := st['g_params'])[ki,0], gp_[ki,1], gp_[ki,4], gp_[ki,5]
        Ib_max, k_burst = gp_[ki,8], gp_[ki,9]
        Ib_ss = Ib_ref*max(T,0.0)/T_ref
        B_eff = math.pow(max(T,1e-6)/T_norm, a_exp)
        tau_dyn = 0.45/max(B_eff, 1e-6)
        dTdt = max(-2000.0, min(2000.0, (T - gs[ki,1])/dt))
        burst = k_burst*max(dTdt, 0.0)
        gs[ki,0] += dt*((burst - gs[ki,0])/max(tau_dyn, 1e-6))
        gs[ki,1] = T
        gs[ki,2] = min(max(Ib_ss + gs[ki,0], 0.0), Ib_max)
    r_poulie, inertie = mech[0], mech[1]
    couple = ms[0,0]*r_poulie - ms[1,0]*r_poulie
    a = r_poulie*couple/inertie
    mech[7] = a; mech[10] = -a; mech[11] = a
    mech[5] += dt*a; mech[8] = -mech[5]; mech[9] = mech[5]
    mech[4] += dt*mech[5]
    mech[12] = mech[2] - mech[4]; mech[13] = mech[3] + mech[4]
    alpha = mech[4]/r_poulie
    if alpha > lim: alpha = lim; mech[5] = 0.0; mech[7] = 0.0
    elif alpha < 0.0: alpha = 0.0; mech[5] = 0.0; mech[7] = 0.0
    mech[6] = alpha
    # comparaison
    ia_vm = 45.0*sp_ia[0] - 65.0
    ref_ia = traj_ref['ia']['FlxSpindle'][step]
    ref_vmn = traj_ref['vm_all']['FlxIa'][step]
    print(f"pas {step}: Ia_spindle python={ia_vm!r}")
    print(f"          ref           ={ref_ia!r}  diff={ia_vm-ref_ia:.3g}")
    print(f"  fs[0] (bag1 Flx): T={fs[0,0]!r} dT={fs[0,1]!r} "
          f"f_gamma={fs[0,2]!r} gf={fs[0,3]!r}")
    print(f"  mech: v={mech[5]!r} a={mech[7]!r} dL={mech[8]!r} d2L={mech[10]!r} "
          f"L={mech[12]!r} disp={mech[4]!r}")
    print(f"  ms: T_Flx={ms[0,0]!r} A_Flx={ms[0,1]!r} "
          f"vm_PotFlx={vm[st['mus_pre'][0]]!r}")
    if step >= 1:
        break
