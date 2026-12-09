# Simulation d'un étirement en rampe

"""
-------------------------------------------------------------------------------

        Création du mouvement en pourcentage L0 de 0.95 à 0.108 sur 20ms



        Care, the test is performed with some length superior to the
        resting length, unlike what we use in the model

-------------------------------------------------------------------------------
"""
import os
import sys
import json
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from components import MileusnicSpindle, MileusnicIntrafusal


print(f'Muscle Ext_Spindle characteristics are already loaded, '
      f'according to Mileusnic article \n')

"""
def charger_parametres_spindle(chemin_json):
    with open(chemin_json, "r", encoding="utf-8") as f:
        modele = json.load(f)

    return modele["spindle"]
"""


print("PYTHONPATH =", os.environ.get("PYTHONPATH"))
print("sys.path =", sys.path[:5])


global dt, time, start_value, end_value, ramp_start, ramp_end, ramp_slope
global Flx_L, Ext_L, dL, d2L


def use_globals(movement_time):
    global dt, time, start_value, end_value
    global ramp_start, ramp_end, ramp_slope
    global Flx_L, Ext_L, dL, d2L

    dt = 0.0002
    time = np.arange(0, 6, dt)
    start_value = 0.95
    end_value = 1.08
    ramp_start = 2
    ramp_end = ramp_start + movement_time
    ramp_slope = (end_value - start_value) / movement_time

    Flx_L = np.zeros_like(time)
    Ext_L = np.zeros_like(time)

    for i, t in enumerate(time):
        if t <= ramp_start:
            Ext_L[i] = start_value
            Flx_L[i] = end_value
        elif ramp_start < t < ramp_end:
            Ext_L[i] = start_value + ramp_slope * (t - ramp_start)
            Flx_L[i] = end_value - ramp_slope * (t - ramp_start)
        else:
            Ext_L[i] = end_value
            Flx_L[i] = start_value

    dL = np.gradient(Ext_L, dt)
    d2L = np.gradient(dL, dt)


def charger_parametres_spindle(chemin_json):
    with open(chemin_json, "r", encoding="utf-8") as f:
        modele = json.load(f)

    return modele["spindle"]


def get_param(dictionnaire, *noms):
    """Renvoie la première clé présente parmi plusieurs variantes."""
    for nom in noms:
        if nom in dictionnaire:
            return dictionnaire[nom]
    raise KeyError(
        f"Aucune de ces clés n’a été trouvée : {noms}. "
        f"Clés disponibles : {list(dictionnaire)}"
    )


def creer_fibre(fibre_json, gamma_freq, dt):
    params = fibre_json.get("params", fibre_json)

    return MileusnicIntrafusal(
        Ksr=get_param(params, "Ksr"),
        Kpr=get_param(params, "Kpr"),
        tau=get_param(params, "tau"),
        beta=get_param(params, "beta"),
        beta_dyn=get_param(params, "beta_dyn", "betadyn"),
        beta_stat=get_param(params, "beta_stat", "betastat"),
        L0pr=get_param(params, "L0pr"),
        L0sr=get_param(params, "L0sr"),
        Lnsr=get_param(params, "Lnsr"),
        G=get_param(params, "G"),
        M=get_param(params, "M"),
        R=get_param(params, "R"),
        F_gamma=get_param(params, "F_gamma", "Fgamma"),
        C_shortening=get_param(params, "C_shortening", "Cshortening"),
        C_lengthening=get_param(params, "C_lengthening", "Clengthening"),
        a=get_param(params, "a"),
        gamma_freq=gamma_freq,
        freq_to_activation=get_param(
            params, "freq_to_activation", "freqtoactivation"
        ),
        dt=dt,
        p=int(get_param(params, "p")),
    )


def trouver_cle(objet, nom_cle):
    """
    Cherche récursivement une clé dans un dictionnaire ou une liste JSON.
    """
    if isinstance(objet, dict):
        if nom_cle in objet:
            return objet[nom_cle]
        for valeur in objet.values():
            resultat = trouver_cle(valeur, nom_cle)
            if resultat is not None:
                return resultat
    elif isinstance(objet, list):
        for element in objet:
            resultat = trouver_cle(element, nom_cle)
            if resultat is not None:
                return resultat
    return None


