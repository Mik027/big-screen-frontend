"""Tests de config_io (variables.ini, placement, fichier signal)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from big_screen import config_io  # noqa: E402


class TestConfigIo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "variables.ini")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_defaults_when_missing(self) -> None:
        cfg = config_io.load_variables_namespace(self.path)
        self.assertEqual(cfg["LARGEUR_FENETRE"], 240)
        self.assertEqual(cfg["HAUTEUR_FENETRE"], 320)
        self.assertTrue(cfg["MODE_TATE"])
        self.assertEqual(cfg["MAME_RESOLUTION_AUTO"], True)
        self.assertEqual(cfg["TOUCHE_ENTREE"], config_io.pygame.K_LCTRL)

    def test_load_custom_and_merge_defaults(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(
                'LARGEUR_FENETRE = 480\n'
                'HAUTEUR_FENETRE = 640\n'
                'MODE_TATE = False\n'
                'TOUCHE_ENTREE = pygame.K_SPACE\n'
                'CHEMIN_INITIAL = "mes_roms"\n'
            )
        cfg = config_io.load_variables_namespace(self.path)
        self.assertEqual(cfg["LARGEUR_FENETRE"], 480)
        self.assertEqual(cfg["HAUTEUR_FENETRE"], 640)
        self.assertFalse(cfg["MODE_TATE"])
        self.assertEqual(cfg["TOUCHE_ENTREE"], config_io.pygame.K_SPACE)
        self.assertEqual(cfg["CHEMIN_INITIAL"], "mes_roms")
        # clés absentes complétées par les défauts
        self.assertEqual(cfg["FPS"], 30)
        self.assertEqual(cfg["SANS_CONTOURS"], True)

    def test_invalid_file_falls_back_to_defaults(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("ceci n'est pas du python !!!\n")
        cfg = config_io.load_variables_namespace(self.path)
        self.assertEqual(cfg["LARGEUR_FENETRE"], 240)
        self.assertTrue(cfg["MODE_TATE"])

    def test_read_placement(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(
                "# commentaire\nX = 12\nY = 34\nLARGEUR_FENETRE = 480\n"
                "HAUTEUR_FENETRE = 640\nSANS_CONTOURS = False\nAUTRE = 1\n"
            )
        self.assertEqual(
            config_io.read_placement_from_ini(self.path), (12, 34, 480, 640, False)
        )

    def test_read_placement_missing_file(self) -> None:
        self.assertEqual(
            config_io.read_placement_from_ini(self.path), (10, 10, 240, 320, True)
        )

    def test_update_placement_preserves_rest(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(
                "# en-tête\nX = 1\nY = 2\nLARGEUR_FENETRE = 240\n"
                "HAUTEUR_FENETRE = 320\nFPS = 30\nTOUCHE_HAUT = pygame.K_UP\n"
            )
        config_io.update_placement_in_ini(100, 200, 480, 640, False, self.path)
        
        with open(self.path, encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn("# en-tête", content)
        self.assertIn("FPS = 30", content)
        self.assertIn("TOUCHE_HAUT = pygame.K_UP", content)
        self.assertEqual(
            config_io.read_placement_from_ini(self.path), (100, 200, 480, 640, False)
        )
        # lignes non dupliquées
        self.assertEqual(content.count("X = "), 1)
        self.assertEqual(content.count("LARGEUR_FENETRE = "), 1)
        self.assertEqual(content.count("SANS_CONTOURS = "), 1)

    def test_update_placement_appends_missing_keys(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("FPS = 30\n")
        config_io.update_placement_in_ini(5, 6, 240, 320, True, self.path)
        self.assertEqual(
            config_io.read_placement_from_ini(self.path), (5, 6, 240, 320, True)
        )

    def test_signal_path_is_deterministic(self) -> None:
        p1 = config_io.options_signal_path()
        p2 = config_io.options_signal_path()
        self.assertEqual(p1, p2)
        self.assertTrue(os.path.basename(p1).startswith("bs_options_"))


if __name__ == "__main__":
    unittest.main()
