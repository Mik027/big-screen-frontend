"""Test d'intégration headless du frontend (SDL dummy) dans un dossier temporaire."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestFrontendHeadless(unittest.TestCase):
    def test_app_headless_navigation_details_launch_and_screenshot(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(home, "assets"))
            shutil.copytree(os.path.join(ROOT, "config"), os.path.join(home, "config"))
            roms = os.path.join(home, "roms")
            os.makedirs(os.path.join(roms, "sous"))
            for name in ("ddonpach.zip", "ddp3.zip", "raiden.zip"):
                open(os.path.join(roms, name), "wb").close()
            open(os.path.join(roms, "sous", "1942.zip"), "wb").close()
            screenshot = os.path.join(home, "ui.png")
            script = r"""
import os, sys
sys.path.insert(0, os.environ["REPO_ROOT"])
import pygame
import big_screen.frontend as fe

app = fe.BigScreenApp()
noms = [e.nom for e in app.elements]
assert app.elements[0].est_dossier and app.elements[0].nom == "sous", noms
assert app.elements[0].fichier == "sous"
par_fichier = {e.fichier: e for e in app.elements}
assert par_fichier["ddonpach.zip"].nom == "DoDonPachi"
assert par_fichier["ddp3.zip"].nom == "DoDonPachi DaiOuJou III (World)"
assert par_fichier["raiden.zip"].nom == "Raiden"

# ligne de détails : 2 joueurs + résolution tate native
el = par_fichier["ddonpach.zip"]
txt = app._details_texte(el)
assert "2J" in txt and "tate 240x320" in txt, txt
el_ddp3 = par_fichier["ddp3.zip"]
txt3 = app._details_texte(el_ddp3)
assert "tate 224x448" in txt3, txt3

# le lancement passe par launch_mame (patché pour ne pas lancer MAME)
captured = {}
def fake_launch(archive_path, cfg, metadata, project_root=None):
    captured["archive"] = archive_path
    return ["mame", archive_path]
fe.launch_mame = fake_launch
cmd = app.lancer_jeu("ddonpach.zip", app.chemin_actuel)
assert cmd and captured["archive"].endswith("ddonpach.zip"), captured
assert app.lancer_jeu("absent.zip", app.chemin_actuel) is None
assert app._message and "introuvable" in app._message

# navigation : explorer un sous-dossier
els = app._explorer_repertoire(os.path.join(app.chemin_actuel, "sous"))
assert [e.fichier for e in els] == ["1942.zip"], els
assert els[0].nom == "1942"

# rendu de quelques frames + capture
app.run(max_frames=3, screenshot_path=os.environ["SCREENSHOT"])
assert os.path.isfile(os.environ["SCREENSHOT"])
surf = pygame.image.load(os.environ["SCREENSHOT"])
assert surf.get_size() == (240, 320), surf.get_size()
couleurs = set()
for x in range(0, 240, 12):
    for y in range(0, 320, 12):
        couleurs.add(tuple(surf.get_at((x, y)))[:3])
assert len(couleurs) > 3, couleurs
print("FRONTEND_OK")
"""
            env = os.environ.copy()
            env.update(
                {
                    "BIG_SCREEN_HOME": home,
                    "REPO_ROOT": ROOT,
                    "SCREENSHOT": screenshot,
                    "SDL_VIDEODRIVER": "dummy",
                    "SDL_AUDIODRIVER": "dummy",
                    "PYGAME_HIDE_SUPPORT_PROMPT": "1",
                    "PYTHONPATH": ROOT,
                }
            )
            env.pop("DISPLAY", None)
            res = subprocess.run(
                [sys.executable, "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            self.assertIn(
                "FRONTEND_OK",
                res.stdout,
                f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}",
            )
            self.assertGreater(os.path.getsize(screenshot), 1000)

    def test_resize_and_options_signal(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(home, "assets"))
            shutil.copytree(os.path.join(ROOT, "config"), os.path.join(home, "config"))
            roms = os.path.join(home, "roms")
            os.makedirs(roms)
            open(os.path.join(roms, "ddonpach.zip"), "wb").close()
            script = r"""
import os, sys
sys.path.insert(0, os.environ["REPO_ROOT"])
import big_screen.frontend as fe
from big_screen import config_io

app = fe.BigScreenApp()
assert app.fenetre.get_size() == (240, 320)
ini = os.path.join(os.environ["BIG_SCREEN_HOME"], "config", "variables.ini")
config_io.update_placement_in_ini(10, 20, 480, 640, True, ini)
sig = config_io.options_signal_path()
with open(sig, "w", encoding="utf-8") as f:
    f.write("1")
app._options_poll_next = 0.0
app._poll_options_signal(10**12)
assert app.fenetre.get_size() == (480, 640), app.fenetre.get_size()
assert open(sig, encoding="utf-8").read().strip() == "0"
os.remove(sig)
app.run(max_frames=1)
print("RESIZE_OK")
"""
            env = os.environ.copy()
            env.update(
                {
                    "BIG_SCREEN_HOME": home,
                    "REPO_ROOT": ROOT,
                    "SDL_VIDEODRIVER": "dummy",
                    "SDL_AUDIODRIVER": "dummy",
                    "PYGAME_HIDE_SUPPORT_PROMPT": "1",
                    "PYTHONPATH": ROOT,
                }
            )
            env.pop("DISPLAY", None)
            res = subprocess.run(
                [sys.executable, "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            self.assertIn("RESIZE_OK", res.stdout, f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")


if __name__ == "__main__":
    unittest.main()
