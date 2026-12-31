"""Tests de mame_launch : rompath, résolution tate, commande MAME."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from big_screen import mame_launch  # noqa: E402


def _meta(w: int, h: int, rot: int, joueurs: int = 2, **extra):
    vertical = rot in (90, 270)
    info = {
        "fichier": "x.zip",
        "joueurs": joueurs,
        "rotation": rot,
        "tate": vertical,
        "largeur": w,
        "hauteur": h,
        "res_tate": [h, w] if vertical else [w, h],
    }
    info.update(extra)
    return info


class TestFitResolution(unittest.TestCase):
    def test_native_tate_240x320(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(240, 320, 240, 320), (240, 320))

    def test_pgm_224x448_dans_240x320(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(224, 448, 240, 320), (160, 320))

    def test_raiden_224x256(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(224, 256, 240, 320), (240, 274))

    def test_horizontal_dans_fenetre_portrait(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(256, 224, 240, 320), (240, 210))

    def test_invalid(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(0, 0, 240, 320), (240, 320))

    def test_480x640(self) -> None:
        self.assertEqual(mame_launch.fit_resolution(480, 640, 240, 320), (240, 320))
        self.assertEqual(mame_launch.fit_resolution(480, 640, 480, 640), (480, 640))


class TestDisplayInfo(unittest.TestCase):
    def test_vertical(self) -> None:
        self.assertEqual(mame_launch.game_display_info(_meta(320, 240, 270)), (True, 240, 320))
        self.assertEqual(mame_launch.game_display_info(_meta(280, 224, 90)), (True, 224, 280))

    def test_horizontal(self) -> None:
        self.assertEqual(mame_launch.game_display_info(_meta(256, 224, 0)), (False, 256, 224))

    def test_fallback_res_tate(self) -> None:
        info = mame_launch.game_display_info({"res_tate": [240, 320], "tate": True})
        self.assertEqual(info, (True, 240, 320))

    def test_missing(self) -> None:
        self.assertIsNone(mame_launch.game_display_info(None))
        self.assertIsNone(mame_launch.game_display_info({}))


class TestRompath(unittest.TestCase):
    def test_recursive_and_separator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "Aviation"))
            os.makedirs(os.path.join(tmp, "Shoot", "nested"))
            os.makedirs(os.path.join(tmp, ".cache"))
            rp = mame_launch.build_rompath(tmp)
            parts = rp.split(";")
            self.assertEqual(parts[0], os.path.abspath(tmp))
            self.assertIn(os.path.abspath(os.path.join(tmp, "Aviation")), parts)
            self.assertIn(os.path.abspath(os.path.join(tmp, "Shoot")), parts)
            self.assertIn(os.path.abspath(os.path.join(tmp, "Shoot", "nested")), parts)
            self.assertFalse(any(".cache" in p for p in parts))

    def test_extra_dir_first_and_dedupe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            roms = os.path.join(tmp, "roms")
            extra = os.path.join(tmp, "extra")
            os.makedirs(roms)
            os.makedirs(extra)
            rp = mame_launch.build_rompath(roms, extra_dir=extra)
            parts = rp.split(";")
            self.assertEqual(parts[0], os.path.abspath(extra))
            self.assertEqual(parts[-1], os.path.abspath(roms))
            rp2 = mame_launch.build_rompath(roms, extra_dir=roms)
            self.assertEqual(rp2.split(";").count(os.path.abspath(roms)), 1)


class TestMameCommand(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.roms = os.path.join(self.tmp.name, "roms")
        os.makedirs(self.roms)
        self.archive = os.path.join(self.roms, "ddonpach.zip")
        open(self.archive, "wb").close()
        self.cfg = {
            "CHEMIN_INITIAL": self.roms,
            "LARGEUR_FENETRE": 240,
            "HAUTEUR_FENETRE": 320,
            "MODE_TATE": True,
            "MAME_RESOLUTION_AUTO": True,
            "ROTATION_HORIZONTAUX": "ror",
            "MAME_ARGS_SUPPLEMENTAIRES": "",
        }
        self.meta = {"ddonpach": _meta(320, 240, 270)}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _cmd(self, meta=None, archive=None, **cfg_over):
        cfg = dict(self.cfg)
        cfg.update(cfg_over)
        arch = archive or self.archive
        return mame_launch.build_mame_command(
            arch, cfg, self.meta if meta is None else meta, mame_exe="mame-test"
        )

    def test_vertical_240x320(self) -> None:
        cmd = self._cmd()
        self.assertEqual(cmd[0], "mame-test")
        self.assertIn("-rompath", cmd)
        self.assertEqual(cmd[cmd.index("-rompath") + 1], os.path.abspath(self.roms))
        self.assertIn("ddonpach", cmd)
        self.assertIn("-window", cmd)
        self.assertIn("-skip_gameinfo", cmd)
        self.assertIn("-rotate", cmd)
        self.assertNotIn("-ror", cmd)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x320")
        self.assertIn("-nokeepaspect", cmd)

    def test_pgm_224x448_resized_preserving_ratio(self) -> None:
        meta = {"ddp3": _meta(448, 224, 270)}
        arch = os.path.join(self.roms, "ddp3.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "160x320")
        self.assertIn("-rotate", cmd)

    def test_raiden_fit(self) -> None:
        meta = {"raiden": _meta(256, 224, 270)}
        arch = os.path.join(self.roms, "raiden.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x274")

    def test_horizontal_rotated_ror(self) -> None:
        meta = {"ikari3": _meta(256, 224, 0)}
        arch = os.path.join(self.roms, "ikari3.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch)
        self.assertIn("-ror", cmd)
        self.assertNotIn("-rotate", cmd)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x274")

    def test_horizontal_rotated_rol(self) -> None:
        meta = {"ikari3": _meta(256, 224, 0)}
        arch = os.path.join(self.roms, "ikari3.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch, ROTATION_HORIZONTAUX="rol")
        self.assertIn("-rol", cmd)
        self.assertNotIn("-ror", cmd)

    def test_horizontal_sans_rotation(self) -> None:
        meta = {"ikari3": _meta(256, 224, 0)}
        arch = os.path.join(self.roms, "ikari3.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch, ROTATION_HORIZONTAUX="aucune")
        self.assertNotIn("-ror", cmd)
        self.assertNotIn("-rol", cmd)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x210")

    def test_resolution_auto_false(self) -> None:
        cmd = self._cmd(MAME_RESOLUTION_AUTO=False)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x320")

    def test_unknown_game_fallback(self) -> None:
        arch = os.path.join(self.roms, "inconnu.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta={}, archive=arch)
        self.assertIn("inconnu", cmd)
        self.assertIn("-rotate", cmd)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "240x320")

    def test_extra_args_shlex(self) -> None:
        cmd = self._cmd(MAME_ARGS_SUPPLEMENTAIRES="-autofire -frameskip 1")
        self.assertEqual(cmd[-4:], ["-nokeepaspect", "-autofire", "-frameskip", "1"])

    def test_window_size_changes_fit(self) -> None:
        cmd = self._cmd(LARGEUR_FENETRE=480, HAUTEUR_FENETRE=640)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "480x640")
        meta = {"ddp3": _meta(448, 224, 270)}
        arch = os.path.join(self.roms, "ddp3.zip")
        open(arch, "wb").close()
        cmd = self._cmd(meta=meta, archive=arch, LARGEUR_FENETRE=480, HAUTEUR_FENETRE=640)
        self.assertEqual(cmd[cmd.index("-resolution") + 1], "320x640")

    def test_metadata_file_loading(self) -> None:
        path = os.path.join(self.tmp.name, "meta.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"jeux": {"ddonpach": self.meta["ddonpach"]}}, f)
        loaded = mame_launch.load_rom_metadata(path)
        self.assertIn("ddonpach", loaded)
        self.assertEqual(mame_launch.find_metadata(loaded, "ddonpach.zip")["joueurs"], 2)
        self.assertIsNone(mame_launch.find_metadata(loaded, "absent.zip"))
        self.assertEqual(mame_launch.load_rom_metadata(os.path.join(self.tmp.name, "absent")), {})


class TestFindMame(unittest.TestCase):
    def test_local_binary_found(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = "mame.exe" if sys.platform == "win32" else "mame"
            p = os.path.join(tmp, exe)
            with open(p, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n")
            self.assertEqual(mame_launch.find_mame_executable("auto", tmp), p)

    def test_explicit_missing_path_returned_as_is(self) -> None:
        self.assertEqual(
            mame_launch.find_mame_executable("/chemin/inexistant/mame", "/tmp"),
            "/chemin/inexistant/mame",
        )

    def test_auto_returns_non_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(mame_launch.find_mame_executable("auto", tmp))


if __name__ == "__main__":
    unittest.main()
