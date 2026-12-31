"""Vérifie la cohérence des données du dépôt (config, métadonnées, liste, assets)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class TestRepoData(unittest.TestCase):
    def test_version(self) -> None:
        import big_screen

        self.assertEqual(big_screen.__version__, "2.0.0")
        res = subprocess.run(
            [sys.executable, os.path.join(ROOT, "main.py"), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("2.0.0", res.stdout)

    def test_assets_present(self) -> None:
        for name in ("bg.jpg", "header.png", "footer.png", "bg.mp4", "attract.mp4", "icon.png"):
            path = os.path.join(ROOT, "assets", name)
            self.assertTrue(os.path.isfile(path), name)
            self.assertGreater(os.path.getsize(path), 100, name)

    def test_config_defaults(self) -> None:
        from big_screen.config_io import load_variables_namespace, read_placement_from_ini

        cfg = load_variables_namespace(os.path.join(ROOT, "config", "variables.ini"))
        self.assertEqual(int(cfg["LARGEUR_FENETRE"]), 240)
        self.assertEqual(int(cfg["HAUTEUR_FENETRE"]), 320)
        self.assertTrue(bool(cfg["MODE_TATE"]))
        self.assertTrue(bool(cfg["MAME_RESOLUTION_AUTO"]))
        self.assertEqual(cfg["ROTATION_HORIZONTAUX"], "ror")
        self.assertEqual(cfg["CHEMIN_METADONNEES_JEUX"], "config/roms_tate.json")
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "config", "variables.ini")))
        x, y, w, h, sans = read_placement_from_ini(os.path.join(ROOT, "config", "variables.ini"))
        self.assertEqual((w, h), (240, 320))
        self.assertTrue(sans)

    def test_metadata_and_list_consistent(self) -> None:
        meta_path = os.path.join(ROOT, "config", "roms_tate.json")
        with open(meta_path, encoding="utf-8") as f:
            data = json.load(f)
        jeux = data["jeux"]
        self.assertGreaterEqual(len(jeux), 200)
        ddp = jeux["ddonpach"]
        self.assertEqual(ddp["fichier"], "ddonpach.zip")
        self.assertEqual(ddp["joueurs"], 2)
        self.assertTrue(ddp["tate"])
        self.assertEqual(ddp["res_tate"], [240, 320])
        self.assertTrue(ddp["verifie"])
        self.assertEqual(jeux["ddp3"]["res_tate"], [224, 448])
        for stem, g in jeux.items():
            self.assertTrue(g["tate"], stem)
            self.assertGreaterEqual(g["joueurs"], 2, stem)
            self.assertEqual(len(g["res_tate"]), 2, stem)
            self.assertNotEqual(g["res_tate"][0], 0, stem)

        mapping = {}
        with open(os.path.join(ROOT, "config", "liste_jeux.txt"), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                self.assertIn(";", line)
                archive, nom = line.split(";", 1)
                mapping[archive.strip()] = nom.strip()
        missing = [g["fichier"] for g in jeux.values() if g["fichier"] not in mapping]
        self.assertEqual(missing, [])
        noms = [v.lower() for v in mapping.values()]
        self.assertEqual(len(noms), len(set(noms)), "noms affichés en double dans liste_jeux.txt")


if __name__ == "__main__":
    unittest.main()
