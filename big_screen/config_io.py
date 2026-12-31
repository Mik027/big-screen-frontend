"""Lecture/écriture de config/variables.ini (variables Python + placement sans exécution)."""
from __future__ import annotations

import hashlib
import os
import tempfile
from typing import Any

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from .paths import PROJECT_ROOT  # noqa: E402


def variables_path() -> str:
    return os.path.join(PROJECT_ROOT, "config", "variables.ini")


# Fichier signal unique par projet, pour remplacer les fichiers temporaires aléatoires.
def options_signal_path() -> str:
    digest = hashlib.md5(PROJECT_ROOT.encode("utf-8")).hexdigest()[:12]
    return os.path.join(tempfile.gettempdir(), f"bs_options_{digest}")


def default_variables() -> dict[str, Any]:
    return {
        "X": 600,
        "Y": 700,
        "LARGEUR_FENETRE": 240,
        "HAUTEUR_FENETRE": 320,
        "SANS_CONTOURS": True,
        "CHEMIN_INITIAL": "roms",
        "UTILISER_VIDEO": False,
        "CHEMIN_VIDEO": "assets/bg.mp4",
        "UTILISER_COULEUR_FOND": True,
        "COULEUR_FOND": "#ffd600",
        "CHEMIN_IMAGE_FOND": "assets/bg.jpg",
        "CHEMIN_IMAGE_ATTRACT": "assets/bg.jpg",
        "CHEMIN_IMAGE_HEADER": "assets/header.png",
        "MARGE_HEADER": 8,
        "MARGE_HEADER_HAUT": 8,
        "CHEMIN_IMAGE_FOOTER": "assets/footer.png",
        "CHEMIN_LISTE_JEUX": "config/liste_jeux.txt",
        "CHEMIN_METADONNEES_JEUX": "config/roms_tate.json",
        "TAILLE_POLICE": 20,
        "HAUTEUR_LIGNE": 25,
        "MAX_LIGNES": 10,
        "VITESSE_DEFILEMENT": 10,
        "FPS": 30,
        "VITESSE_DEFILEMENT_HORIZONTAL": 0.5,
        "CHEMIN_VIDEO_ATTRACT": "assets/attract.mp4",
        "TOUCHE_HAUT": pygame.K_UP,
        "TOUCHE_BAS": pygame.K_DOWN,
        "TOUCHE_GAUCHE": pygame.K_LEFT,
        "TOUCHE_DROITE": pygame.K_RIGHT,
        "TOUCHE_ENTREE": pygame.K_LCTRL,
        "TOUCHE_RETOUR": pygame.K_LALT,
        # --- v2.0 : mode tate / lancement MAME ---
        "MODE_TATE": True,
        "MAME_EXECUTABLE": "auto",
        "MAME_RESOLUTION_AUTO": True,
        "ROTATION_HORIZONTAUX": "ror",
        "MAME_ARGS_SUPPLEMENTAIRES": "",
        "AFFICHER_DETAILS_JEU": True,
    }


def load_variables_namespace(path: str | None = None) -> dict[str, Any]:
    """Charge variables.ini (les valeurs peuvent référencer pygame.K_*), complété par les défauts."""
    path = path or variables_path()
    cfg = default_variables()
    if not os.path.isfile(path):
        return cfg
    ns: dict[str, Any] = {"pygame": pygame}
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            src = f.read()
        exec(compile(src, path, "exec"), ns)
    except Exception as e:  # noqa: BLE001 - fichier utilisateur
        print(f"Erreur dans {path} : {e}. Valeurs par défaut utilisées.")
        return cfg
    for key, value in ns.items():
        if not key.startswith("__"):
            cfg[key] = value
    return cfg


def read_placement_from_ini(path: str | None = None) -> tuple[int, int, int, int, bool]:
    """Lit X, Y, LARGEUR_FENETRE, HAUTEUR_FENETRE et SANS_CONTOURS sans exécuter le fichier."""
    path = path or variables_path()
    x, y, w, h = 10, 10, 240, 320
    sans_contours = True
    if not os.path.isfile(path):
        return x, y, w, h, sans_contours
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key, val = key.strip(), val.strip()
                if key == "SANS_CONTOURS":
                    sans_contours = val.lower() == "true"
                    continue
                try:
                    if key == "X":
                        x = int(val)
                    elif key == "Y":
                        y = int(val)
                    elif key == "LARGEUR_FENETRE":
                        w = int(val)
                    elif key == "HAUTEUR_FENETRE":
                        h = int(val)
                except ValueError:
                    pass
    except OSError:
        pass
    return x, y, max(1, w), max(1, h), sans_contours


def update_placement_in_ini(
    x: int,
    y: int,
    width: int,
    height: int,
    sans_contours: bool | None = None,
    path: str | None = None,
) -> None:
    """Met à jour les clés de placement dans variables.ini en préservant le reste du fichier."""
    path = path or variables_path()
    updates: dict[str, str] = {
        "X": str(int(x)),
        "Y": str(int(y)),
        "LARGEUR_FENETRE": str(int(width)),
        "HAUTEUR_FENETRE": str(int(height)),
    }
    if sans_contours is not None:
        updates["SANS_CONTOURS"] = "True" if sans_contours else "False"
    lines: list[str] = []
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                lines = f.readlines()
        except OSError:
            lines = []
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                out.append(f"{key} = {updates.pop(key)}\n")
                continue
        out.append(line if line.endswith("\n") else line + "\n")
    for key, value in updates.items():
        out.append(f"{key} = {value}\n")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(out)
