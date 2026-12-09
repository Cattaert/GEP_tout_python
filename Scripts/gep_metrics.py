#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gep_metrics.py — Réimplémentation FIDÈLE des procédures du GEP original de
Daniel Cattaert (optimization.py) pour le backend Python V0.

Procédures reprises à l'identique (adaptées au format numpy du backend) :
    - flash()                      : minimum jerk (Flash & Hogan 1985)   [l.2391]
    - formTemplateSmooth()         : template complet 3 phases           [l.2402]
    - searchStartMvt2()            : détection début/fin du mvt2         [l.3363]
    - getmaxspeed()                : vitesse max + fin de mvt            [l.3224]
    - get_dur_mvt()                : durée du template adapté            [l.3275]
    - NormMeanSquarreErrorTemplate()[l.2727]
    - coactivityVN()               : co-activation MN voltage-based      [l.3015]
    - testquality()                : mse + coactP + otherpenality        [l.3055]
    - getbehavElts()               : estimation du template adapté + varmse [l.3410]

Valeurs de paramOpt du GEP AnimatLab (trial-0_seeds00/ResultFiles/
workDir_animatlabCMAe.par) :
    rate=100 (collectInterval 0.01), startMvt1=0, endMvt1=0.3, angle1=0,
    endPos1=5, startMvt2=5, endMvt2=6.49, endPos2=10, angle2=60,
    startEQM=3, endEQM=10, coactivityFactor=1000, activThr=-0.06,
    xCoactPenality1=100, xCoactPenality2=100,
    other_constraints = {'max_endangle': 115, 'min_endangle': 10,
                         'start_angle': 0, 'max_endMN_pot': -0.061}
"""

import numpy as np

# ------------------------- paramètres GEP (paramOpt) ------------------------

GEP_PARAMS = dict(
    rate=100.0,          # rate d'échantillonnage du chart (Hz)
    startMvt1=0.0, endMvt1=0.3, endPos1=5.0, angle1=0.0,
    startMvt2=5.0, endMvt2=6.49, endPos2=10.0, angle2=60.0,
    startEQM=3.0, endEQM=10.0,
    coactivityFactor=1000.0,
    xCoactPenality1=100.0, xCoactPenality2=100.0,
    activThr=-0.06,      # seuil d'activation MN (V) = -60 mV
    normAmpl=50.0,       # normalisation d'amplitude dans NormMeanSquarreErrorTemplate
    max_endangle=115.0, min_endangle=10.0, start_angle=0.0, max_endMN_pot=-0.061,
)


# --------------------------- minimum jerk -----------------------------------

def flash(i, startseq, dest, nbPts):
    """equation for minimum jerk movement (from Flash & Hogan, 1985). [l.2391]"""
    tau = float(i) / nbPts
    pos = startseq + float(startseq - dest) * (15 * tau**4 - 6 * tau**5 - 10 * tau**3)
    return pos


def formTemplateSmooth(rate, startMvt1, endMvt1, angle1,
                       startMvt2, endMvt2, angle2, endPos2):
    """Template complet : mvt1 (twitch), plateau, mvt2 (flexion), plateau final.
    Retourne une liste [i, t, angle] comme l'original. [l.2402]"""
    nbPtsMvt1 = int(endMvt1 * rate) - int(startMvt1 * rate)
    nbPtsMvt2 = int(endMvt2 * rate) - int(startMvt2 * rate)
    temp = []
    k = 0.0
    for i in range(int(startMvt1 * rate)):
        temp.append([i, k / rate, 0])
        k = k + 1
    k = float(startMvt1 * rate)
    n = 0.0
    for i in range(int(startMvt1 * rate), int(endMvt1 * rate)):
        angleIncrease = flash(n, 0, angle1, nbPtsMvt1)
        temp.append([i, k / rate, angleIncrease])
        k = k + 1
        n = n + 1
    k = float(endMvt1 * rate)
    for i in range(int(endMvt1 * rate), int(startMvt2 * rate)):
        temp.append([i, k / rate, angle1])
        k = k + 1
    k = float(startMvt2 * rate)
    n = 0.0
    for i in range(int(startMvt2 * rate), int(endMvt2 * rate)):
        angleIncrease = flash(n, angle1, angle2, nbPtsMvt2)
        temp.append([i, k / rate, angleIncrease])
        k = k + 1
        n = n + 1
    k = float(endMvt2 * rate)
    for i in range(int(endMvt2 * rate), int(endPos2 * rate) + 1):
        temp.append([i, k / rate, angle2])
        k = k + 1
    return temp


