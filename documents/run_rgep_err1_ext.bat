@echo off
rem rGEP multi-graines err<1 - EXTENSION DE LA CARTE (Daniel, 29 oct)
rem Part des 129 graines err<1 (seeds_2_err1.json), tolérance err<1 stricte,
rem span 5 (plus large que le span 2 précédent pour étendre la carte),
rem 100 extends x 12 sims, 12 workers.
cd /d C:\GEP_python\Scripts
C:\Users\hermes\Python38\python.exe rgep_python.py --x0 C:\GEP_python\Scripts\seeds_2_err1.json --err-thr 1 --span 5 --nb-extend 100 --nb-per-iter 12 --workers 12 --model "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\json\V0.json" --out "C:\GEP_python\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_graine305\rgep_err1_ext_result.json" > "C:\GEP_python\rgep_err1_ext_out.txt" 2>&1
