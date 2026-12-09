#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit7.py — Boucle objet vs réplication arrays sur 310 pas:
première synapse dont g ou Isyn diverge."""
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
NSTEP = 310

# ---------- boucle objet ----------
b2 = gpb.PyBackend(MODEL)
b2.set_params(params)
if b2._model is None:
    b2._model = b2._build_model()
model, dic = b2._model, b2.dic_model
neurons, afferents = model["neuron"], model["afferent"]
synapses, spindles = model["synapse"], model["spindle"]
muscles, mech, gtos = model["muscle"], model["mech"], model["gto"]
dc = dic.get("descending_commands", {})
dt = dic["globals_parameters"]["dt"]
t_go = dic["globals_parameters"].get("I_go_t", 5.0)
s_names = list(synapses.keys())

g_hist = np.zeros((NSTEP, len(s_names)))
isyn_hist = np.zeros((NSTEP, len(s_names)))
for step in range(NSTEP):
    t = step * dt
    for key in ("Flx", "Ext"):
        afferents[key + "Ia"].Vm = 45.0*spindles[key+"Spindle"].Ia - 65.0
        afferents[key + "Ib"].Vm = max(-70.0, min(-70.0 + gtos[key].Ib/5.0, 30.0))
    gamma_freqs = {}
    for mn_name in (n for n in neurons if "Gamma" in n):
        pre = mn_name[:3]
        kind = "GammaDyn" if "Dyn" in mn_name else "GammaStat"
        stim_g = dc["neuron"][mn_name]
        I_set_g = stim_g["I_set"]
        I_go_g = stim_g.get("I_go", 0.0) if t >= t_go else 0.0
        neurons[mn_name].update(0.0, I_set_g, I_go_g, dt)
        I_tot = max(0.0, I_set_g + I_go_g)
        n_exp = b2._gamma_n
        gamma_freqs[pre + kind] = (b2._gamma_freq_sat * I_tot**n_exp /
                                    (I_tot**n_exp + b2._gamma_I50**n_exp))
    for sp_name, sp in spindles.items():
        key = sp_name[:3]
        intra = model["intrafusal"][sp_name]
        intra["Bag1"].gamma_freq = gamma_freqs[key + "GammaDyn"]
        intra["Bag2"].gamma_freq = gamma_freqs[key + "GammaStat"]
        intra["Chain"].gamma_freq = gamma_freqs[key + "GammaStat"]
        sp.update(L=mech.L[key], dt=dt, dL=mech.dL[key], d2L=mech.d2L[key])
    for neuron_name, neur in neurons.items():
        I_inj = sum(synapses[s].Isyn for s in dic["neuron"][neuron_name]["input_synapse"]
                    if s in synapses)
        stim = dc["neuron"][neuron_name]
        I_go = stim.get("I_go", 0.0) if t >= t_go else 0.0
        neur.update(I_inj, stim["I_set"], I_go, dt)
    for si, syn_name in enumerate(s_names):
        syn = synapses[syn_name]
        info = dic["synapse"][syn_name]
        pre = (neurons.get(info["neuron_pre"]) or afferents.get(info["neuron_pre"])
               or spindles.get(info["neuron_pre"]))
        if pre is not None:
            syn.update_g(pre.Vm)
        post = neurons.get(info["neuron_post"]) or afferents.get(info["neuron_post"])
        syn.update_Isyn(syn.g, post.Vm)
        g_hist[step, si] = syn.g
        isyn_hist[step, si] = syn.Isyn
    for muscle_name, mus in muscles.items():
        key = muscle_name[:3]
        mus.update(V=neurons[dic["muscle"][muscle_name]["neuron_pre"]].Vm,
                   dt=dt, L=mech.L[key], dL=mech.dL[key])
    for key, gto in gtos.items():
        gto.update(muscles[key + "Muscle"].T)
    mech.update(F_biceps=muscles["FlxMuscle"].T, F_triceps=muscles["ExtMuscle"].T)

# ---------- réplication arrays (kernel logic en python) ----------
st = jb.extract(gpb.PyBackend(MODEL), params=params)
fp, fs = st['fib_params'].copy(), st['fib_state'].copy()
sp_L0, sp_S = st['sp_L0'], st['sp_S']
sp_ia = st['sp_ia'].copy()
mech_a = st['mech_s'].copy()
vm = st['vm'].copy()
i_set, i_go = st['i_set'], st['i_go']
gamma_idx, fib_map = st['gamma_idx'], st['fib_of_gamma']
t_go_a = st['t_go']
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
mus_pre = st['mus_pre']
gp = st['g_params']
lim = 130.0*math.pi/180.0

g_hist2 = np.zeros_like(g_hist)
isyn_hist2 = np.zeros_like(isyn_hist)
for step in range(NSTEP):
    t = step * dt
    for k in range(2):
        vm[ia_aff_idx[k]] = 45.0*sp_ia[k] - 65.0
        vm[ib_aff_idx[k]] = max(-70.0, min(-70.0 + gs[k,2]/5.0, 30.0))
    for gi in range(4):
        ni = gamma_idx[gi]
        ig = i_go[ni] if t >= t_go_a else 0.0
        i_tot = i_set[ni] + ig
        vm[ni] += ((i_tot*rm_n[ni] - vm[ni] + v_rest[ni])/tau_n[ni])*dt
        i_eff = max(0.0, i_tot)
        freq = g_freq_sat*math.pow(i_eff, g_n_exp)/(math.pow(i_eff, g_n_exp)
                                                    + math.pow(g_I50, g_n_exp))
        for fi in range(2):
            frow = fib_map[gi, fi]
            if frow >= 0:
                fs[frow, 3] = freq
    for si in range(2):
        L = mech_a[12+si]/sp_L0[si]; dL = mech_a[8+si]/sp_L0[si]
        d2L = mech_a[10+si]/sp_L0[si]
        dyn_ia = bag2_ia = chain_ia = 0.0
        for fi in range(3):
            row = si*3 + fi
            Ksr=fp[row,0]; Kpr=fp[row,1]; tau_f=fp[row,2]
            beta=fp[row,3]; beta_dyn=fp[row,4]; beta_stat=fp[row,5]
            L0pr=fp[row,6]; L0sr=fp[row,7]; Lnsr=fp[row,8]
            G=fp[row,9]; M=fp[row,10]; F_gamma=fp[row,12]
            C_short=fp[row,13]; C_len=fp[row,14]
            p_f=fp[row,16]; f2a=fp[row,17]
            gf = fs[row,3]
            if tau_f == 0.0:
                f_g = math.pow(gf,p_f)/(math.pow(gf,p_f)+math.pow(f2a,p_f))
                fs[row,2] = f_g
            else:
                dfg = (math.pow(gf,p_f)/(math.pow(gf,p_f)+math.pow(f2a,p_f))
                       - fs[row,2])/tau_f
                fs[row,2] += dfg*dt
                f_g = fs[row,2]
            B = beta + beta_dyn*f_g + beta_stat*f_g
            T = fs[row,0]; dT = fs[row,1]
            C = C_short if dL < 0.0 else C_len
            d2T = (Ksr/M)*(C*B*(dL - dT/Ksr)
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
        i_inj = 0.0
        for j in range(n_in[ni]):
            sj = inputs[ni, j]
            if sj >= 0:
                i_inj += s_Isyn[sj]
        ig = i_go[ni] if t >= t_go_a else 0.0
        i_tot = i_inj + i_set[ni] + ig
        vm[ni] += ((i_tot*rm_n[ni] - vm[ni] + v_rest[ni])/tau_n[ni])*dt
    for si in range(len(s_Veq)):
        v_pre = vm[s_pre[si]]
        g = 0.0
        if v_pre > s_thr[si]:
            g = s_gmax[si] if v_pre > s_sat[si] else \
                s_gmax[si]*(v_pre - s_thr[si])/(s_sat[si] - s_thr[si])
        s_g[si] = g
        s_Isyn[si] = g*(-vm[s_post[si]] + s_Veq[si])
        g_hist2[step, si] = g
        isyn_hist2[step, si] = s_Isyn[si]
    for ki in range(2):
        V = vm[mus_pre[ki]]
        B,Kpe,Kse = mp[ki,0], mp[ki,1], mp[ki,2]
        mat,steep,x_off = mp[ki,3], mp[ki,4], mp[ki,5]
        y_off,L_rest,L_width = mp[ki,6], mp[ki,7], mp[ki,8]
        L = mech_a[12+ki]
        A = mat/(1.0+math.exp(steep*(x_off - V/1000.0))) + y_off
        A = max(0.0, min(A, 400.0))
        A *= 1.0 - ((L - L_rest)**2/(L_width**2))
        T = ms[ki,0]
        T += (Kse/B*(B*mech_a[8+ki] - (1.0+Kpe/Kse)*T + A))*dt
        ms[ki,0] = max(T, 0.0); ms[ki,1] = A
    for ki in range(2):
        T = ms[ki,0]
        T_ref,Ib_ref,a_exp,T_norm = gp[ki,0], gp[ki,1], gp[ki,4], gp[ki,5]
        Ib_max,k_burst = gp[ki,8], gp[ki,9]
        Ib_ss = Ib_ref*max(T,0.0)/T_ref
        B_eff = math.pow(max(T,1e-6)/T_norm, a_exp)
        tau_dyn = 0.45/max(B_eff, 1e-6)
        dTdt = max(-2000.0, min(2000.0, (T - gs[ki,1])/dt))
        burst = k_burst*max(dTdt, 0.0)
        gs[ki,0] += dt*((burst - gs[ki,0])/max(tau_dyn, 1e-6))
        gs[ki,1] = T
        gs[ki,2] = min(max(Ib_ss + gs[ki,0], 0.0), Ib_max)
    r_poulie, inertie = mech_a[0], mech_a[1]
    couple = ms[0,0]*r_poulie - ms[1,0]*r_poulie
    a = r_poulie*couple/inertie
    mech_a[7] = a; mech_a[10] = -a; mech_a[11] = a
    mech_a[5] += dt*a; mech_a[8] = -mech_a[5]; mech_a[9] = mech_a[5]
    mech_a[4] += dt*mech_a[5]
    mech_a[12] = mech_a[2] - mech_a[4]; mech_a[13] = mech_a[3] + mech_a[4]
    alpha = mech_a[4]/r_poulie
    if alpha > lim: alpha = lim; mech_a[5] = 0.0; mech_a[7] = 0.0
    elif alpha < 0.0: alpha = 0.0; mech_a[5] = 0.0; mech_a[7] = 0.0
    mech_a[6] = alpha

# ---------- comparaison ----------
for step in range(NSTEP):
    dg = np.abs(g_hist[step] - g_hist2[step])
    di = np.abs(isyn_hist[step] - isyn_hist2[step])
    if dg.max() > 1e-12 or di.max() > 1e-12:
        si = int(np.argmax(np.maximum(dg, di)))
        print(f"première divergence: pas {step} synapse {s_names[si]}")
        print(f"  g: objet={g_hist[step,si]!r} arrays={g_hist2[step,si]!r}")
        print(f"  Isyn: objet={isyn_hist[step,si]!r} arrays={isyn_hist2[step,si]!r}")
        pre = dic['synapse'][s_names[si]]['neuron_pre']
        post = dic['synapse'][s_names[si]]['neuron_post']
        idx_pre = st['n_names'].index(pre) if pre in st['n_names'] else None
        print(f"  pre={pre} post={post}")
        break
else:
    print("aucune divergence g/Isyn sur", NSTEP, "pas")
