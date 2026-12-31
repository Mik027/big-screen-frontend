#!/usr/bin/env python3
"""Génère config/roms_tate.json à partir des ROMs et de `mame -listxml`.

Usage :
    python3 tools/generate_rom_metadata.py                 # scanne roms/ et vérifie les ROMs
    python3 tools/generate_rom_metadata.py --no-verify     # sans lancer -verifyroms
    python3 tools/generate_rom_metadata.py --rom-dir /chemin/roms --output config/roms_tate.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from big_screen.mame_launch import build_rompath, find_mame_executable  # noqa: E402

# Annotations manuelles (MAME ne fournit pas le mode simultané ni la catégorie).
# simultane : True = jouable à plusieurs en même temps ; False = alterné ; None = inconnu.
ANNOTATIONS: dict[str, dict[str, object]] = {
    # Run & gun / action 2-4 joueurs simultanés
    "contra": {"categorie": "Run & gun", "simultane": True},
    "scontra": {"categorie": "Run & gun", "simultane": True},
    "ikari": {"categorie": "Run & gun", "simultane": True},
    "victroad": {"categorie": "Run & gun", "simultane": True},
    "tnk3": {"categorie": "Run & gun", "simultane": True},
    "mercs": {"categorie": "Run & gun", "simultane": True},
    "desertbr": {"categorie": "Run & gun", "simultane": True},
    "fixeight": {"categorie": "Run & gun", "simultane": True},
    "calibr50": {"categorie": "Run & gun", "simultane": True},
    "downtown": {"categorie": "Action", "simultane": True},
    "hbarrel": {"categorie": "Run & gun", "simultane": True},
    "gaiapols": {"categorie": "Beat'em up", "simultane": True},
    "cairblad": {"categorie": "Shoot'em up versus", "simultane": True},
    "commando": {"categorie": "Run & gun", "simultane": False},
    "outzone": {"categorie": "Run & gun", "simultane": False},
    "arknoid2": {"categorie": "Casse-briques", "simultane": False},
    "galaga88": {"categorie": "Shoot'em up", "simultane": False},
    # Shoot'em up verticaux (2 joueurs en alternance)
    "ddonpach": {"categorie": "Shoot'em up", "simultane": False},
    "donpachi": {"categorie": "Shoot'em up", "simultane": False},
    "esprade": {"categorie": "Shoot'em up", "simultane": False},
    "guwange": {"categorie": "Shoot'em up", "simultane": False},
    "ddp3": {"categorie": "Shoot'em up", "simultane": False},
    "ddpdoj": {"categorie": "Shoot'em up", "simultane": False},
    "ddpdojp": {"categorie": "Shoot'em up", "simultane": False},
    "ddp2": {"categorie": "Shoot'em up", "simultane": False},
    "ket": {"categorie": "Shoot'em up", "simultane": False},
    "espgal": {"categorie": "Shoot'em up", "simultane": False},
    "espgal2": {"categorie": "Shoot'em up", "simultane": False},
    "ibara": {"categorie": "Shoot'em up", "simultane": False},
    "ibarablk": {"categorie": "Shoot'em up", "simultane": False},
    "mushisam": {"categorie": "Shoot'em up", "simultane": False},
    "mmpork": {"categorie": "Shoot'em up", "simultane": False},
    "pinkswts": {"categorie": "Shoot'em up", "simultane": False},
    "futari15": {"categorie": "Shoot'em up", "simultane": False},
    "futaribl": {"categorie": "Shoot'em up", "simultane": False},
    "ddpdfk": {"categorie": "Shoot'em up", "simultane": False},
    "dfkbl": {"categorie": "Shoot'em up", "simultane": False},
    "batsugun": {"categorie": "Shoot'em up", "simultane": False},
    "dogyuun": {"categorie": "Shoot'em up", "simultane": False},
    "truxton": {"categorie": "Shoot'em up", "simultane": False},
    "truxton2": {"categorie": "Shoot'em up", "simultane": False},
    "vfive": {"categorie": "Shoot'em up", "simultane": False},
    "fireshrk": {"categorie": "Shoot'em up", "simultane": False},
    "fshark": {"categorie": "Shoot'em up", "simultane": False},
    "twinhawk": {"categorie": "Shoot'em up", "simultane": False},
    "twincobr": {"categorie": "Shoot'em up", "simultane": False},
    "raiden": {"categorie": "Shoot'em up", "simultane": False},
    "raiden2": {"categorie": "Shoot'em up", "simultane": False},
    "raidendx": {"categorie": "Shoot'em up", "simultane": False},
    "viprp1": {"categorie": "Shoot'em up", "simultane": False},
    "rdft": {"categorie": "Shoot'em up", "simultane": False},
    "rdft2": {"categorie": "Shoot'em up", "simultane": False},
    "rfjet": {"categorie": "Shoot'em up", "simultane": False},
    "bgaregga": {"categorie": "Shoot'em up", "simultane": False},
    "bbakraid": {"categorie": "Shoot'em up", "simultane": False},
    "batriderhk": {"categorie": "Shoot'em up", "simultane": False},
    "sstriker": {"categorie": "Shoot'em up", "simultane": False},
    "kingdmgp": {"categorie": "Shoot'em up", "simultane": False},
    "s1945": {"categorie": "Shoot'em up", "simultane": False},
    "s1945ii": {"categorie": "Shoot'em up", "simultane": False},
    "s1945iii": {"categorie": "Shoot'em up", "simultane": False},
    "gunbird": {"categorie": "Shoot'em up", "simultane": False},
    "gunbird2": {"categorie": "Shoot'em up", "simultane": False},
    "dragnblz": {"categorie": "Shoot'em up", "simultane": False},
    "sngkace": {"categorie": "Shoot'em up", "simultane": False},
    "aerofgt": {"categorie": "Shoot'em up", "simultane": False},
    "sonicbom": {"categorie": "Shoot'em up", "simultane": False},
    "vasara": {"categorie": "Shoot'em up", "simultane": False},
    "vasara2": {"categorie": "Shoot'em up", "simultane": False},
    "1941": {"categorie": "Shoot'em up", "simultane": False},
    "1942": {"categorie": "Shoot'em up", "simultane": False},
    "1943": {"categorie": "Shoot'em up", "simultane": False},
    "1943kai": {"categorie": "Shoot'em up", "simultane": False},
    "1943mii": {"categorie": "Shoot'em up", "simultane": False},
    "cyvern": {"categorie": "Shoot'em up", "simultane": False},
    "sengekis": {"categorie": "Shoot'em up", "simultane": False},
    "gstream": {"categorie": "Shoot'em up", "simultane": False},
    "dimahoo": {"categorie": "Shoot'em up", "simultane": False},
    "19xx": {"categorie": "Shoot'em up", "simultane": False},
}


def list_archives(rom_dir: str) -> dict[str, str]:
    """Retourne {stem: nom_fichier} pour les .zip/.7z du dossier (récursif)."""
    archives: dict[str, str] = {}
    for base, subdirs, files in os.walk(rom_dir):
        subdirs[:] = sorted(d for d in subdirs if not d.startswith("."))
        for f in sorted(files):
            if f.startswith(".") or not f.lower().endswith((".zip", ".7z")):
                continue
            stem = os.path.splitext(f)[0]
            if stem not in archives or f.lower().endswith(".zip"):
                archives[stem] = f
    return archives


def mame_version(mame: str) -> str:
    try:
        out = subprocess.run([mame, "-version"], capture_output=True, text=True, timeout=15)
        return (out.stdout or out.stderr).strip().splitlines()[0].split()[0]
    except Exception:  # noqa: BLE001
        return "unknown"


def query_listxml(mame: str, stems: list[str], chunk_size: int = 80) -> ET.Element | None:
    root: ET.Element | None = None
    for i in range(0, len(stems), chunk_size):
        chunk = stems[i : i + chunk_size]
        try:
            out = subprocess.run(
                [mame, "-listxml", *chunk], capture_output=True, text=True, timeout=120
            )
        except Exception as e:  # noqa: BLE001
            print(f"Erreur listxml : {e}", file=sys.stderr)
            continue
        text = out.stdout.strip()
        start = text.find("<?xml")
        if start < 0:
            start = text.find("<mame")
        if start < 0:
            continue
        end = text.rfind("</mame>")
        if end < 0:
            continue
        try:
            part = ET.fromstring(text[start : end + len("</mame>")])
        except ET.ParseError as e:
            print(f"XML invalide : {e}", file=sys.stderr)
            continue
        if root is None:
            root = ET.Element("mame")
        for m in part.findall("machine"):
            root.append(m)
    return root


def verify_roms(mame: str, rom_dir: str, stems: list[str]) -> dict[str, bool | None]:
    rompath = build_rompath(rom_dir)

    def check(stem: str) -> tuple[str, bool | None]:
        try:
            r = subprocess.run(
                [mame, "-rompath", rompath, "-verifyroms", stem],
                capture_output=True,
                text=True,
                timeout=180,
            )
        except Exception:  # noqa: BLE001
            return stem, None
        out = (r.stdout or "") + (r.stderr or "")
        if "No matching systems found" in out or "No romsets found" in out:
            return stem, None
        ok = bool(
            re.search(rf"romset {re.escape(stem)}( \[[^\]]+\])? is (good|best available)", out)
        )
        return stem, ok

    with ThreadPoolExecutor(max_workers=8) as ex:
        return dict(ex.map(check, stems))


def build_metadata(rom_dir: str, mame: str, verify: bool = True) -> dict:
    archives = list_archives(rom_dir)
    stems = sorted(archives)
    root = query_listxml(mame, stems)
    jeux: dict[str, dict] = {}
    if root is None:
        return {"genere_par": "tools/generate_rom_metadata.py", "mame_version": mame_version(mame), "jeux": jeux}
    verifs: dict[str, bool | None] = verify_roms(mame, rom_dir, stems) if verify else {}
    for m in root.findall("machine"):
        name = m.get("name")
        if name not in archives:
            continue
        if m.get("isbios") == "yes" or m.get("isdevice") == "yes" or m.get("runnable") == "no":
            continue
        disp = m.find("display")
        inp = m.find("input")
        drv = m.find("driver")
        try:
            w = int(disp.get("width", 0)) if disp is not None else 0
            h = int(disp.get("height", 0)) if disp is not None else 0
            rot = int(disp.get("rotate", "0")) if disp is not None else 0
        except (TypeError, ValueError):
            w = h = rot = 0
        vertical = rot in (90, 270)
        try:
            joueurs = int(inp.get("players", 0)) if inp is not None else 0
        except (TypeError, ValueError):
            joueurs = 0
        ann = ANNOTATIONS.get(name, {})
        entry = {
            "fichier": archives[name],
            "description": (m.findtext("description") or "").strip(),
            "annee": (m.findtext("year") or "").strip(),
            "editeur": (m.findtext("manufacturer") or "").strip(),
            "clone_de": m.get("cloneof"),
            "joueurs": joueurs,
            "rotation": rot,
            "tate": vertical,
            "largeur": w,
            "hauteur": h,
            "res_tate": [h, w] if vertical else [w, h],
            "statut": (drv.get("status") or "") if drv is not None else "",
            "verifie": verifs.get(name) if verify else None,
            "categorie": ann.get("categorie"),
            "simultane": ann.get("simultane"),
        }
        jeux[name] = entry
    return {
        "genere_par": "tools/generate_rom_metadata.py",
        "mame_version": mame_version(mame),
        "jeux": jeux,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Génère les métadonnées tate/2 joueurs des ROMs.")
    parser.add_argument("--rom-dir", default=os.path.join(ROOT, "roms"))
    parser.add_argument("--output", default=os.path.join(ROOT, "config", "roms_tate.json"))
    parser.add_argument("--mame", default="auto")
    parser.add_argument("--no-verify", action="store_true", help="ne pas lancer -verifyroms")
    args = parser.parse_args()

    mame = find_mame_executable(args.mame, ROOT)
    data = build_metadata(args.rom_dir, mame, verify=not args.no_verify)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    jeux = data["jeux"]
    tate2p = [g for g in jeux.values() if g["tate"] and g["joueurs"] >= 2]
    verifies = [g for g in jeux.values() if g["verifie"]]
    print(
        f"{len(jeux)} jeux analysés, {len(tate2p)} tate 2J+, {len(verifies)} vérifiés -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
