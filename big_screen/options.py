"""Réglages position / taille / contours (Tk) — écrit dans config/variables.ini."""
from __future__ import annotations

import atexit
import os
import tkinter as tk
from tkinter import ttk

from .config_io import (
    options_signal_path,
    read_placement_from_ini,
    update_placement_in_ini,
    variables_path,
)
from .mame_windows import place_mame_windows
from .paths import chdir_project

MIN_W = 120
MIN_H = 160


def clamp_placement(
    x: int, y: int, w: int, h: int, screen_w: int, screen_h: int
) -> tuple[int, int, int, int]:
    """Ramène la fenêtre dans l'écran avec une taille minimale raisonnable."""
    screen_w = max(1, int(screen_w))
    screen_h = max(1, int(screen_h))
    w = max(min(MIN_W, screen_w), min(int(w), screen_w))
    h = max(min(MIN_H, screen_h), min(int(h), screen_h))
    x = max(0, min(int(x), max(0, screen_w - w)))
    y = max(0, min(int(y), max(0, screen_h - h)))
    return x, y, w, h


class InterfaceCoordonnees:
    def __init__(self, master: tk.Tk, signal_path: str | None = None) -> None:
        self.master = master
        self.signal_path = signal_path or options_signal_path()
        master.title("Options Big Screen")
        self.largeur_ecran = master.winfo_screenwidth()
        self.hauteur_ecran = master.winfo_screenheight()

        x, y, w, h, sans = read_placement_from_ini(variables_path())
        self._last = (x, y, w, h, sans)

        self.X_var = tk.IntVar(value=x)
        self.Y_var = tk.IntVar(value=y)
        self.LARGEUR_FENETRE_var = tk.IntVar(value=w)
        self.HAUTEUR_FENETRE_var = tk.IntVar(value=h)
        self.SANS_CONTOURS_var = tk.BooleanVar(value=sans)

        vcmd = (master.register(self.valider_entree), "%P")
        self._add_row(0, "Coordonnée X:", self.X_var, vcmd, "X", 0, self.largeur_ecran)
        self._add_row(1, "Coordonnée Y:", self.Y_var, vcmd, "Y", 0, self.hauteur_ecran)
        self._add_row(
            2, "Largeur:", self.LARGEUR_FENETRE_var, vcmd, "LARGEUR_FENETRE", 1, self.largeur_ecran
        )
        self._add_row(
            3, "Hauteur:", self.HAUTEUR_FENETRE_var, vcmd, "HAUTEUR_FENETRE", 1, self.hauteur_ecran
        )

        ttk.Checkbutton(
            master, text="Sans contours", variable=self.SANS_CONTOURS_var, command=self.appliquer_changements
        ).grid(row=4, column=0, columnspan=3, padx=5, pady=5, sticky="w")
        ttk.Button(master, text="Appliquer", command=self.appliquer_changements).grid(
            row=5, column=0, columnspan=5, padx=5, pady=5
        )

        self._ecrire_signal("0")
        master.protocol("WM_DELETE_WINDOW", self.fermer)

    def _add_row(
        self,
        row: int,
        label: str,
        var: tk.IntVar,
        vcmd: tuple,
        cle: str,
        mini: int,
        maxi: int,
    ) -> None:
        entry = ttk.Entry(
            self.master, textvariable=var, width=10, validate="key", validatecommand=vcmd
        )
        entry.grid(row=row, column=1, padx=5, pady=5)
        ttk.Label(self.master, text=label).grid(row=row, column=0, padx=5, pady=5)
        ttk.Scale(
            self.master,
            from_=mini,
            to=maxi,
            variable=var,
            orient=tk.HORIZONTAL,
            command=lambda v, c=cle: self.mise_a_jour_arrondi(c, v),
        ).grid(row=row, column=2, padx=5, pady=5)
        ttk.Button(
            self.master, text="+", command=lambda c=cle: self.incrementer(c, 1)
        ).grid(row=row, column=3, padx=2, pady=5)
        ttk.Button(
            self.master, text="-", command=lambda c=cle: self.incrementer(c, -1)
        ).grid(row=row, column=4, padx=2, pady=5)

    @staticmethod
    def valider_entree(valeur: str) -> bool:
        return valeur.isdigit() or valeur == ""

    def _lire_var(self, var: tk.IntVar, fallback: int) -> int:
        try:
            return int(var.get())
        except (tk.TclError, ValueError):
            return fallback

    def _var_pour(self, parametre: str) -> tk.IntVar:
        return {
            "X": self.X_var,
            "Y": self.Y_var,
            "LARGEUR_FENETRE": self.LARGEUR_FENETRE_var,
            "HAUTEUR_FENETRE": self.HAUTEUR_FENETRE_var,
        }[parametre]

    def mise_a_jour_arrondi(self, parametre: str, valeur: str) -> None:
        try:
            v = int(float(valeur))
        except (TypeError, ValueError):
            return
        self._var_pour(parametre).set(v)
        self.appliquer_changements()

    def incrementer(self, parametre: str, delta: int) -> None:
        var = self._var_pour(parametre)
        idx = ["X", "Y", "LARGEUR_FENETRE", "HAUTEUR_FENETRE"].index(parametre)
        actuel = self._lire_var(var, self._last[idx])
        var.set(actuel + delta)
        self.appliquer_changements()

    def appliquer_changements(self) -> None:
        x = self._lire_var(self.X_var, self._last[0])
        y = self._lire_var(self.Y_var, self._last[1])
        lw = self._lire_var(self.LARGEUR_FENETRE_var, self._last[2])
        lh = self._lire_var(self.HAUTEUR_FENETRE_var, self._last[3])
        try:
            sans = bool(self.SANS_CONTOURS_var.get())
        except tk.TclError:
            sans = self._last[4]
        x, y, lw, lh = clamp_placement(x, y, lw, lh, self.largeur_ecran, self.hauteur_ecran)
        self.X_var.set(x)
        self.Y_var.set(y)
        self.LARGEUR_FENETRE_var.set(lw)
        self.HAUTEUR_FENETRE_var.set(lh)
        self._last = (x, y, lw, lh, sans)
        update_placement_in_ini(x, y, lw, lh, sans, variables_path())
        place_mame_windows(x, y, lw, lh, sans, skip_diemwin=False, resize=False, center=True)
        self._ecrire_signal("1")

    def _ecrire_signal(self, valeur: str) -> None:
        try:
            with open(self.signal_path, "w", encoding="utf-8") as f:
                f.write(valeur)
        except OSError:
            pass

    def fermer(self) -> None:
        self._supprimer_signal()
        try:
            self.master.destroy()
        except tk.TclError:
            pass

    def _supprimer_signal(self) -> None:
        try:
            os.remove(self.signal_path)
        except OSError:
            pass


def _cleanup(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def run() -> None:
    chdir_project()
    signal_path = options_signal_path()
    atexit.register(_cleanup, signal_path)
    root = tk.Tk()
    app = InterfaceCoordonnees(root, signal_path)
    root.mainloop()
    _cleanup(signal_path)


if __name__ == "__main__":
    run()