# ----------------------- détection du mouvement ------------------------------

def searchStartMvt2(mvt, time, line_startMvt2, rate):
    """Détection du début du mouvement 2 (dérivée > 0.01), de sa vitesse max
    et de sa fin (dérivée retombée < FIN_SEUIL). [l.3363]
    Daniel 12 nov : FIN_SEUIL 0.1 deg/s (au lieu de 0.01) — les mouvements
    qui se stabilisent en asymptote (derive residuelle ~0.05 deg/s pendant
    des secondes, invisible physiologiquement) doivent etre detectes ;
    le seuil de DEBUT reste 0.01 (demarrage strict)."""
    fin_seuil = 0.1
    startmvt2_idx, maxspeedmvt2_idx, endmvt2_idx = 0, 0, 0
    mvt2 = mvt[line_startMvt2:]
    mvt2prim = []
    dic_mvt2prim = {}
    for ang_idx in range(len(mvt2) - 1):
        derivate = (mvt2[ang_idx + 1] - mvt2[ang_idx]) * rate
        mvt2prim.append(derivate)
        dic_mvt2prim[ang_idx] = derivate
    if len(mvt2prim) < 2:
        return [False, 0, 0, 0]
    maxSpeed = max(mvt2prim[1:])
    mspd_idx = [idx for idx in range(len(mvt2prim)) if mvt2prim[idx] == maxSpeed]
    if abs(maxSpeed) > 0.01:
        idx = 0
        while abs(mvt2prim[idx]) < 0.01 and idx < len(mvt2prim) - 1:
            idx += 1
        start_mvt2_idx = idx
        idx = mspd_idx[0]
        while (abs(mvt2prim[idx]) > fin_seuil) and (idx < len(mvt2prim) - 1):
            idx += 1
        end_mvt2_idx = idx
        startmvt2_idx = line_startMvt2 + start_mvt2_idx
        endmvt2_idx = line_startMvt2 + end_mvt2_idx
        maxspeedmvt2_idx = line_startMvt2 + mspd_idx[0]
        OK = end_mvt2_idx < len(mvt2prim) - 1
        OK = OK and maxspeedmvt2_idx < endmvt2_idx
    else:
        OK = False
    return [OK, startmvt2_idx, maxspeedmvt2_idx, endmvt2_idx]


def getmaxspeed(mvt, line_startMvt2, rate):
    """Vitesse max du mvt2, son index, et l'index de fin de mvt
    (dérivée < 0.01 après la vitesse max). [l.3224]"""
    upward = False
    mvt2 = mvt[line_startMvt2:]
    mvt2prim = []
    dic_mvt2prim = {}
    endmvtfound = False
    x_end_mvt2 = len(mvt) - 1 - line_startMvt2
    for ang_idx in range(len(mvt2) - 1):
        derivate = (mvt2[ang_idx + 1] - mvt2[ang_idx]) * rate
        mvt2prim.append(derivate)
        dic_mvt2prim[ang_idx] = derivate
    if len(mvt2prim) < 2:
        return 0.0, line_startMvt2, len(mvt) - 1
    max_speed = max(mvt2prim[1:])
    min_speed = min(mvt2prim[1:])
    x_max_speed, x_min_speed = 0, 0
    for ang_idx in range(len(mvt2) - 1):
        if dic_mvt2prim[ang_idx] == max_speed:
            x_max_speed = ang_idx
        if dic_mvt2prim[ang_idx] == min_speed:
            x_min_speed = ang_idx
    rg_max_speed = x_max_speed + line_startMvt2
    rg_min_speed = x_min_speed + line_startMvt2

    if rg_max_speed < rg_min_speed:     # if this is an upward mvt...
        rg_max_sp = rg_max_speed
        x_max_sp = x_max_speed
        upward = True
    else:                               # if this is a downward mvt...
        rg_max_sp = rg_min_speed
        x_max_sp = x_min_speed

    for ang_idx in range(x_max_sp, len(mvt2) - 1):
        if upward:
            if dic_mvt2prim[ang_idx] < 0.01:
                if not endmvtfound:
                    x_end_mvt2 = ang_idx
                    endmvtfound = True
        else:
            if abs(dic_mvt2prim[ang_idx]) < 0.01:
                if not endmvtfound:
                    x_end_mvt2 = ang_idx
                    endmvtfound = True

    rg_end_mvt2 = x_end_mvt2 + line_startMvt2
    return max_speed, rg_max_sp, rg_end_mvt2


