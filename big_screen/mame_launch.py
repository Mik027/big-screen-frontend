"""Préparation des commandes MAME : mode tate, 2 joueurs, résolution adaptée au ratio natif."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from typing import Any

from .paths import PROJECT_ROOT, resolve_path


def load_rom_metadata(path: str | None) -> dict[str, dict[str, Any]]:
    """Charge config/roms_tate.json (ou {} si absent/illisible)."""
    if not path:
        return {}
    full = resolve_path(path)
    if not os.path.isfile(full):
        return {}
    try:
        with open(full, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print(f"Métadonnées ROM illisibles ({full}) : {e}")
        return {}
    jeux = data.get("jeux", data) if isinstance(data, dict) else {}
    return jeux if isinstance(jeux, dict) else {}


def find_metadata(metadata: dict[str, dict[str, Any]] | None, archive_name: str) -> dict[str, Any] | None:
    if not metadata:
        return None
    base = os.path.basename(archive_name)
    stem = os.path.splitext(base)[0]
    meta = metadata.get(stem) or metadata.get(base)
    return meta if isinstance(meta, dict) else None


def find_mame_executable(pref: str = "auto", root: str = PROJECT_ROOT) -> str:
    """Trouve MAME : réglage explicite, binaire local (dossier du projet), puis PATH."""
    pref = (pref or "auto").strip()
    if pref and pref.lower() != "auto":
        p = resolve_path(pref)
        return p if os.path.isfile(p) else pref
    if sys.platform == "win32":
        names = ("mame.exe", "mame64.exe")
    else:
        names = ("mame", "mame64")
    candidates: list[str] = []
    for n in names:
        candidates.append(os.path.join(root, n))
        candidates.append(os.path.join(root, "mame", n))
    for c in candidates:
        if os.path.isfile(c):
            return c
    for n in names + ("mame",):
        found = shutil.which(n)
        if found:
            return found
    return "mame"


def build_rompath(initial_dir: str, extra_dir: str | None = None) -> str:
    """Liste des dossiers de ROMs (récursif) séparés par ';' — format attendu par MAME."""
    root = resolve_path(initial_dir)
    dirs: list[str] = []
    if extra_dir:
        ed = os.path.abspath(extra_dir)
        if os.path.isdir(ed):
            dirs.append(ed)
    if os.path.isdir(root):
        dirs.append(root)
        for base, subdirs, _files in os.walk(root):
            subdirs[:] = sorted(d for d in subdirs if not d.startswith("."))
            for d in subdirs:
                dirs.append(os.path.join(base, d))
    else:
        dirs.append(root)
    seen: set[str] = set()
    out: list[str] = []
    for d in dirs:
        nd = os.path.normpath(os.path.abspath(d))
        if nd not in seen:
            seen.add(nd)
            out.append(nd)
    return ";".join(out)


def fit_resolution(native_w: int, native_h: int, max_w: int, max_h: int) -> tuple[int, int]:
    """Plus grande taille qui conserve le ratio natif et tient dans max_w x max_h."""
    max_w, max_h = max(1, int(max_w)), max(1, int(max_h))
    if native_w <= 0 or native_h <= 0:
        return max_w, max_h
    scale = min(max_w / float(native_w), max_h / float(native_h))
    w = max(1, int(round(native_w * scale)))
    h = max(1, int(round(native_h * scale)))
    return min(w, max_w), min(h, max_h)


def game_display_info(meta: dict[str, Any] | None) -> tuple[bool, int, int] | None:
    """Retourne (vertical_tate, largeur, hauteur) : dimensions tate (portrait) si vertical,
    dimensions horizontales sinon. None si inconnues."""
    if not isinstance(meta, dict):
        return None
    try:
        w = int(meta.get("largeur") or 0)
        h = int(meta.get("hauteur") or 0)
    except (TypeError, ValueError):
        w = h = 0
    rotation = meta.get("rotation")
    try:
        rot = int(rotation) if rotation is not None else 0
    except (TypeError, ValueError):
        rot = 0
    vertical = rot in (90, 270) if rotation is not None else bool(meta.get("tate", False))
    if w > 0 and h > 0:
        return (True, h, w) if vertical else (False, w, h)
    res = meta.get("res_tate")
    if isinstance(res, (list, tuple)) and len(res) == 2:
        try:
            rw, rh = int(res[0]), int(res[1])
        except (TypeError, ValueError):
            return None
        if rw > 0 and rh > 0:
            return bool(meta.get("tate", vertical)), rw, rh
    return None


def compute_window_size(
    meta: dict[str, Any] | None,
    window_w: int,
    window_h: int,
    *,
    mode_tate: bool = True,
    resolution_auto: bool = True,
    rotation_horizontaux: str = "ror",
) -> tuple[int, int]:
    """Taille de fenêtre MAME : ratio natif du jeu ajusté dans la fenêtre du frontend."""
    window_w, window_h = max(1, int(window_w)), max(1, int(window_h))
    if not resolution_auto or not meta:
        return window_w, window_h
    info = game_display_info(meta)
    if info is None:
        return window_w, window_h
    vertical, nat_w, nat_h = info
    if mode_tate and not vertical and str(rotation_horizontaux).lower() in ("ror", "rol"):
        # jeu horizontal pivoté de 90° pour un écran tate
        nat_w, nat_h = nat_h, nat_w
    return fit_resolution(nat_w, nat_h, window_w, window_h)


def build_mame_command(
    archive_path: str,
    cfg: dict[str, Any],
    metadata: dict[str, dict[str, Any]] | None = None,
    *,
    mame_exe: str | None = None,
    project_root: str = PROJECT_ROOT,
) -> list[str]:
    """Construit la commande MAME complète pour un ROM (tate, 2 joueurs, résolution adaptée)."""
    archive_name = os.path.basename(archive_path)
    stem = os.path.splitext(archive_name)[0]
    meta = find_metadata(metadata, archive_name)
    window_w = int(cfg.get("LARGEUR_FENETRE", 240))
    window_h = int(cfg.get("HAUTEUR_FENETRE", 320))
    mode_tate = bool(cfg.get("MODE_TATE", True))
    res_auto = bool(cfg.get("MAME_RESOLUTION_AUTO", True))
    rot_h = str(cfg.get("ROTATION_HORIZONTAUX", "ror")).strip().lower()
    exe = mame_exe or find_mame_executable(str(cfg.get("MAME_EXECUTABLE", "auto")), project_root)
    rompath = build_rompath(
        str(cfg.get("CHEMIN_INITIAL", "roms")),
        extra_dir=os.path.dirname(os.path.abspath(archive_path)),
    )
    cmd: list[str] = [exe, "-rompath", rompath, stem, "-window", "-skip_gameinfo"]
    info = game_display_info(meta) if meta else None
    if mode_tate:
        if info is None or info[0]:
            # jeu vertical (ou inconnu) : MAME affiche le raster vertical à l'endroit
            cmd.append("-rotate")
        elif rot_h in ("ror", "rol"):
            # jeu horizontal sur écran tate : rotation 90° pour occuper la fenêtre portrait
            cmd.append(f"-{rot_h}")
        else:
            cmd.append("-rotate")
    else:
        cmd.append("-rotate")
    w, h = compute_window_size(
        meta,
        window_w,
        window_h,
        mode_tate=mode_tate,
        resolution_auto=res_auto,
        rotation_horizontaux=rot_h,
    )
    cmd.extend(["-resolution", f"{w}x{h}", "-nokeepaspect"])
    extra = cfg.get("MAME_ARGS_SUPPLEMENTAIRES", "") or ""
    if isinstance(extra, (list, tuple)):
        cmd.extend(str(a) for a in extra)
    elif extra.strip():
        cmd.extend(shlex.split(extra))
    return cmd


def launch_mame(
    archive_path: str,
    cfg: dict[str, Any],
    metadata: dict[str, dict[str, Any]] | None = None,
    *,
    project_root: str = PROJECT_ROOT,
) -> list[str]:
    """Lance MAME pour un ROM ; retourne la commande exécutée. Peut lever FileNotFoundError."""
    cmd = build_mame_command(archive_path, cfg, metadata, project_root=project_root)
    subprocess.Popen(cmd, cwd=project_root)
    return cmd
