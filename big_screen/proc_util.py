"""Énumération et arrêt de processus sans psutil sous Linux (/proc). Sous Windows : psutil."""
from __future__ import annotations

import os
import signal
import sys
from typing import Iterator


def iter_process_cmdlines() -> Iterator[tuple[int, list[str]]]:
    if sys.platform == "win32":
        import psutil

        for p in psutil.process_iter(["pid", "cmdline"]):
            try:
                cl = p.info.get("cmdline") or []
                if cl:
                    yield int(p.info["pid"]), list(cl)
            except (psutil.NoSuchProcess, psutil.AccessDenied, KeyError, TypeError):
                continue
        return

    proc_root = "/proc"
    try:
        names = os.listdir(proc_root)
    except OSError:
        return
    for name in names:
        if not name.isdigit():
            continue
        path = os.path.join(proc_root, name, "cmdline")
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if not raw:
            continue
        parts = [p.decode("utf-8", errors="replace") for p in raw.split(b"\x00") if p]
        if parts:
            yield int(name), parts


def terminate_pid(pid: int) -> None:
    if sys.platform == "win32":
        try:
            import psutil

            psutil.Process(pid).terminate()
        except Exception:  # noqa: BLE001
            pass
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
