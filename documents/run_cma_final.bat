@echo off
rem CMA repeuplement final: x0 = meilleure config du balayage 3D (GO22/gStat21.2/gMax5), sigma 0.01
cd /d C:\GEP_python\Scripts
if exist C:\GEP_python\Scripts\cmaes_best_params.json del C:\GEP_python\Scripts\cmaes_best_params.json
C:\Users\hermes\Miniconda3\python.exe cmaes_python.py --nb-runs 10000 --sigma 0.01 --pop 12 --workers 12 --jit --x0 C:\GEP_python\Simulations\mod52IaIbNew\GEP\x0_repeuplement.json --model C:\GEP_python\Simulations\mod52IaIbNew\json\V0.json --out C:\GEP_python\Simulations\mod52IaIbNew\GEP\CMAes_repeuplement\cmaes_result_final.json > C:\GEP_python\cma_final_out.txt 2>&1
