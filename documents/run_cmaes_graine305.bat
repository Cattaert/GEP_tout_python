@echo off
rem CMA-ES 1000 runs depuis la graine 305 ameliorée (Daniel, 25 oct)
cd /d C:\GEP_python\Scripts
C:\Users\hermes\Python38\python.exe cmaes_graine305.py --nb-runs 1000 --sigma 0.05 --pop 12 --workers 12 --model "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\json\V0.json" --out "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_graine305\cmaes_graine305_result.json" > "C:\GEP_python\cmaes_graine305_out.txt" 2>&1
