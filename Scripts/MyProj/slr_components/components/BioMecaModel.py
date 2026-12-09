import numpy as np


class BiomechModel:
    mecanique = "poulie"  # codage d'origine: poulie constante r_poulie
    def __init__(
        self, m: float, L_avant_bras: float, dt, L_FlxMuscle: float, L_ExtMuscle: float,
        B: float = 1.0,
    ):
        self.m = m
        self.L_avant_bras = L_avant_bras
        self.inertie = (1 / 3) * m * (L_avant_bras) ** 2
        self.B = B  # viscosite de chaque muscle N.s/m (AnimatLab: 1.0, Daniel 7 nov)
        self.couple = 0
        self.r_poulie = 0.01  # 1 cm
        self.alpha = 0
        self.couple = 0
        self.a = 0
        self.v = 0
        self.alpha_radian = 0
        self.dt = dt
        self.L = {"Flx": L_FlxMuscle, "Ext": L_ExtMuscle}
        self.dL = {"Flx": 0, "Ext": 0}
        self.d2L = {"Flx": 0, "Ext": 0}
        self.LFlxMuscle_init = self.L["Flx"]
        self.LExtMuscle_init = self.L["Ext"]
        # friction de joint (AnimatLab: coeff 0.01, max force 1 N, static
        # scale 1 — Daniel 13 nov). Défauts OFF (coeff 0): les json sans les
        # clés friction gardent leur comportement exact.
        self.friction_coeff = 0.0
        self._friction_verrou = False
        self.friction_max_force = 1.0
        self.friction_static_scale = 1.0
        self.friction_arm = 0.01
        self.displacement = 0
        """

        Parameters
        ----------
        m : float
            muscle length m
        B : float
            damping coefficient (viscosity) Ns/m
        Kpe : float
            stiffness of the parallel elastic element N/m
        Kse : float
            stiffness of the serie elastic element N/m
        Max_active_tension : float
            maximal active tension N
        amp : float
            to set the shape of the tension stimulus curve
        steepness : float
            to set the shape of the tension stimulus curve
        x_offset : float
            to set the shape of the tension stimulus curve
        y_offset : float
            to set the shape of the tension stimulus curve
        L_rest : float
            rest/optimal length of the muscle m, set the shape of length tension curve m
        L_width : float
            set the shape of length tension curve m
        T : float
            Muscle force output

        """


    def _appliquer_friction(self, F_biceps, F_triceps, v_ang, r_eff):
        """Friction de joint (AnimatLab/Vortex : coeff 0.01, max force 1 N,
        Proportional True, StaticFrictionScale 1 — le bloc <Friction> du aproj
        ArmNS26_14, vérifié le 30 nov).
        IMPLÉMENTATION VORTEX (fix 30 nov, la demande Daniel : « implémente le
        verrou Vortex ») : la friction est une CONTRAINTE de force sur le joint —
        - la force de friction disponible = min(coeff × charge, max_force) ;
        - si la force motrice tangentielle (couple/r_eff) est SOUS cette force,
          le joint est VERROUILLÉ : la vitesse est annulée et le couple net aussi
          (le verrou tient tant que le couple moteur ne dépasse pas le seuil) ;
        - si elle dépasse, le joint bouge, freiné par la friction cinétique.
        C'est ce verrou qui supprime les dérives lentes dans AnimatLab (le
        couple résiduel musculaire ~0,001 N·m est bien sous max_force × r_eff).

        v_ang: vitesse angulaire (rad/s); r_eff: bras de levier du joint (m).
        Ne fait rien si friction_coeff = 0 (json sans friction)."""
        if self.friction_coeff <= 0.0:
            return
        F_charge = abs(F_biceps) + abs(F_triceps)
        if getattr(self, "friction_absolute_lock", False):
            # le verrou à seuil ABSOLU (l'interprétation MaxForce = la force
            # tangentielle max du contact axe-alésage, indépendante de la charge)
            tau_fric = self.friction_max_force * r_eff
        else:
            tau_fric = min(self.friction_coeff * F_charge,
                           self.friction_max_force) * r_eff
        # le couple moteur = le couple avant l'application du friction
        # (le friction est appliqué APRÈS le calcul du couple dans update())
        # le seuil de vitesse du verrou (0 = le verrou ne dépend que du couple) :
        # un v_seuil > 0 limite le verrou aux mouvements LENTS (les dérives) et
        # protège la phase balistique des mouvements rapides (fix 30 nov : le
        # verrou absolu sans seuil de vitesse écrasait la fin des montées)
        v_seuil = getattr(self, "friction_lock_v_seuil", 0.0)
        if (abs(self.couple) <= tau_fric * self.friction_static_scale
                and abs(v_ang) <= v_seuil):
            # VERROU VORTEX : la force motrice ne dépasse pas la friction
            # -> le joint est bloqué : couple et vitesse annulés
            self.couple = 0.0
            self._friction_verrou = True
        else:
            self._friction_verrou = False
            if abs(v_ang) > 0.0:
                # friction cinétique : freinage opposé au mouvement
                self.couple -= np.sign(v_ang) * tau_fric

    def update(self, F_biceps, F_triceps):
            self.couple = (
                F_biceps * self.r_poulie - F_triceps * self.r_poulie
                # - (self.L_avant_bras / 2) * np.cos(self.alpha) * g    modele avec gravité
            )
            # viscosite des muscles (AnimatLab B=1 N.s/m par muscle, Daniel 7 nov):
            # chaque dashpot s'oppose au changement de longueur de son muscle
            # (dL_Flx = -v, dL_Ext = +v) -> couple amortisseur -2*B*v*r_poulie
            self.couple -= 2.0 * self.B * self.v * self.r_poulie
            self._appliquer_friction(F_biceps, F_triceps,
                                     self.v / self.r_poulie, self.r_poulie)
            if getattr(self, "_friction_verrou", False):
                self.v = 0.0   # VERROU VORTEX : la vitesse est forcée à zéro

            self.a = self.r_poulie * self.couple / self.inertie # angular acceleration 2nd newton law * pulley radius to get linear acceleration 
            self.d2L["Flx"] = -self.a 
            self.d2L["Ext"] = +self.a 

            self.v += self.dt * self.a
            self.dL["Flx"] = -self.v
            self.dL["Ext"] = + self.v

            self.displacement += self.dt * self.v 
            self.L["Flx"] = self.LFlxMuscle_init - self.displacement
            self.L["Ext"] = self.LExtMuscle_init + self.displacement

            self.alpha = self.displacement / self.r_poulie  # rad


            if self.alpha > np.radians(130):
                self.alpha = np.radians(130)
                self.v = 0
                self.a = 0
            if self.alpha < 0:
                self.alpha = 0
                self.v = 0
                self.a = 0

    def update_tau(self, F_biceps, F_triceps):
            self.couple = (
                F_biceps * self.r_poulie - F_triceps * self.r_poulie
                # - (self.L_avant_bras / 2) * np.cos(self.alpha) * g    modele avec gravité
            )

    """def update(self, F_biceps, F_triceps):
        self.couple = (
            F_biceps * self.r_poulie - F_triceps * self.r_poulie
            # - (self.L_avant_bras / 2) * np.cos(self.alpha) * g    modele avec gravité
        )

        self.a = self.couple / self.inertie 
        self.v += self.dt * self.a
        self.alpha_radian += self.dt * self.v
        self.alpha = self.alpha_radian * 180 / np.pi

        self.d2L["Flx"] = ((((self.LFlxMuscle_init - self.r_poulie* self.alpha_radian) - (self.L["Flx"])) / self.dt) - self.dL["Flx"]) / self.dt
        self.d2L["Ext"] = ((((self.LExtMuscle_init + self.r_poulie* self.alpha_radian) - (self.L["Ext"])) / self.dt) - self.dL["Ext"]) / self.dt

        self.dL["Flx"] = ((self.LFlxMuscle_init - self.r_poulie* self.alpha_radian) - (self.L["Flx"])) / self.dt
        self.dL["Ext"] = ((self.LExtMuscle_init + self.r_poulie* self.alpha_radian) - (self.L["Ext"])) / self.dt

        self.L["Flx"] = self.LFlxMuscle_init - self.r_poulie* self.alpha_radian
        self.L["Ext"] = self.LExtMuscle_init + self.r_poulie* self.alpha_radian


        if self.alpha > 130:
            self.alpha = 130
            self.v = 0
            self.a = 0
        if self.alpha < 0:
            self.alpha = 0
            self.v = 0
            self.a = 0"""