def get_dur_mvt(mvt, line_startMvt2, max_speed, nbPtsMvt2_T,
                startangle, endangle, rate, endMvt2, startMvt2,
                interval=1. / 6, affich=0):
    """Durée du template adapté : la vitesse max du template (minimum jerk
    d'amplitude = celle du run) est calée sur la vitesse max du run, par
    recherche itérative du nbPts. [l.3275]"""
    OK1 = False
    OK2 = False
    nbPts = nbPtsMvt2_T
    ampl = endangle - startangle
    speed_T = 0
    spd_T, spd_r, spd_delta, nbpoints = [], [], [], []

    if abs(endangle - startangle) < 1:
        OK1 = True
        OK2 = True
        nbPts = int((endMvt2 - startMvt2) * rate)
        speed_T = 0

    speed_r = max_speed
    while not OK1:
        strtPtSpeed = int(nbPts * (0.5 - interval))
        endPtSpeed = int(nbPts * (0.5 + interval))
        first_ang_T = flash(strtPtSpeed, 0, ampl, nbPts)
        third_ang_T = flash(endPtSpeed, 0, ampl, nbPts)
        speed_T = (third_ang_T - first_ang_T) / ((float(nbPts) * 2 * interval) / rate)
        spd_T.append(speed_T)
        spd_r.append(speed_r)
        spd_delta.append(abs(speed_T - speed_r))
        nbpoints.append(nbPts)
        if abs(speed_T) > abs(speed_r):
            nbPts += 1
        else:
            nbPts += 1
            OK1 = True
        if nbPts > 50 * rate:   # garde-fou (pas dans l'original, évite boucle infinie)
            OK1 = True
    while not OK2:
        strtPtSpeed = int(nbPts * (0.5 - interval))
        endPtSpeed = int(nbPts * (0.5 + interval))
        first_ang_T = flash(strtPtSpeed, 0, ampl, nbPts)
        third_ang_T = flash(endPtSpeed, 0, ampl, nbPts)
        speed_T = (third_ang_T - first_ang_T) / ((float(nbPts) * 2 * interval) / rate)
        spd_T.append(speed_T)
        spd_r.append(speed_r)
        spd_delta.append(abs(speed_T - speed_r))
        nbpoints.append(nbPts)
        if abs(speed_T) < abs(speed_r):
            nbPts -= 1
        else:
            nbPts -= 1
            OK2 = True
        if nbPts < 5:
            OK2 = True

    if speed_T != 0:
        min_delta = min(spd_delta)
        idx = spd_delta.index(min_delta)
        nbPts = nbpoints[idx]
    return nbPts


# ------------------------------ mse / varmse ---------------------------------

def _mse_lags_vectorise(data, template_angles, lineStart, lineEnd, max_lag,
                        normAmpl=50.0):
    """LA RECHERCHE DES LAGS VECTORISÉE (1er déc : la boucle des lags de
    testquality coûtait ~6,6 s/sim à rate 1000 — 2001 appels Python purs
    de NormMeanSquarreErrorTemplate sur ~7000 points = ~14M itérations).
    Même formule que NormMeanSquarreErrorTemplate, factorisée par le gain
    commun (normAmpl/ampl), les lags vectorisés par slicing numpy :
    ~0,05 s au lieu de ~6,6 s (x130). Les résultats identiques à ~1e-12
    près (l'ordre des opérations FP change, les err significatifs non).

    data            : np array de l'angle (deg), l'index = l'échantillon
    template_angles : np array des ANGLES du template (template[i][2])
    lineStart/lineEnd : la fenêtre (FIXE pour tous les lags, déjà décalée
                        de +max_lag par l'appelant)
    max_lag         : le lag maximum testé (les lags -max_lag..+max_lag-1? non:
                      la boucle originale testait -max_lag..+max_lag INCLUSIF
                      par pas de 1 — 2001 valeurs à rate 1000)
    Retourne (msetab, best_lag_index) : msetab[0] = le lag -max_lag, etc.
    """
    ampl = data[lineEnd] - data[0]
    if ampl < 0.1:
        return None, None
    gain = normAmpl / ampl
    nd = np.asarray(data, dtype=float) * gain
    ta = np.asarray(template_angles, dtype=float) * gain
    xs = np.arange(lineStart, lineEnd)
    n = len(xs)                                   # n compte TOUS les x (comme l'original)
    msetab = []
    for lag in range(-max_lag, max_lag):      # -max_lag..max_lag-1 (2*max_lag:
        # l'original: l'appel initial à -max_lag + la boucle jusqu'à max_lag-1)
        tx = xs + lag
        mask = (tx >= 0) & (tx < len(ta))
        d = nd[xs[mask]] - ta[tx[mask]]
        msetab.append(float(np.dot(d, d)) / max(n, 1))
    return msetab, len(msetab)


