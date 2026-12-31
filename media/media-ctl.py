#!/usr/bin/env python3
"""Widget de Controle de Mídia via MPRIS (playerctl) para Snow Leopard Modernized.

Uso:
  media-ctl.py status     # JSON normalizado para o widget
  media-ctl.py prev       # Faixa anterior
  media-ctl.py play-pause # Play / Pause
  media-ctl.py next       # Próxima faixa
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


def run_playerctl(args: list[str], timeout: float = 2.0) -> tuple[int, str]:
    exe = shutil.which("playerctl")
    if not exe:
        return 127, ""
    try:
        proc = subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def build_status() -> dict:
    code, players = run_playerctl(["-l"])
    if code != 0 or not players:
        return {
            "connected": False,
            "subtitle": "Nada tocando",
            "active_actions": [],
            "disabled_actions": ["prev", "play_pause", "next"],
        }

    _, state = run_playerctl(["status"])
    _, title = run_playerctl(["metadata", "xesam:title"])
    _, artist = run_playerctl(["metadata", "xesam:artist"])
    is_playing = state.lower() == "playing"

    if title and artist:
        subtitle = f"{title} — {artist}"
    elif title:
        subtitle = title
    else:
        subtitle = "Tocando" if is_playing else "Pausado"

    return {
        "connected": True,
        "subtitle": subtitle,
        "active_actions": ["play_pause"] if is_playing else [],
        "disabled_actions": [],
    }


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) >= 2 else "status"
    if cmd == "status":
        print(json.dumps(build_status(), ensure_ascii=False))
        return 0
    if cmd == "prev":
        code, _ = run_playerctl(["previous"])
        return code
    if cmd == "play-pause":
        code, _ = run_playerctl(["play-pause"])
        return code
    if cmd == "next":
        code, _ = run_playerctl(["next"])
        return code
    print("Uso: media-ctl.py [status | prev | play-pause | next]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
