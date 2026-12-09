#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test run_behaviour.py --jit sur la meilleure graine de seeds_0_err1.json."""
import subprocess, time
r = subprocess.run(['bash','-c',
    'cd /home/hermes/projects/GEP/Architecture_GEP_python/Scripts && '
    'timeout 280 ~/projects/GEP/.venv/bin/python run_behaviour.py '
    '--result ../Simulations/mod52IaIbNew/GEP/seeds_0/seeds_0_err1.json '
    '--num 62 --jit --outdir /tmp/test_rb_jit 2>&1 | grep -av Warning | tail -8'],
    capture_output=True, text=True, timeout=290)
print(r.stdout[-900:]); print(r.stderr[-200:])
