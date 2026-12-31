"""Processus léger : repositionne les fenêtres MAME dans la zone configurée (Windows)."""
from __future__ import annotations

import time

from .config_io import read_placement_from_ini, variables_path
from .mame_windows import place_mame_windows
from .paths import chdir_project


def run() -> None:
    chdir_project()
    while True:
        try:
            x, y, w, h, sans = read_placement_from_ini(variables_path())
            place_mame_windows(
                x, y, w, h, sans, skip_diemwin=True, resize=False, center=True
            )
        except Exception as e:  # noqa: BLE001 - le suivi ne doit jamais mourir
            print(f"mamewindow : {e}")
        time.sleep(1)


if __name__ == "__main__":
    run()
