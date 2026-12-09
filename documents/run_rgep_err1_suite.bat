@echo off
rem rGEP multi-graines err<1 - POURSUITE (Daniel, 28 oct): part des 62 graines
rem err<1 de la carte revalidée (seeds_2_err1.json), tolérance err<1 stricte,
rem span 2 (famille déjà affinée), 100 extends x 12 sims, 12 workers.
cd /d C:\GEP_python\Scripts
C:\Users\hermes\Python38\python.exe rgep_python.py --x0 C:\GEP_python\Scripts\seeds_2_err1.json --err-thr 1 --span 2 --nb-extend 100 --nb-per-iter 12 --workers 12 --model "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\json\V0.json" --out "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_graine305\rgep_err1_suite_result.json" > "C:\GEP_python\rgep_err1_suite_out.txt" 2>&1
