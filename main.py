#!/usr/bin/env python3
"""Point d'entrée Big Screen v2 — frontend, options et suivi de fenêtre MAME."""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--version" in args or "-V" in args:
        from big_screen import __version__

        print(f"Big Screen {__version__}")
        return 0
    if "--options" in args:
        from big_screen.options import run

        run()
        return 0
    if "--mamewindow" in args:
        from big_screen.mamewindow import run

        run()
        return 0
    from big_screen.frontend import main as frontend_main

    frontend_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