"""
    def update(self, F_biceps, F_triceps):
        self.couple = (
            F_biceps * self.r_poulie - F_triceps * self.r_poulie
            # - (self.L_avant_bras / 2) * np.cos(self.alpha) * g    modele avec gravité
        )
        self.a = self.couple / self.inertie
        self.v += self.dt * self.a
        self.alpha_radian += self.dt * self.v
        self.alpha = self.alpha_radian * 180 / np.pi

        self.d2L["Ext"] = self.a * self.r_poulie
        self.d2L["Flx"] = -self.a * self.r_poulie

        self.dL["Ext"] += self.dt * self.d2L["Ext"]
        self.dL["Flx"] += self.dt * self.d2L["Flx"]

        self.L["Flx"] += self.dt * self.dL["Flx"]
        self.L["Ext"] += self.dt * self.dL["Ext"]

        if self.alpha > 130:
            self.alpha = 130
            self.v = 0
            self.a = 0
        if self.alpha < 0:
            self.alpha = 0
            self.v = 0
            self.a = 0
"""


class BiomechGeom(BiomechModel):
    """Mecanique GEOMETRIQUE (Daniel 10 nov): tendon a 2 points, sans poulie.

    Remplace le bras de levier constant r_poulie par le levier geometrique
    reel d'un tendon origine (humerus, fixe) -> insertion (avant-bras,
    tourne avec le coude):
        r(alpha) = a*b*sin(alpha)/Lt(alpha)   NUL bras etendu
        Lt(alpha) = sqrt(a^2 + b^2 + 2*a*b*cos(alpha))
    - biceps (flechisseur): origine a_b sur l'humerus, insertion b_b
      (tuberosite radiale) -> se RACCOURCIT en flexion ;
    - triceps (extenseur): olecrane b_t du cote oppose -> S'ALLONGE en
      flexion ;
    - les longueurs musculaires et vitesses vues par spindles et HillMuscle
      sont les grandeurs geometriques reelles ;
    - l'inertie est fournie explicitement (inertie_avant_bras).
    Le choix poulie/geometrique se fait par modele via
    globals_parameters["mecanique"] ("poulie" par defaut).
    """

    mecanique = "geometrique"

    def __init__(self, m, L_avant_bras, dt, L_FlxMuscle, L_ExtMuscle,
                 B=1.0, a_b=0.04, b_b=0.025, a_t=0.05, b_t=0.012,
                 r_min=0.005, inertie=None):
        super().__init__(m, L_avant_bras, dt, L_FlxMuscle, L_ExtMuscle, B=B)
        self.a_b = a_b
        self.b_b = b_b
        self.a_t = a_t
        self.b_t = b_t
        self.r_min = r_min
        if inertie is not None:
            self.inertie = inertie
        self.v_ang = 0.0          # vitesse angulaire rad/s
        self.alpha_radian = 0.0   # angle du coude rad (0 = extension)
        self.Lt_b0 = self._lt(a_b, b_b, 0.0)
        self.Lt_t0 = self._lt_ext(a_t, b_t, 0.0)

    @staticmethod
    def _lt(a, b, alpha):
        return np.sqrt(a * a + b * b + 2.0 * a * b * np.cos(alpha))

    @staticmethod
    def _lt_ext(a, b, alpha):
        # FIX 13 nov (Daniel): le triceps (olecrane du cote OPPOSE) S'ALLONGE
        # en flexion — l'ancienne formule (+2ab.cos, la meme que le biceps)
        # faisait se RACCOURCIR le tendon triceps: le spindle Ext voyait un
        # muscle qui se relachait -> ExtIa muette pendant la flexion
        # (hyperpolarisation -65 clippée), frein mort, butée.
        return np.sqrt(a * a + b * b - 2.0 * a * b * np.cos(alpha))

    @staticmethod
    def _rt(a, b, alpha, lt=None):
        if lt is None:
            lt = BiomechGeom._lt(a, b, alpha)
        return a * b * np.sin(alpha) / lt

    def update(self, F_biceps, F_triceps):
        alpha = self.alpha_radian
        Lt_b = self._lt(self.a_b, self.b_b, alpha)
        Lt_t = self._lt_ext(self.a_t, self.b_t, alpha)
        r_b = max(self._rt(self.a_b, self.b_b, alpha), self.r_min)
        r_t = max(self._rt(self.a_t, self.b_t, alpha, lt=Lt_t), self.r_min)
        self.couple = F_biceps * r_b - F_triceps * r_t
        # friction de joint (Daniel 13 nov): bras = le levier minimal
        self._appliquer_friction(F_biceps, F_triceps, self.v_ang, self.r_min)
        if getattr(self, "_friction_verrou", False):
            self.v_ang = 0.0   # VERROU VORTEX : la vitesse est forcée à zéro

        # vitesses de variation de longueur des trajets (m/s) -> HillMuscle
        # dLt/dalpha = -+ a*b*sin(alpha)/Lt
        dL_flx = (-self.a_b * self.b_b * np.sin(alpha) / Lt_b) * self.v_ang
        dL_ext = (+self.a_t * self.b_t * np.sin(alpha) / Lt_t) * self.v_ang

        self.a = self.couple / self.inertie   # rad/s2
        self.v_ang += self.dt * self.a
        alpha_new = alpha + self.dt * self.v_ang

        borne = False
        if alpha_new > np.radians(130):
            alpha_new = np.radians(130)
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        if alpha_new < 0.0:
            alpha_new = 0.0
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        self.alpha_radian = alpha_new
        if borne:
            dL_flx = 0.0
            dL_ext = 0.0

        dL_flx_old = self.dL["Flx"]
        dL_ext_old = self.dL["Ext"]
        self.L["Flx"] = self.LFlxMuscle_init - (self.Lt_b0 - Lt_b)
        self.L["Ext"] = self.LExtMuscle_init + (Lt_t - self.Lt_t0)
        self.dL["Flx"] = dL_flx
        self.dL["Ext"] = dL_ext
        self.d2L["Flx"] = (dL_flx - dL_flx_old) / self.dt
        self.d2L["Ext"] = (dL_ext - dL_ext_old) / self.dt
        self.displacement = self.alpha_radian
        self.v = self.v_ang
        self.alpha = self.alpha_radian  # rad (le collecteur lit mech.alpha)


