@echo off
cd /d C:\GEP_python
C:\Users\hermes\Python38\python.exe rgep_python_V2.py --x0 C:\GEP_python\cmaes_V13_result.json --err-thr 30 --span 5 --nb-per-iter 12 --workers 12 --out C:\GEP_python\rgep_err30_result.json > rgep_err30_out.txt 2>&1