def Spindles_create(chemin_json,
                    Ext_gamma_dyn_activation,
                    Ext_gamma_stat_activation,
                    Flx_gamma_dyn_activation,
                    Flx_gamma_stat_activation):

    with open(chemin_json, "r", encoding="utf-8") as f:
        modele = json.load(f)

    spindles_json = modele["spindle"]
    ext = spindles_json["ExtSpindle"]
    flx = spindles_json["FlxSpindle"]

    Ext_Bag1Fiber = creer_fibre(ext["Bag1"], Ext_gamma_dyn_activation, dt)
    Ext_Bag2Fiber = creer_fibre(ext["Bag2"], Ext_gamma_stat_activation, dt)
    Ext_ChainFiber = creer_fibre(ext["Chain"], Ext_gamma_stat_activation, dt)

    Flx_Bag1Fiber = creer_fibre(flx["Bag1"], Flx_gamma_dyn_activation, dt)
    Flx_Bag2Fiber = creer_fibre(flx["Bag2"], Flx_gamma_stat_activation, dt)
    Flx_ChainFiber = creer_fibre(flx["Chain"], Flx_gamma_stat_activation, dt)

    S = modele["globals_parameters"]["S"]

    Ext_Spindle = MileusnicSpindle(
        Ext_Bag1Fiber, Ext_Bag2Fiber, Ext_ChainFiber, 1, S
    )
    Flx_Spindle = MileusnicSpindle(
        Flx_Bag1Fiber, Flx_Bag2Fiber, Flx_ChainFiber, 1, S
    )

    return (
        Ext_Bag1Fiber, Ext_Bag2Fiber, Ext_ChainFiber,
        Flx_Bag1Fiber, Flx_Bag2Fiber, Flx_ChainFiber,
        Ext_Spindle, Flx_Spindle
    )
    

def simulationListForGrpah(Ext_Bag1Fiber, Ext_Bag2Fiber, Ext_ChainFiber,
                           Flx_Bag1Fiber, Flx_Bag2Fiber, Flx_ChainFiber,
                           Ext_Spindle, Flx_Spindle):
    """
    ----------------------------------------------------------------------------------------------------
                                            SIMULATION & LIST POUR GRAPH
    ----------------------------------------------------------------------------------------------------
    """
    Flx_IaStat = []
    Flx_IaDyn = []
    Flx_gammaActivation = []
    Flx_niv_ac_gamma_dyn = []
    Flx_niv_ac_gamma_stat = []
    Flx_TT = []
    Flx_d2TT = []
    Flx_beta = []
    Flx_sign_spring = []
    Flx_abs_spring = []
    Flx_term4 = []
    Flx_term5 = []
    Flx_potSpindle = []
    check_dt = []

    Flx_Iabag2 = []
    Flx_Iachain = []
    Flx_Ia_output = []



    Ext_IaStat = []
    Ext_IaDyn = []
    Ext_gammaActivation = []
    Ext_niv_ac_gamma_dyn = []
    Ext_niv_ac_gamma_stat = []
    Ext_TT = []
    Ext_d2TT = []
    Ext_beta = []
    Ext_sign_spring = []
    Ext_abs_spring = []
    Ext_term4 = []
    Ext_term5 = []
    Ext_potSpindle = []

    Ext_Iabag2 = []
    Ext_Iachain = []
    Ext_Ia_output = []
    
    for i, t in enumerate(time):
        Ext_Spindle.update(L=Ext_L[i], dt=dt, dL=dL[i], d2L=d2L[i])
        Flx_Spindle.update(L=Flx_L[i], dt=dt, dL=-dL[i], d2L=-d2L[i])
    
        check_dt.append(Ext_Bag1Fiber.dt)
    
    
    ######## Flexor spindle characteristics ##################
    
        Flx_IaStat.append(Flx_Bag2Fiber.Ia_contrib + Flx_ChainFiber.Ia_contrib)
        Flx_IaDyn.append(Flx_Bag1Fiber.Ia_contrib)
    
        Flx_Ia_output.append(Flx_Spindle.Ia)
        Flx_gammaActivation.append(Flx_Bag1Fiber.f_gamma)
        Flx_d2TT.append(Flx_Bag1Fiber.d2T)
    
        Flx_TT.append(Flx_Bag2Fiber.dT)
        Flx_niv_ac_gamma_dyn.append(Flx_Bag1Fiber.f_gamma)
        Flx_niv_ac_gamma_stat.append(Flx_Bag2Fiber.f_gamma)
        Flx_d2TT.append(Flx_Bag2Fiber.d2T)
    
        Flx_beta.append(Flx_Bag1Fiber.B)
    
        Flx_sign_spring.append(np.sign(Flx_Bag1Fiber.dL - Flx_Bag1Fiber.T / Flx_Bag1Fiber.Ksr))
    
        Flx_abs_spring.append(abs((Flx_Bag2Fiber.dL) - (Flx_Bag2Fiber.T / Flx_Bag2Fiber.Ksr)) ** Flx_Bag2Fiber.a)
    
        Flx_term4.append(Flx_Bag2Fiber.C)
    
        Flx_term5.append(Flx_Spindle.Vm2)
    
        Flx_potSpindle.append(Flx_Spindle.Vm)
    
        Flx_Iabag2.append(Flx_Bag2Fiber.Ia_contrib)
        Flx_Iachain.append(Flx_ChainFiber.Ia_contrib)
    
    
    ######## Extensor spindle characteristics ##################
    
    
        Ext_IaStat.append(Ext_Bag2Fiber.Ia_contrib + Ext_ChainFiber.Ia_contrib)
        Ext_IaDyn.append(Ext_Bag1Fiber.Ia_contrib)
    
        Ext_Ia_output.append(Ext_Spindle.Ia)
        Ext_gammaActivation.append(Ext_Bag1Fiber.f_gamma)
        Ext_d2TT.append(Ext_Bag1Fiber.d2T)
    
        Ext_TT.append(Ext_Bag2Fiber.dT)
        Ext_niv_ac_gamma_dyn.append(Ext_Bag1Fiber.f_gamma)
        Ext_niv_ac_gamma_stat.append(Ext_Bag2Fiber.f_gamma)
        Ext_d2TT.append(Ext_Bag2Fiber.d2T)
    
        Ext_beta.append(Ext_Bag1Fiber.B)
    
        Ext_sign_spring.append(np.sign(Ext_Bag1Fiber.dL - Ext_Bag1Fiber.T / Ext_Bag1Fiber.Ksr))
    
        Ext_abs_spring.append(abs((Ext_Bag2Fiber.dL) - (Ext_Bag2Fiber.T / Ext_Bag2Fiber.Ksr)) ** Ext_Bag2Fiber.a)
    
        Ext_term4.append(Ext_Bag2Fiber.C)
    
        Ext_term5.append(Ext_Spindle.Vm2)
    
        Ext_potSpindle.append(Ext_Spindle.Vm)
    
        Ext_Iabag2.append(Ext_Bag2Fiber.Ia_contrib)
        Ext_Iachain.append(Ext_ChainFiber.Ia_contrib)
    return (Ext_Ia_output, Flx_Ia_output, Ext_L, Ext_IaDyn, Ext_IaStat,
            Ext_potSpindle, dL, d2L, Ext_Iabag2, Ext_Iachain, Ext_abs_spring,
            Ext_sign_spring, Ext_beta)


