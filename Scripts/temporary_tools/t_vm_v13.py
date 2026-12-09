import sys, os, time, json
sys.path.insert(0, r'C:\GEP_python')
os.chdir(r'C:\GEP_python')
import gep_python_backend as gpb
from cmaes_python_parallel import evaluate_worker
import gep_metrics as gm

V0 = r'C:\GEP_python\Architecture_GEP_python\Scripts\json\V0.json'
b = gpb.PyBackend(V0)
names = list(b.get_adjustable_params())
real0 = {}
for n in names:
    p = b.mapping[n]; sub = b.dic_model
    for k in p: sub = sub[k]
    real0[n] = float(sub)
t0 = time.time()
r = evaluate_worker((real0, 5.0, 10.0, 100.0, 60.0))
dt = time.time() - t0
print("1 sim VM: %.1fs err=%.4f mse=%.4f valid=%s" % (dt, r['err'], r.get('mse', 0), r['valid']))
print("bhv:", json.dumps(r['bhv']))
