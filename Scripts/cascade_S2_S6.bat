@echo off
rem CASCADE S2-S6 Poulie_AnimatLab depuis cascade_S1_final.json (S1 termine v5).
rem workers=6 pour coexister avec rgep_ph1000 (12 workers) sur la VM 12 coeurs.
cd /d C:\GEP_python\Scripts
C:\Users\hermes\Miniconda3\python.exe cascade_S2_S6.py > ..\cascade_s2s6_out.txt 2>&1
echo TERMINE > ..\cascade_s2s6_done.txt