def make_graph(Ext_Ia_output, Flx_Ia_output, Ext_L, Ext_IaDyn, Ext_IaStat,
               Ext_potSpindle, dL, d2L, Ext_Iabag2, Ext_Iachain, Ext_abs_spring,
               Ext_sign_spring, Ext_beta, dossier_tests, nom_fichier):
    """
    ===================================================================================
    
                          AFFICHAGE 9 subplots
    
    ===================================================================================
    """
    fig, axs = plt.subplots(3, 4, figsize=(10, 8))
    ax1, ax2, ax3, ax4, ax5, ax6, ax7, ax8, ax9, ax10, ax11, ax12 = axs.flatten()
    
    # Graphe du stretch
    ax1.plot(time, Ext_Ia_output, label="IaOutput", color="blue")
    ax1.plot(time, Flx_Ia_output, label="OtherOutput", color="red")  # deuxième courbe
    ax1.set_ylabel("Firing unit")
    ax1.set_xlim(0, 6)
    ax1.set_title("")
    ax1.grid(True)
    ax1.legend()
    
    # Graphe de la réponse Ia
    ax2.plot(time, Ext_L, label="L", color="green")
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("LONGUEUR")
    ax2.grid(True)
    ax2.legend()
    
    ax3.plot(time, Ext_IaDyn, label="IaDyn", color="green")
    ax3.set_xlabel("Time (s)")
    ax3.set_ylabel("Ia Output")
    ax3.grid(True)
    ax3.legend()
    
    ax4.plot(time, Ext_IaStat, label="Ia stat", color="green")
    ax4.set_xlabel("Time (ms)")
    ax4.set_ylabel("Ia Output")
    ax4.grid(True)
    ax4.legend()
    
    ax5.plot(time, Ext_potSpindle, label="Ext_Spindle potentia", color="green")
    ax5.set_xlabel("Time (ms)")
    ax5.set_ylabel("Ia Output")
    ax5.grid(True)
    ax5.legend()
    
    ax6.plot(time, dL, label="dl", color="green")
    ax6.set_xlabel("Time (ms)")
    ax6.set_ylabel("Ia Output")
    ax6.grid(True)
    ax6.legend()
    
    ax7.plot(time, d2L, label="d2L", color="green")
    ax7.set_xlabel("Time (ms)")
    ax7.set_ylabel("Ia Output")
    ax7.grid(True)
    ax7.legend()
    
    ax8.plot(time, Ext_Iabag2, label="bag2 contrib", color="green")
    ax8.set_xlabel("Time (ms)")
    ax8.set_ylabel("Ia Output")
    ax8.grid(True)
    ax8.legend()
    
    ax9.plot(
        time,
        Ext_Iachain,
        label="Ia chain contrib",
        color="green",
    )
    ax9.set_xlabel("Time (ms)")
    ax9.set_ylabel("Ia Output")
    ax9.grid(True)
    ax9.legend()
    
    ax10.plot(time, Ext_abs_spring, label="abs spring", color="green")
    ax10.set_xlabel("Time (ms)")
    ax10.set_ylabel("Ia Output")
    ax10.grid(True)
    ax10.legend()
    
    ax11.plot(time, Ext_sign_spring, label="sign", color="green")
    ax11.set_xlabel("Time (ms)")
    ax11.set_ylabel("Ia Output")
    ax11.grid(True)
    ax11.legend()
    
    ax12.plot(time, Ext_beta, label="beta ", color="green")
    ax12.set_xlabel("Time (ms)")
    ax12.set_ylabel("Ia Output")
    ax12.grid(True)
    ax12.legend()
    
    plt.tight_layout() 
    chemin_image = dossier_tests / nom_fichier
    print("nom_fichier =", repr(nom_fichier))
    print("chemin_image =", repr(str(chemin_image)))
    print("longueur =", len(str(chemin_image)))
    
    plt.savefig(dossier_tests / nom_fichier, dpi=300)
    print("Figure sauvegardée :", dossier_tests / nom_fichier)
    plt.show()


