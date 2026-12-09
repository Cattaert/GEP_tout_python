import numpy as np


class BiomechModel:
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


    def update(self, F_biceps, F_triceps):
            self.couple = (
                F_biceps * self.r_poulie - F_triceps * self.r_poulie
                # - (self.L_avant_bras / 2) * np.cos(self.alpha) * g    modele avec gravité
            )
            # viscosite des muscles (AnimatLab B=1 N.s/m par muscle, Daniel 7 nov):
            # chaque dashpot s'oppose au changement de longueur de son muscle
            # (dL_Flx = -v, dL_Ext = +v) -> couple amortisseur -2*B*v*r_poulie
            self.couple -= 2.0 * self.B * self.v * self.r_poulie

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

   