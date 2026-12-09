@echo off
cd /d C:\GEP_python
C:\Users\hermes\Python38\python.exe cmaes_python_V13.py --sigma 0.08 --nb-runs 2000 --pop 12 --workers 12 --out C:\GEP_python\cmaes_V13_result.json > cmaes_v13_out.txt 2>&1
