"""Chemins du projet (source ou exécutable PyInstaller)."""
from __future__ import annotations

import os
import sys


def project_root() -> str:
    """Racine du projet : BIG_SCREEN_HOME, dossier de l'exe gelé, ou parent du package."""
    env = os.environ.get("BIG_SCREEN_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


PROJECT_ROOT = project_root()


def resolve_path(path: str) -> str:
    """Chemin relatif résolu depuis la racine du projet (indépendant du cwd)."""
    path = os.path.expanduser(str(path))
    if os.path.isabs(path):
        return os.path.normpath(path)
    return os.path.normpath(os.path.join(PROJECT_ROOT, path))


def chdir_project() -> None:
    try:
        os.chdir(PROJECT_ROOT)
    except OSError:
        pass