def NormMeanSquarreErrorTemplate(data, template, mvtfirstline,
                                 lineStart, lineEnd, lag, normAmpl=50.0):
    """MSE entre le mouvement normalisé (normAmpl / amplitude réelle) et le
    template normalisé de même amplitude, avec décalage lag. [l.2727]"""
    ampl = data[lineEnd] - data[mvtfirstline]
    if ampl < 0.1:
        return 101
    normdata = [z * normAmpl / ampl for z in data]
    n = 0
    Sum_sqr = 0.0
    for x in range(lineStart, lineEnd):
        n += 1
        tx = x + lag + mvtfirstline
        if tx < 0 or tx >= len(template):
            continue
        Sum_sqr += (normdata[x] - template[tx][2] * normAmpl / ampl) ** 2
    mse = Sum_sqr / max(n, 1)
    return mse


def coactivityVN(tabMN0, tabMN1, lineStart, lineEnd, activThr, coactivityFactor):
    """Co-activation voltage-based (neurones 'Voltage' : mV en V).
    MN0/MN1 au-dessus du seuil → (V - thr)/3, produit, moyenne sur la fenêtre.
    [l.3015]"""
    coact = 0.0
    actMN0, actMN1 = 0.0, 0.0
    if lineStart == lineEnd:
        MN0 = tabMN0[lineStart]
        MN0 = 0 if MN0 <= activThr else MN0 - activThr
        MN1 = tabMN1[lineStart]
        MN1 = 0 if MN1 <= activThr else MN1 - activThr
        normMN0 = MN0 / (3)
        normMN1 = MN1 / (3)
        coact = normMN0 * normMN1
    else:
        for x in range(lineStart, lineEnd):
            MN0 = tabMN0[x]
            MN0 = 0 if MN0 <= activThr else MN0 - activThr
            MN1 = tabMN1[x]
            MN1 = 0 if MN1 <= activThr else MN1 - activThr
            normMN0 = MN0 / (3)
            normMN1 = MN1 / (3)
            coact += normMN0 * normMN1
            actMN0 += normMN0
            actMN1 += normMN1
        coact = coact / (lineEnd - lineStart)
    coactpenality = coact * coactivityFactor
    return [coactpenality, coact, actMN0, actMN1]


