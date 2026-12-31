"""Tests de la logique Options (bornes) + test Tk si un affichage est disponible."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from big_screen.options import clamp_placement  # noqa: E402


class TestClampPlacement(unittest.TestCase):
    def test_inside_screen_unchanged(self) -> None:
        self.assertEqual(clamp_placement(600, 700, 240, 320, 1920, 1080), (600, 700, 240, 320))

    def test_clamped_to_screen_edges(self) -> None:
        x, y, w, h = clamp_placement(1900, 1000, 240, 320, 1920, 1080)
        self.assertEqual((x, y, w, h), (1680, 760, 240, 320))

    def test_min_size(self) -> None:
        self.assertEqual(clamp_placement(10, 10, 1, 1, 1920, 1080), (10, 10, 120, 160))

    def test_negative(self) -> None:
        self.assertEqual(clamp_placement(-50, -20, 240, 320, 1920, 1080), (0, 0, 240, 320))

    def test_too_large(self) -> None:
        self.assertEqual(clamp_placement(0, 0, 5000, 5000, 1920, 1080), (0, 0, 1920, 1080))


class TestTkOptionsIfDisplay(unittest.TestCase):
    def test_apply_writes_ini_and_signal(self) -> None:
        try:
            import tkinter as tk
        except Exception as e:  # noqa: BLE001
            self.skipTest(f"tkinter indisponible : {e}")
        try:
            root = tk.Tk()
        except Exception as e:  # noqa: BLE001
            self.skipTest(f"pas d'affichage disponible : {e}")
        try:
            from big_screen import config_io, options

            with tempfile.TemporaryDirectory() as tmp:
                ini = os.path.join(tmp, "variables.ini")
                signal = os.path.join(tmp, "signal")
                with open(ini, "w", encoding="utf-8") as f:
                    f.write("X = 10\nY = 20\nLARGEUR_FENETRE = 240\nHAUTEUR_FENETRE = 320\nFPS = 30\n")
                old_vp = config_io.variables_path
                config_io.variables_path = lambda: ini  # type: ignore[assignment]
                try:
                    # InterfaceCoordonnees importe variables_path directement dans options
                    old_opt_vp = options.variables_path
                    options.variables_path = lambda: ini  # type: ignore[assignment]
                    try:
                        app = options.InterfaceCoordonnees(root, signal)
                        app.incrementer("X", 5)
                        self.assertEqual(
                            config_io.read_placement_from_ini(ini), (15, 20, 240, 320, True)
                        )
                        
                        with open(signal, encoding="utf-8") as fh:
                            self.assertEqual(fh.read(), "1")
                        # valeur vide dans l'entrée : ne plante pas et garde la dernière valeur
                        app.LARGEUR_FENETRE_var.set("")
                        app.appliquer_changements()
                        self.assertEqual(
                            config_io.read_placement_from_ini(ini), (15, 20, 240, 320, True)
                        )
                        # très grande valeur : bornée à l'écran
                        app.X_var.set(99999)
                        app.appliquer_changements()
                        x, y, w, h, sans = config_io.read_placement_from_ini(ini)
                        self.assertLessEqual(x + w, app.largeur_ecran)
                        self.assertTrue(sans)
                        app.SANS_CONTOURS_var.set(False)
                        app.appliquer_changements()
                        self.assertFalse(config_io.read_placement_from_ini(ini)[4])
                        app.fermer()
                        self.assertFalse(os.path.exists(signal))
                    finally:
                        options.variables_path = old_opt_vp  # type: ignore[assignment]
                finally:
                    config_io.variables_path = old_vp  # type: ignore[assignment]
        finally:
            try:
                root.destroy()
            except Exception:  # noqa: BLE001
                pass


if __name__ == "__main__":
    unittest.main()
