@echo off
rem rGEP multi-graines depuis les 3 graines err<1 du CMA graine305 (Daniel, 28 oct)
rem Tolérance err<1 (graines valides), span 2 (famille déjà très affinée),
rem 100 extends x 12 sims, 12 workers.
cd /d C:\GEP_python\Scripts
C:\Users\hermes\Python38\python.exe rgep_python.py --x0 C:\GEP_python\Scripts\seeds_err1.json --err-thr 1 --span 2 --nb-extend 100 --nb-per-iter 12 --workers 12 --model "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\json\V0.json" --out "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_graine305\rgep_err1_result.json" > "C:\GEP_python\rgep_err1_out.txt" 2>&1