def testquality(optSet, mvt, tabMN0, tabMN1, template, msetyp="varmse", affich=0):
    """mse (+ otherpenality) et coactpenality sur 2 fenêtres :
    [lineStart, lineEnd1] (fin du SET) et [lineEnd - 1s, lineEnd] (dernière seconde).
    Recherche du meilleur lag (jusqu'à 1s). [l.3055]

    optSet : dict avec rate, lineStart, lineEnd, lineEnd1, collectInterval,
             other_constraints, coactivityFactor, xCoactPenality1/2, activThr
    mvt    : numpy array de l'angle (deg)
    tabMN0/tabMN1 : numpy array des Vm des 2 MN (V)
    template : liste [i, t, angle] (formTemplateSmooth)
    """
    other_constraints = optSet["other_constraints"]
    rate = optSet["rate"]
    max_lag = int(1 / float(optSet["collectInterval"]))   # up to 1 s of lag
    mvtfirstline = 0
    mnCol = [np.asarray(tabMN0), np.asarray(tabMN1)]
    MN_names = optSet.get("mn_names", ["MN0", "MN1"])

    coactpenality = 0.0
    endAngleP = minAngleP = endMNpotP = otherP = 0.0
    # RECHERCHE DES LAGS VECTORISÉE (1er déc : la boucle de 2001 appels Python
    # de NormMeanSquarreErrorTemplate coûtait ~6,6 s/sim à rate 1000 — le
    # goulot des rGEP, indépendant du dt). Même formule, les résultats
    # identiques à ~1e-12 près (l'ordre des opérations FP change).
    template_angles = [tpl[2] for tpl in template]
    msetab, _ = _mse_lags_vectorise(
        mvt, template_angles,
        optSet["lineStart"] + max_lag, optSet["lineEnd"] - max_lag,
        max_lag, normAmpl=optSet.get("normAmpl", 50.0))
    if msetab is None:
        # ampl < 0.1 : l'original retournait mse=101 POUR CHAQUE lag ->
        # msetab = [101]*2*max_lag (le min=101, best_lag=-max_lag, comme l'original)
        msetab = [101.0] * (2 * max_lag)
    # le meilleur lag = celui du minimum (fix 12 nov: l'original rapportait
    # le DERNIER lag teste, inutilisable pour tracer l'alignement réel)
    best_lag = -max_lag + int(np.argmin(msetab))
    optSet["templateLag"] = best_lag * float(optSet["collectInterval"])
    mse = min(msetab)

    otherpenality = {}
    otherP = 0.0
    varmse_pur = mse                     # si pas de contraintes: mse = varmse pur
    if other_constraints:
        otherpenality["max_endangleP"] = 0
        if "max_endangle" in other_constraints:
            max_angle = other_constraints["max_endangle"]
            end_angle = mvt[optSet["lineEnd"]]
            if end_angle > max_angle:
                endAngleP = 10 * (end_angle - max_angle)   # poids 10 (Daniel)
                otherP += endAngleP
                otherpenality["max_endangleP"] = endAngleP
        if "min_endangle" in other_constraints:
            min_angle = other_constraints["min_endangle"]
            end_angle = mvt[optSet["lineEnd"]]
            start_angle = mvt[optSet["lineEnd1"]]
            ampl = end_angle - start_angle
            if ampl < min_angle:
                minAngleP = 10 * (min_angle - ampl)
                otherP += minAngleP
                otherpenality["min_endangleP"] = minAngleP
        if "start_angle" in other_constraints:
            # RÉFÉRENCE FIXE (convention Daniel 1er juillet 2026 : "difference
            # between the reference startangle and the start angle") et non le
            # template adapté (qui contient déjà startangle -> pénalité inerte).
            # Poids 200 = 10 x 20 (Daniel 5 nov) : garantir qu'aucun mouvement
            # n'apparaisse avant t=5 s (fin du SET / ouverture du GO).
            ref_angle = other_constraints["start_angle"]
            startangle = mvt[optSet["lineEnd1"]]
            start_angleP = 200 * abs(startangle - ref_angle)
            otherP += start_angleP
            otherpenality["start_angleP"] = start_angleP
        if "no_preMvt" in other_constraints:
            # AUCUN mouvement avant t=5 s (Daniel 5 nov) : start_angleP seul ne
            # voit que l'angle A t=5s — un mouvement qui serait retourné à 0
            # avant 5s y échapperait (cas sim_nb24 : flexion 130° retombée à 0
            # dès t=3s). On pénalise donc l'EXCURSION MAX |angle| dans
            # [0, lineEnd1], au-delà d'une tolérance en degrés.
            # Poids 200/deg aligné sur le start_angleP x20.
            tol = float(other_constraints["no_preMvt"])
            pre_max = float(np.max(np.abs(np.asarray(
                mvt[:optSet["lineEnd1"] + 1]))))
            otherpenality["preMvtP"] = 0.0
            if pre_max > tol:
                preMvtP = 200.0 * (pre_max - tol)
                otherP += preMvtP
                otherpenality["preMvtP"] = preMvtP
        if "max_endMN_pot" in other_constraints:
            max_endMN_pot = other_constraints["max_endMN_pot"]
            endMN0_pot = mnCol[0][optSet["lineEnd"]]
            endMN1_pot = mnCol[1][optSet["lineEnd"]]
            MN0P = "End_" + MN_names[0] + "_P"
            MN1P = "End_" + MN_names[1] + "_P"
            otherpenality[MN0P] = 0
            otherpenality[MN1P] = 0
            if endMN0_pot > max_endMN_pot:
                endMN0potP = 1000 * (endMN0_pot - max_endMN_pot)
                otherP += endMN0potP
                otherpenality[MN0P] = endMN0potP
                endMNpotP = endMN0potP
            if endMN1_pot > max_endMN_pot:
                endMN1potP = 1000 * (endMN1_pot - max_endMN_pot)
                otherP += endMN1potP
                otherpenality[MN1P] = endMN1potP
                endMNpotP += endMN1potP
        mse += otherP
        # varmse_pur = mse du template ADAPTÉ SANS les pénalités otherP
        varmse_pur = mse - otherP
    # cost function: coactivation of MN
    line_deb_calc_coact2 = int(optSet["lineEnd"] - 1 * rate)   # mvt last second
    lineStart = optSet["lineStart"]
    lineEnd1 = optSet["lineEnd1"]
    lineEnd = optSet["lineEnd"]
    # les Vm du backend Python sont en VOLTS comme AnimatLab (tabMN en V) ;
    # min(tabMN0) < 0 toujours vrai pour des Vm négatifs -> coactivityVN
    res1 = coactivityVN(mnCol[0], mnCol[1], lineStart, lineEnd1,
                        optSet["activThr"],
                        optSet["coactivityFactor"] * optSet["xCoactPenality1"])
    res2 = coactivityVN(mnCol[0], mnCol[1],
                        max(line_deb_calc_coact2, lineStart), lineEnd,
                        optSet["activThr"],
                        optSet["coactivityFactor"] * optSet["xCoactPenality2"])
    coactpenality = res1[0] + res2[0]
    return [mse, coactpenality, otherpenality, res1, res2]


