#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_spindle.py — Compare le calcul du spindle au pas 0:
objets backend vs arrays extraits vs kernel."""
import sys, os, json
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
if b._model is None:
    b._model = b._build_model()

sp = b._model['spindle']['FlxSpindle']
mech = b._model['mech']
L0 = sp.L0
L = mech.L['Flx'] / L0
dL = mech.dL['Flx'] / L0
d2L = mech.d2L['Flx'] / L0

# gamma_freq attendu au pas 0 (sigmoïde)
dic = b.dic_model
dc = dic.get("descending_commands", {})
I_set = dc['neuron']['FlxGammaDyn']['I_set']
freq_dyn = b._gamma_freq_sat * I_set**2 / (I_set**2 + b._gamma_I50**2)
I_set_s = dc['neuron']['FlxGammaStat']['I_set']
freq_stat = b._gamma_freq_sat * I_set_s**2 / (I_set_s**2 + b._gamma_I50**2)
print(f"gamma_freq attendues: dyn={freq_dyn:.3f} stat={freq_stat:.3f}")

st = jb.extract(gpb.PyBackend(MODEL), params=params)
fp, fs = st['fib_params'], st['fib_state']
print(f"\narrays fibre 0 (Flx bag1): Ksr={fp[0,0]:.4g} L0sr={fp[0,7]:.4g} "
      f"Lnsr={fp[0,8]:.4g} G={fp[0,9]:.4g}")
print(f"état fibre 0: T={fs[0,0]:.4g} dT={fs[0,1]:.4g} f_gamma={fs[0,2]:.4g} "
      f"gamma_freq={fs[0,3]:.4g}")

# calcul objet du pas 0 (sans exécuter run)
sp.dyn_fiber.gamma_freq = freq_dyn
sp.bag2_fiber.gamma_freq = freq_stat
sp.chain_fiber.gamma_freq = freq_stat
sp.update(L=mech.L['Flx'], dt=st['dt'], dL=mech.dL['Flx'], d2L=mech.d2L['Flx'])
print(f"\naprès update objet: Ia={sp.Ia:.6g} pps")
print(f"  dyn_fiber: T={sp.dyn_fiber.T:.6g} dT={sp.dyn_fiber.dT:.6g} "
      f"f_gamma={sp.dyn_fiber.f_gamma:.6g} Ia_contrib={sp.dyn_fiber.Ia_contrib:.6g}")
print(f"  bag2: Ia_contrib={sp.bag2_fiber.Ia_contrib:.6g}")
print(f"  chain: Ia_contrib={sp.chain_fiber.Ia_contrib:.6g}")

# calcul kernel manuel pour la fibre 0 (bag1/dyn), pas 0
row = 0
Ksr, Kpr, tau_f = fp[row,0], fp[row,1], fp[row,2]
beta, beta_dyn, beta_stat = fp[row,3], fp[row,4], fp[row,5]
L0pr, L0sr, Lnsr, G, M = fp[row,6], fp[row,7], fp[row,8], fp[row,9], fp[row,10]
F_gamma, C_short, C_len, a_exp, p_f, f2a = (fp[row,12], fp[row,13],
    fp[row,14], fp[row,15], fp[row,16], fp[row,17])
gf = freq_dyn
if tau_f == 0.0:
    f_g = gf**p_f / (gf**p_f + f2a**p_f)
else:
    f_g = fs[row,2] + ((gf**p_f/(gf**p_f+f2a**p_f) - fs[row,2])/tau_f)*st['dt']
B = beta + beta_dyn*f_g + beta_stat*f_g
T, dT = fs[row,0], fs[row,1]
C = C_short if dL < 0 else C_len
d2T = (Ksr/M)*(C*B*(dL - T/Ksr) + Kpr*(L - L0sr - T/Ksr - L0pr)
               + M*d2L + F_gamma*f_g - T)
dT2 = dT + st['dt']*d2T
T2 = T + st['dt']*dT2
ia_c = G*(T2/Ksr - (Lnsr - L0sr))
print(f"\nkernel manuel fibre 0: T={T2:.6g} dT={dT2:.6g} Ia_contrib={ia_c:.6g}")

# et la valeur du spindle après 1 pas du kernel complet
traj = jb.run_jit(st, collect_every=1)
print(f"\nrun_jit: Ia Flx après pas 0 (raw) = {traj['ia']['FlxSpindle'][0]:.6g}"
      f"  (ref raw attendu ≈ {sp.Ia:.6g})")