# ==========================================================================
#                                   MAIN
# ==========================================================================
if __name__ == '__main__':

    #import sys
    #from pathlib import Path

    if len(sys.argv) < 4:
        raise ValueError(
            "Usage : python spindleDC.py <dossier_tests> <nom_fichier.png> <chemin_v0.json>"
        )
    dossier_tests = Path(sys.argv[1])
    dossier_tests.mkdir(parents=True, exist_ok=True)
    nom_fichier = sys.argv[2]
    chemin_json = Path(sys.argv[3])
    
    modele = json.loads(Path(chemin_json).read_text(encoding="utf-8"))
    
    # 1. Lire d'abord la durée du mouvement
    movement_time = float(input("The movement consist of a ramp and hold, starting from 0.95 * resting length up until 1.08 * resting length " \
    " choose the movement duration which will also determine the speed (in s) \n"))
    
    # 2. Créer time, Ext_L, Flx_L, dL et d2L
    use_globals(movement_time)
    
    # 3. Lire les autres paramètres
    Ext_gamma_dyn_activation = float(input("Now, choose gamma dynamic fusimotor activation for the extensor muscle, usually fusimotor activation range from 0 to 100 pulse per second : \n"))
    Ext_gamma_stat_activation = float(input("Now, choose gamma static fusimotor activation : \n"))
    Flx_gamma_dyn_activation = float(input("Now, choose gamma dynamic fusimotor activation for the flexor muscle, usually fusimotor activation range from 0 to 100 pulse per second : \n"))
    Flx_gamma_stat_activation = float(input("Now, choose gamma static fusimotor activation : \n"))

    # Crée dt, time, Ext_L, Flx_L, dL et d2L
    
    """
    spindles = Spindles_create(Ext_gamma_dyn_activation,
                               Ext_gamma_stat_activation,
                               Flx_gamma_dyn_activation,
                               Flx_gamma_stat_activation)
    """
    spindles = Spindles_create(
        chemin_json,
        Ext_gamma_dyn_activation,
        Ext_gamma_stat_activation,
        Flx_gamma_dyn_activation,
        Flx_gamma_stat_activation,
    )
    
    
    (Ext_Bag1Fiber, Ext_Bag2Fiber, Ext_ChainFiber,
    Flx_Bag1Fiber, Flx_Bag2Fiber, Flx_ChainFiber,
    Ext_Spindle, Flx_Spindle) = spindles
    
    resultats = simulationListForGrpah(Ext_Bag1Fiber, Ext_Bag2Fiber,
                                       Ext_ChainFiber, Flx_Bag1Fiber, 
                                       Flx_Bag2Fiber, Flx_ChainFiber,
                                       Ext_Spindle, Flx_Spindle)
    
    make_graph(*resultats, dossier_tests, nom_fichier)
