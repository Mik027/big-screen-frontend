#!/usr/bin/env python3
"""Prépare un dossier `roms/` plat de jeux 2 joueurs tate vérifiés (MAME).

Exemple (collection perso + archive de référence pour les sets manquants/corrompus) :
    python3 tools/prepare_roms_tate.py \
        --source "/chemin/roms" --extra-dir /chemin/sets_0.258 \
        --dest roms --boot-test

Le script :
  1. recense les archives .zip/.7z des dossiers fournis (les --extra-dir ont priorité) ;
  2. interroge `mame -listxml` pour ne garder que les jeux verticaux (rotate 90/270) 2 joueurs et + ;
  3. vérifie chaque set avec `mame -verifyroms` (et éventuellement `-seconds_to_run` avec --boot-test) ;
  4. copie les sets valides dans --dest (à plat) ainsi que les ROMs de périphérique requises
     (pgm.zip, nmk004.zip, skns.zip, etc.) détectées grâce aux erreurs de vérification ;
  5. revérifie tous les jeux dans --dest seul.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
TOOLS = os.path.dirname(os.path.abspath(__file__))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from big_screen.mame_launch import find_mame_executable  # noqa: E402
from generate_rom_metadata import query_listxml  # noqa: E402


def collect_archives(dirs: list[str]) -> dict[str, str]:
    """{stem: chemin} — les dossiers listés en premier ont priorité."""
    out: dict[str, str] = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for base, subdirs, files in os.walk(d):
            subdirs[:] = sorted(s for s in subdirs if not s.startswith("."))
            for f in sorted(files):
                if f.startswith(".") or not f.lower().endswith((".zip", ".7z")):
                    continue
                stem = os.path.splitext(f)[0]
                if stem not in out:
                    out[stem] = os.path.join(base, f)
    return out


def verify_one(mame: str, rompath: str, stem: str) -> tuple[str, bool, str]:
    try:
        r = subprocess.run(
            [mame, "-rompath", rompath, "-verifyroms", stem],
            capture_output=True,
            text=True,
            timeout=180,
        )
    except Exception as e:  # noqa: BLE001
        return stem, False, str(e)
    out = (r.stdout or "") + (r.stderr or "")
    ok = bool(re.search(rf"romset {re.escape(stem)}( \[[^\]]+\])? is (good|best available)", out))
    return stem, ok, out


def verify_all(mame: str, rompath: str, stems: list[str], workers: int = 8) -> dict[str, tuple[bool, str]]:
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda s: verify_one(mame, rompath, s), stems))
    return {s: (ok, out) for s, ok, out in res}


def boot_test(mame: str, rompath: str, stem: str) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            [
                mame, "-rompath", rompath, stem, "-video", "none", "-sound", "none",
                "-nothrottle", "-seconds_to_run", "2", "-skip_gameinfo",
            ],
            capture_output=True,
            text=True,
            timeout=40,
        )
    except Exception as e:  # noqa: BLE001
        return False, str(e)
    out = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    return r.returncode == 0, (out[-1] if out else "")


def main() -> int:
    parser = argparse.ArgumentParser(description="Prépare un pack ROMs 2 joueurs tate vérifié.")
    parser.add_argument("--source", action="append", default=[], help="dossier(s) de ROMs (répétable)")
    parser.add_argument("--extra-dir", action="append", default=[], help="dossier(s) prioritaires (sets corrigés, répétable)")
    parser.add_argument("--dest", default=os.path.join(ROOT, "roms"))
    parser.add_argument("--mame", default="auto")
    parser.add_argument("--boot-test", action="store_true", help="lance chaque jeu 2 s en émulation rapide")
    parser.add_argument("--dry-run", action="store_true", help="affiche la sélection sans copier")
    args = parser.parse_args()

    sources = [os.path.abspath(d) for d in args.source]
    extras = [os.path.abspath(d) for d in args.extra_dir]
    if not sources and not extras:
        parser.error("Indiquez au moins --source ou --extra-dir")

    mame = find_mame_executable(args.mame, ROOT)
    archives = collect_archives(extras + sources)
    print(f"{len(archives)} archives trouvées")
    root = query_listxml(mame, sorted(archives))
    if root is None:
        print("Impossible d'interroger mame -listxml", file=sys.stderr)
        return 1

    candidates: list[tuple[str, str]] = []  # (stem, archive path)
    for m in root.findall("machine"):
        stem = m.get("name")
        if not stem or stem not in archives:
            continue
        if m.get("isbios") == "yes" or m.get("isdevice") == "yes" or m.get("runnable") == "no":
            continue
        disp = m.find("display")
        inp = m.find("input")
        try:
            rot = int(disp.get("rotate", "0")) if disp is not None else 0
            players = int(inp.get("players", 0)) if inp is not None else 0
        except (TypeError, ValueError):
            continue
        if rot in (90, 270) and players >= 2:
            candidates.append((stem, archives[stem]))
    print(f"{len(candidates)} candidats tate 2 joueurs et +")

    all_dirs = [d for d in extras + sources if os.path.isdir(d)]
    # + dossiers enfants (les collections sont parfois rangées en sous-dossiers)
    expanded: list[str] = []
    for d in all_dirs:
        expanded.append(d)
        for base, subdirs, _files in os.walk(d):
            subdirs[:] = sorted(s for s in subdirs if not s.startswith("."))
            for s in subdirs:
                expanded.append(os.path.join(base, s))
    rompath = ";".join(dict.fromkeys(expanded))
    verifs = verify_all(mame, rompath, [s for s, _ in candidates])
    selected = [(s, p) for s, p in candidates if verifs[s][0]]
    print(f"{len(selected)} jeux 2 joueurs tate vérifiés (verifyroms)")

    if args.boot_test:
        boot: dict[str, tuple[bool, str]] = {}
        with ThreadPoolExecutor(max_workers=6) as ex:
            for stem, res in zip([s for s, _ in selected], ex.map(lambda sp: boot_test(mame, rompath, sp[0]), selected)):
                boot[stem] = res
        selected = [(s, p) for s, p in selected if boot[s][0]]
        print(f"{len(selected)} jeux confirmés au démarrage (--boot-test)")

    if args.dry_run:
        for s, _ in selected:
            print("  ", s)
        return 0

    os.makedirs(args.dest, exist_ok=True)
    copied: set[str] = set()
    for stem, path in selected:
        ext = os.path.splitext(path)[1].lower()
        dst = os.path.join(args.dest, stem + ext)
        shutil.copy2(path, dst)
        copied.add(stem)
    print(f"{len(copied)} jeux copiés dans {args.dest}")

    # Boucle : vérifier le dossier seul et ajouter les ROMs de périphérique manquantes.
    by_name = {}
    for d in expanded:
        try:
            for f in os.listdir(d):
                by_name.setdefault(f.lower(), os.path.join(d, f))
        except OSError:
            pass
    for passe in range(1, 4):
        res = verify_all(mame, args.dest, sorted(copied))
        bad = {s: out for s, (ok, out) in res.items() if not ok}
        if not bad:
            break
        manquants: set[str] = set()
        for out in bad.values():
            for m in re.finditer(r"NOT FOUND\s+\(([A-Za-z0-9_\-]+)\)", out):
                manquants.add(m.group(1).lower())
        added = 0
        for name in sorted(manquants):
            for cand in (name + ".zip", name + ".7z"):
                src = by_name.get(cand)
                if src and not os.path.exists(os.path.join(args.dest, cand)):
                    shutil.copy2(src, os.path.join(args.dest, cand))
                    print(f"  + périphérique {cand}")
                    added += 1
        if not added:
            print(f"Passe {passe} : {len(bad)} sets encore invalides dans {args.dest} :")
            for s in sorted(bad)[:20]:
                print("   -", s)
            break

    # Vérification finale dans le dossier de destination seul
    final = verify_all(mame, args.dest, sorted(copied))
    ok = [s for s, (good, _) in final.items() if good]
    ko = [s for s, (good, _) in final.items() if not good]
    print(f"Résultat final : {len(ok)}/{len(copied)} jeux valides dans {args.dest}")
    if ko:
        print("Invalides :", ", ".join(sorted(ko)))
    return 0 if not ko else 2


if __name__ == "__main__":
    raise SystemExit(main())