def getbehavElts(traj, optSet=None, affich=0, interval=1. / 6):
    """Pipeline complet du GEP original : estimation du template adapté au
    mouvement produit (gestion des oscillations, overshoot, non-stabilisation),
    puis testquality -> varmse + coactpenality + otherpenality. [l.3410]

    traj : dict du backend Python {"time", "angle_deg", "mn": {"FlxAlpha","ExtAlpha"}}
    Retourne dict: startangle, endangle, oscil1, oscil2, max_speed, endMvt2T,
                   duration, mse, coactpenality, otherpenality, ok
    """
    if optSet is None:
        optSet = dict(GEP_PARAMS)
    rate = optSet["rate"]
    # lineStart/lineEnd : la fenêtre totale EQM [startEQM, endEQM]
    if "lineStart" not in optSet:
        optSet["lineStart"] = int(optSet["startEQM"] * rate)
        optSet["lineEnd"] = int(optSet["endEQM"] * rate)
        optSet["lineStart1"] = int(optSet["startEQM"] * rate)
        optSet["lineEnd1"] = int(optSet["endPos1"] * rate)
        optSet["lineStart2"] = int(optSet["endMvt2"] * rate)
        optSet["lineEnd2"] = int(optSet["endEQM"] * rate)
        optSet["collectInterval"] = 1.0 / rate
        optSet["other_constraints"] = {
            "max_endangle": optSet["max_endangle"],
            "min_endangle": optSet["min_endangle"],
            "start_angle": optSet["start_angle"],
            "max_endMN_pot": optSet["max_endMN_pot"],
            "no_preMvt": 1.0}  # tolérance 1° d'excursion avant t=5s (Daniel 5 nov)
        optSet["coactivityFactor"] = GEP_PARAMS["coactivityFactor"]
        optSet["activThr"] = GEP_PARAMS["activThr"]
        optSet["mn_names"] = ["FlxAlpha", "ExtAlpha"]

    ok = True
    nbPtsMvt2_T = 0
    # la trajectoire du backend est déjà échantillonnée au rate du chart ? Non :
    # dt=1e-5 (100 kHz) -> sous-échantillonner au rate=100 Hz
    time_full = np.asarray(traj["time"])
    # sous-échantillonner au rate du chart, grille FERMÉE [0, endEQM] incluse
    # (comme le chart AnimatLab : 1001 points de 0 à 10s à rate=100)
    endEQM = optSet["endEQM"]
    n_chart = int(endEQM * rate) + 1
    t_chart = np.linspace(0.0, endEQM, n_chart)
    mvt_full = np.interp(t_chart, time_full, traj["angle_deg"])
    # les Vm du backend Python sont en mV -> convertir en V (unités AnimatLab)
    mn0_full = np.interp(t_chart, time_full, traj["mn"]["FlxAlpha"]) / 1000.0
    mn1_full = np.interp(t_chart, time_full, traj["mn"]["ExtAlpha"]) / 1000.0
    mvt = mvt_full[:optSet["lineEnd2"] + 1]
    time = t_chart

    startangle = mvt[optSet["lineEnd1"]]
    oscil1 = max(mvt[optSet["lineStart1"]:optSet["lineEnd1"]]) \
        - min(mvt[optSet["lineStart1"]:optSet["lineEnd1"]])
    oscil2 = 0.0
    startMvt2 = optSet["startMvt2"]
    line_startMvt2 = int((optSet["startMvt2"] - 0.0) * rate)
    res0 = searchStartMvt2(mvt, time, line_startMvt2, rate)
    [OK0, startmvt2_idx, maxspeedmvt2_idx, endmvt2_idx] = res0
    if OK0:
        line_startMvt2 = startmvt2_idx
        startMvt2 = time[startmvt2_idx]
        max_speed, rg_max_speed, rg_end_mvt2 = getmaxspeed(mvt, line_startMvt2, rate)
        endangle = mvt[-1]
    else:
        rg_end_mvt2 = endmvt2_idx
        max_speed = 0
        endangle = mvt[-1]

    if (rg_end_mvt2 > len(mvt) - 1) or not OK0:
        ok = False
        nbPtsMvt2 = int(startMvt2 * rate) - optSet["lineStart2"]
    else:
        time_endMvt2 = time[rg_end_mvt2]
        nbPtsMvt2 = endmvt2_idx - startmvt2_idx
        lineStart2 = rg_end_mvt2
        lineEnd2 = optSet["lineEnd2"]
        if lineStart2 >= lineEnd2:  # in case no movement was produced...
            lineStart2 = int(optSet["endMvt2"] * rate)
        oscil2 = max(mvt[lineStart2:lineEnd2]) - min(mvt[lineStart2:lineEnd2])
        nbPtsMvt2_T = int((time_endMvt2 - startMvt2) * rate)
        if nbPtsMvt2_T < 10:
            ok = False
            nbPtsMvt2 = int(startMvt2 * rate) - optSet["lineStart2"]

    if abs(max_speed) > 1 and abs(max_speed) < 500 and ok:
        nbPts_mvt2T = get_dur_mvt(mvt, line_startMvt2, max_speed, nbPtsMvt2_T,
                                  startangle, endangle, rate,
                                  optSet["endMvt2"], optSet["startMvt2"],
                                  interval=interval, affich=affich)
        endMvt2T = startMvt2 + float(nbPts_mvt2T) / rate
        time_midMvt2T = startMvt2 + (float(nbPts_mvt2T) / rate) / 2
    else:
        endMvt2T = optSet["endMvt2"]
        time_endMvt2 = optSet["endMvt2"]
        time_midMvt2T = (startMvt2 + time_endMvt2) / 2
        nbPts_mvt2T = nbPtsMvt2

    tmplate = formTemplateSmooth(rate, optSet["startMvt1"], optSet["endMvt1"],
                                 startangle, startMvt2, endMvt2T,
                                 endangle, optSet["endPos2"])
    quality = testquality(optSet, mvt_full, mn0_full, mn1_full, tmplate,
                          msetyp="varmse", affich=affich)
    [mse, coactpenality, otherpenality, res1, res2] = quality
    # mse_cible (Daniel, convention CMA) : écart au MOUVEMENT CIBLE
    # INVARIABLE (angle1=0 -> angle2, fenêtre fixe), sans pénalités.
    # C'est l'err du CMAes : err_cma = mse_cible + coactP + otherP.
    # (l'ancien mse ci-dessus était calculé vs le template ADAPTÉ au
    #  mouvement produit, ce qui laissait le CMA changer d'objectif)
    tmplate_cible = formTemplateSmooth(rate, optSet["startMvt1"],
                                       optSet["endMvt1"],
                                       optSet["angle1"], optSet["startMvt2"],
                                       optSet["endMvt2"], optSet["angle2"],
                                       optSet["endPos2"])
    mse_cible = NormMeanSquarreErrorTemplate(
        mvt_full, tmplate_cible, 0,
        optSet["lineStart"] + int(1 / float(optSet["collectInterval"])),
        optSet["lineEnd"] - int(1 / float(optSet["collectInterval"])),
        0, normAmpl=optSet.get("normAmpl", 50.0))

    duration = endMvt2T - startMvt2
    slowMvtPenality = 0.0
    if endMvt2T > optSet["endPos2"] - 2:
        slowMvtPenality = 100 * (endMvt2T - optSet["endPos2"] + 2)
    # varmse = mse du template ADAPTÉ SANS les pénalités otherP (mse de
    # testquality inclut otherP à la fin)
    otherP_tot = sum(float(v) for v in otherpenality.values()
                     if isinstance(v, (int, float)))
    varmse = float(mse) - otherP_tot    # HORS pénalités
    mse += slowMvtPenality
    # Duree du mouvement > 2 s (Daniel 10 nov): les mouvements "lance-et-
    # glisse" du tendon geometrique duraient ~4 s et echappaient a la
    # metrique (template ADAPTE a la duree reelle). Poids 200/s aligne sur
    # le style start_angleP/preMvtP. Inserees APRES le calcul de varmse
    # (varmse doit rester PUR — bug 11 nov: inserees avant, varmse devenait
    # negative, exemple sim_nb 7453 varmse=-1759) et AVANT le 2e otherP_tot
    # (err et CMA_err penalisés).
    otherpenality["dureeP"] = 0.0
    if duration > 2.0:
        dureeP = 200.0 * (duration - 2.0)
        otherpenality["dureeP"] = dureeP
    # Dérive post-mouvement (Daniel 10 nov): le bras lancé en roue libre
    # dérivait de ~24° après la fin de la montée sans que rien ne le penalise
    # (oscil2 ~2.4 sous le seuil de détection). Tolérance 2°, poids 200/deg.
    otherpenality["deriveP"] = 0.0
    if OK0:
        derive = abs(endangle - float(mvt[rg_end_mvt2]))
        if derive > 2.0:
            deriveP = 200.0 * (derive - 2.0)
            otherpenality["deriveP"] = deriveP

    # DEUX err en parallèle (Daniel, 26-27 oct):
    #  - cmaes_err (pour le CMAes) = mse_cible + coactP + otherP + slowMvtP
    #    (écart au mouvement cible INVARIABLE 0°->60°, fenêtre fixe)
    #  - varr_err (pour le rGEP)   = varmse + coactP + otherP
    #    (écart au template ADAPTÉ au mouvement produit, hors slowMvtP)
    # DEUX erreurs avec nomenclature Daniel (27 oct):
    #  - CMA_err (pour le CMAes)  = mse_cible + coactP + otherP + slowMvtP
    #    (écart au mouvement cible INVARIABLE 0°->60° + toutes les pénalités)
    #    -> c'est LUI que le CMA minimise pour converger vers la cible fixe
    #  - err (pour le rGEP)       = varmse + coactP + otherP
    #    (varmse = écart au template ADAPTÉ au mouvement produit, hors
    #     pénalités ; err = varmse + toutes les pénalités)
    #    -> err sera sauvé avec varmse et mse: c'est lui qui sert au rGEP
    otherP_tot = sum(float(v) for v in otherpenality.values()
                     if isinstance(v, (int, float)))
    err = varmse + coactpenality + otherP_tot
    CMA_err = mse_cible + coactpenality + otherP_tot + slowMvtPenality
    # pénalité mouvement non détecté (Daniel 8 nov): un ok=False (le mouvement
    # ne se termine pas dans la fenêtre) ne doit jamais gagner le CMA — sinon
    # le CMA dérive vers les trajectoires lentes non détectées (constaté sur
    # X0V7OK2: le CMA a fui le bassin ok=True vers mse_cible 76-80 en ok=False).
    if not ok:
        CMA_err += 500.0

    return {"startangle": float(startangle), "endangle": float(endangle),
            "oscil1": float(oscil1), "oscil2": float(oscil2),
            "max_speed": float(max_speed), "endMvt2T": float(endMvt2T),
            "duration": float(duration), "mse": float(mse),
            "varmse": varmse,
            "mse_cible": float(mse_cible),
            "CMA_err": float(CMA_err),
            "err": float(err),
            "slowMvtPenality": float(slowMvtPenality),
            "coactpenality": float(coactpenality),
            "template": tmplate,   # liste [i, t, angle] du template ADAPTÉ
                                   # (explore_x0: angle + template min jerk)
            "templateLag": float(optSet.get("templateLag", 0.0)),
                                   # meilleur lag (Daniel 12 nov: trace le
                                   # template aligne sur le mouvement reel)
            "otherpenality": otherpenality, "coactP1": float(res1[0]),
            "coactP2": float(res2[0]), "ok": ok}
