#!/usr/bin/env python3
"""Migration du modèle V0.json selon les conventions Daniel (20 oct):
- interneurones Ib: FlxIb/ExtIb -> FlxIbInt/ExtIbInt (homogène avec IaInt)
- 4 nouveaux neurones AFFÉRENTS sans spikes:
    FlxIa/ExtIa  = neurone afférent Ia du spindle (Vm = potentiel du spindle)
    FlxIb/ExtIb  = neurone afférent Ib du GTO (Vm = -70 + Ib/5, comme les Golgi)
- les synapses des organes (spindle/Golgi) partent maintenant des afférents:
    FlxSpindle_FlxX  -> FlxIa_FlxX   (X = Alpha, Pn, IaInt)
    FlxGolgi_FlxX    -> FlxIb_FlxX   (X = IbInt, Pn)
- compatibilité graines: les anciens noms FlxIb*/ExtIb* (interneurones) sont
  redirigés vers FlxIbInt*/ExtIbInt* par alias dans le backend.
Sauvegarde l'ancien V0.json en .bak_afferents."""
import json, shutil, sys

P = 'json/V0.json'
shutil.copy(P, P + '.bak_afferents')
d = json.load(open(P))

NEUR, SYN = d['neuron'], d['synapse']

# ---- 1) renommage interneurones Ib -> IbInt --------------------------------
ren = {'FlxIb': 'FlxIbInt', 'ExtIb': 'ExtIbInt'}

def rn(s):
    """renomme les noms de neurones dans une chaîne de nom de synapse"""
    for old, new in ren.items():
        # frontières: début, '_<old>_', fin
        s = s.replace(f"{old}_", f"{new}_")
        s = s.replace(f"_{old}", f"_{new}")
        if s == old:
            s = new
    return s

NEUR_NEW = {}
for name, spec in NEUR.items():
    NEUR_NEW[rn(name)] = spec
d['neuron'] = NEUR_NEW

SYN_NEW = {}
for name, spec in SYN.items():
    pre, post = spec['neuron_pre'], spec['neuron_post']
    spec['neuron_pre'] = rn(pre)
    spec['neuron_post'] = rn(post)
    SYN_NEW[rn(name)] = spec
d['synapse'] = SYN_NEW

# input_synapse / output_synapse des neurones
for name, spec in d['neuron'].items():
    spec['input_synapse'] = [rn(s) for s in spec.get('input_synapse', [])]
    spec['output_synapse'] = [rn(s) for s in spec.get('output_synapse', [])]

# ---- 2) 4 neurones afférents sans spikes ------------------------------------
# pas de spikes: ce sont des relais sans seuil (V_thr très bas, V_sat=Veq=0
# pour une relation quasi-linéaire); leur Vm est posé directement par le
# backend depuis l'activité de l'organe (spindle.Ia / GTO.Ib).
for flx, aff in (('Flx', 'FlxIa'), ('Ext', 'ExtIa'),
                 ('Flx', 'FlxIb'), ('Ext', 'ExtIb')):
    NEUR_NEW[aff] = {
        "params": {"V_rest": -70.0, "tau": 0.005, "Rm": 1.0},
        "input_synapse": [],
        "output_synapse": [],
        "status": "afferent",      # Vm posé par le backend (organe sensoriel)
    }

# ---- 3) synapses afférents -> cibles (transfert des synapses des organes) ---
# Ia: spindle -> Ia afférent -> (Alpha, Pn, IaInt)  [mêmes params]
# Ib: GTO (via Golgi) -> Ib afférent -> (IbInt, Pn)
moves = []   # (ancienne syn, nouveau nom)
for side in ('Flx', 'Ext'):
    moves += [
        (f"{side}Spindle_{side}Alpha",  f"{side}Ia_{side}Alpha"),
        (f"{side}Spindle_{side}Pn",     f"{side}Ia_{side}Pn"),
        (f"{side}Spindle_{side}IaInt",  f"{side}Ia_{side}IaInt"),
        (f"{side}Golgi_{side}IbInt",    f"{side}Ib_{side}IbInt"),
        (f"{side}Golgi_{side}Pn",       f"{side}Ib_{side}Pn"),
    ]
for old_name, new_name in moves:
    spec = SYN_NEW.pop(old_name)
    spec['neuron_pre'] = new_name.split('_')[0]
    spec['neuron_post'] = new_name.split('_')[1].replace('IbInt', 'IbInt')
    SYN_NEW[new_name] = spec
    # corriger les input_synapse des posts
    post = spec['neuron_post']
    ins = d['neuron'][post]['input_synapse']
    if old_name in ins:
        ins[ins.index(old_name)] = new_name

# ---- 4) ajustements des status descending_commands ---------------------------
dc = d.get('descending_commands', d.get('stimulations', {}))
dc_neuron = dc.get('neuron', {})
for old, new in ren.items():
    if old in dc_neuron and new not in dc_neuron:
        dc_neuron[new] = dc_neuron.pop(old)
# les afférents ne sont pas pilotés: SET/GO fixés à 0, non ajustables
for aff in ('FlxIa', 'ExtIa', 'FlxIb', 'ExtIb'):
    dc_neuron[aff] = {"I_set": 0.0, "I_set_status": "dont_touch",
                      "I_go": 0.0, "I_go_status": "dont_touch"}

json.dump(d, open(P, 'w'), indent=1)
print("V0.json migré:")
print("  neurones:", len(d['neuron']), "(+4 afférents Ia/Ib)")
print("  synapses:", len(d['synapse']))
print("  IbInt renommés: FlxIbInt, ExtIbInt")
for s in ('FlxIa_FlxAlpha', 'FlxIa_FlxIaInt', 'FlxIb_FlxIbInt', 'FlxIb_FlxPn'):
    assert s in d['synapse'], s
print("  synapses afférents OK")