class BiomechGeom3D(BiomechModel):
    """Géométrie 3D EXACTE d'AnimatLab (extraction ArmNS26h_50 aproj, 16 nov).

    Remplace le modèle 2D « insertion sur l'axe » (r = a.b.sin(a)/Lt) par les
    positions 3D réelles des origines/insertions relatives au centre de
    rotation du coude. L'avant-bras tourne autour de l'axe X du repère.

    Coordonnées extraites du .aproj (mm, repères locaux des bodies) :
    - coude (joint Elbow, repère avant-bras) : [0.039, 9.311, 139.53]
    - origine avant-bras dans le repère humérus : [5.94, 3.78, -284.08]
      -> coude dans le repère humérus : [5.98, 13.09, -144.55]
    - insertion biceps (Term_biceps1)   : [-19.823, 27.478, 94.066]
    - insertion triceps (Term_triceps1) : [0.743, -1.627, 180.95]
    - origine biceps (init_biceps1)     : [0, -26.54, 150.68]
    - origine triceps (init_Triceps1)   : [0, 21.48, 151.13]
    - masse avant-bras AnimatLab : 0.802 kg (vs 1.7 kg hypothèse antérieure)

    Propriétés clés vérifiées numériquement :
    - leviers NON NULS bras tendu (biceps ~10.3 mm, triceps ~14.0 mm) —
      l'insertion biceps est 18 mm ANTÉRIEURE à l'axe de l'os ;
    - le biceps SE RACCOURCIT et le triceps S'ALLONGE en flexion avec la
      MÊME convention de rotation (le fix _lt_ext devient inutile) ;
    - distances au coude : b_biceps 52.8 mm (2.69 cm hors axe),
      b_triceps 42.8 mm, a_biceps 298.4 mm, a_triceps 295.8 mm.

    Le choix se fait par globals_parameters["mecanique"] = "geometrique3d".
    """

    mecanique = "geometrique3d"

    def __init__(self, m, L_avant_bras, dt, L_FlxMuscle, L_ExtMuscle,
                 B=1.0, inertie=None,
                 coude=(0.0000387, 9.311, 139.53),
                 fore_lp_hum=(5.94, 3.78, -284.08),
                 org_b=(0.0, -26.54, 150.68),
                 ins_b=(-19.823, 27.478, 94.066),
                 org_t=(0.0, 21.48, 151.13),
                 ins_t=(0.743, -1.627, 180.95),
                 alpha_max=130.0, alpha_min=0.0):
        super().__init__(m, L_avant_bras, dt, L_FlxMuscle, L_ExtMuscle, B=B)
        coude = np.asarray(coude, dtype=float)
        fore_lp_hum = np.asarray(fore_lp_hum, dtype=float)
        # vecteurs RELATIFS au centre de rotation du coude (mm -> m)
        self.b_b = (np.asarray(ins_b, dtype=float) - coude) * 1e-3
        self.b_t = (np.asarray(ins_t, dtype=float) - coude) * 1e-3
        coude_hum = fore_lp_hum + coude
        self.a_b = (np.asarray(org_b, dtype=float) - coude_hum) * 1e-3
        self.a_t = (np.asarray(org_t, dtype=float) - coude_hum) * 1e-3
        self.alpha_max = np.radians(alpha_max)
        self.alpha_min = np.radians(alpha_min)
        if inertie is not None:
            self.inertie = inertie
        self.v_ang = 0.0
        self.alpha_radian = 0.0
        self.Lt_b0 = self._lt_b(0.0)
        self.Lt_t0 = self._lt_t(0.0)

    def _ins_hum(self, b_vec, alpha):
        """Position de l'insertion dans le repère humérus à l'angle alpha
        (rotation de l'avant-bras autour de l'axe X passant par le coude).
        Les vecteurs sont relatifs au coude: l'insertion tourne, l'origine
        est fixe."""
        c, s = np.cos(alpha), np.sin(alpha)
        return np.array([b_vec[0],
                         c * b_vec[1] - s * b_vec[2],
                         s * b_vec[1] + c * b_vec[2]])

    def _lt_b(self, alpha):
        return np.linalg.norm(self.a_b - self._ins_hum(self.b_b, alpha))

    def _lt_t(self, alpha):
        return np.linalg.norm(self.a_t - self._ins_hum(self.b_t, alpha))

    @staticmethod
    def _levier(a_vec, i_vec):
        """Bras de levier du tendon origine->insertion autour de l'axe X
        passant par le coude (vecteurs relatifs au coude, m).
        r = |((I-C) x u) . X| avec u la direction du tendon."""
        u = a_vec - i_vec
        n = np.linalg.norm(u)
        if n < 1e-12:
            return 0.0
        u = u / n
        # (I x u).X = I_y*u_z - I_z*u_y
        return abs(i_vec[1] * u[2] - i_vec[2] * u[1])

    def _dlt(self, alpha, muscle):
        """dLt/dalpha par différence centrale (robuste, h=1e-6 rad)."""
        h = 1e-6
        f = self._lt_b if muscle == "b" else self._lt_t
        return (f(alpha + h) - f(alpha - h)) / (2.0 * h)

    def update(self, F_biceps, F_triceps):
        alpha = self.alpha_radian
        Lt_b = self._lt_b(alpha)
        Lt_t = self._lt_t(alpha)
        r_b = self._levier(self.a_b, self._ins_hum(self.b_b, alpha))
        r_t = self._levier(self.a_t, self._ins_hum(self.b_t, alpha))
        self.couple = F_biceps * r_b - F_triceps * r_t
        # friction de joint (Daniel 13 nov): bras = levier biceps moyen
        self._appliquer_friction(F_biceps, F_triceps, self.v_ang,
                                 max(r_b, 0.005))
        if getattr(self, "_friction_verrou", False):
            self.v_ang = 0.0   # VERROU VORTEX : la vitesse est forcée à zéro

        # vitesses de variation des trajets (m/s) -> HillMuscle/spindles
        dL_flx = self._dlt(alpha, "b") * self.v_ang
        dL_ext = self._dlt(alpha, "t") * self.v_ang

        self.a = self.couple / self.inertie   # rad/s2
        self.v_ang += self.dt * self.a
        alpha_new = alpha + self.dt * self.v_ang

        borne = False
        if alpha_new > self.alpha_max:
            alpha_new = self.alpha_max
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        if alpha_new < self.alpha_min:
            alpha_new = self.alpha_min
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        self.alpha_radian = alpha_new
        if borne:
            dL_flx = 0.0
            dL_ext = 0.0

        dL_flx_old = self.dL["Flx"]
        dL_ext_old = self.dL["Ext"]
        # le modèle ne voit que les VARIATIONS de trajet (Lt0 = référence)
        self.L["Flx"] = self.LFlxMuscle_init - (self.Lt_b0 - Lt_b)
        self.L["Ext"] = self.LExtMuscle_init + (Lt_t - self.Lt_t0)
        self.dL["Flx"] = dL_flx
        self.dL["Ext"] = dL_ext
        self.d2L["Flx"] = (dL_flx - dL_flx_old) / self.dt
        self.d2L["Ext"] = (dL_ext - dL_ext_old) / self.dt
        self.displacement = self.alpha_radian
        self.v = self.v_ang
        self.alpha = self.alpha_radian  # rad (le collecteur lit mech.alpha)

   