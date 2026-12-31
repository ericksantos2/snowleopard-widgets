#!/usr/bin/env python3
"""Widget de Playlists do Spotify (sem login / sem OAuth) via MPRIS/URI.

As playlists ficam salvas em:
  ~/.config/snowleopard/widgets/spotify-playlists/playlists.json

Uso:
  spotify-ctl.py status               # Lista playlists no dropdown + música atual
  spotify-ctl.py play <uri>           # Abre a playlist direto no app Spotify e dá play
  spotify-ctl.py list                 # Lista playlists para o editor inline
  spotify-ctl.py add <nome> <url/uri> # Adiciona nova playlist
  spotify-ctl.py remove <indice>      # Remove playlist pelo índice
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

WIDGET_DIR = Path.home() / ".config" / "snowleopard" / "widgets" / "spotify-playlists"
PLAYLISTS_FILE = WIDGET_DIR / "playlists.json"

URI_RE = re.compile(r"spotify:(playlist|album|track):([A-Za-z0-9]+)")
URL_RE = re.compile(r"open\.spotify\.com/(?:intl-[a-z-]+/)?(playlist|album|track)/([A-Za-z0-9]+)")


def to_spotify_uri(raw: str) -> str | None:
    s = raw.strip()
    m = URI_RE.search(s)
    if m:
        return f"spotify:{m.group(1)}:{m.group(2)}"
    m = URL_RE.search(s)
    if m:
        return f"spotify:{m.group(1)}:{m.group(2)}"
    return None


def load_raw_playlists() -> list[dict[str, str]]:
    if not PLAYLISTS_FILE.is_file():
        return []
    try:
        raw = json.loads(PLAYLISTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict[str, str]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        url = str(entry.get("url") or entry.get("uri") or "").strip()
        uri = to_spotify_uri(url)
        if name and uri:
            items.append({"name": name, "url": url, "uri": uri})
    return items


def save_raw_playlists(items: list[dict[str, str]]) -> None:
    PLAYLISTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    clean = [{"name": it["name"], "url": it["url"]} for it in items]
    PLAYLISTS_FILE.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_playerctl(args: list[str], timeout: float = 2.0) -> tuple[int, str]:
    exe = shutil.which("playerctl")
    if not exe:
        return 127, ""
    try:
        proc = subprocess.run(
            [exe, "-p", "spotify", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def spotify_running() -> bool:
    code, out = run_playerctl(["status"])
    return code == 0 and bool(out)


def build_status() -> dict:
    raw = load_raw_playlists()
    items = [{"id": it["uri"], "label": it["name"]} for it in raw]
    if not items:
        return {
            "connected": True,
            "subtitle": "Nenhuma playlist — clique em Editar Widgets → ⚙",
            "active_actions": [],
            "select_items": [],
        }

    if spotify_running():
        _, title = run_playerctl(["metadata", "xesam:title"])
        _, artist = run_playerctl(["metadata", "xesam:artist"])
        if title and artist:
            subtitle = f"{title} — {artist}"
        elif title:
            subtitle = title
        else:
            subtitle = "Escolha uma playlist"
    else:
        subtitle = "Escolha uma playlist para abrir no Spotify"

    return {
        "connected": True,
        "subtitle": subtitle,
        "active_actions": [],
        "select_items": items,
    }


def play_uri(raw: str) -> int:
    uri = to_spotify_uri(raw)
    if not uri:
        print(f"URI/link Spotify inválido: {raw}", file=sys.stderr)
        return 2

    if spotify_running():
        code, _ = run_playerctl(["open", uri])
        return code

    exe = shutil.which("spotify")
    if not exe:
        print("Spotify não encontrado no PATH", file=sys.stderr)
        return 127

    subprocess.Popen(
        [exe, f"--uri={uri}"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(15):
        time.sleep(0.5)
        if spotify_running():
            run_playerctl(["open", uri])
            run_playerctl(["play"])
            return 0
    return 0


def cmd_list() -> int:
    raw = load_raw_playlists()
    out = [{"id": str(i), "name": it["name"], "value": it["url"]} for i, it in enumerate(raw)]
    print(json.dumps(out, ensure_ascii=False))
    return 0


def cmd_add(name: str, url: str) -> int:
    name = name.strip()
    uri = to_spotify_uri(url)
    if not name or not uri:
        return 2
    items = load_raw_playlists()
    items.append({"name": name, "url": url.strip(), "uri": uri})
    save_raw_playlists(items)
    return 0


def cmd_remove(idx_str: str) -> int:
    try:
        idx = int(idx_str)
    except ValueError:
        return 2
    items = load_raw_playlists()
    if 0 <= idx < len(items):
        items.pop(idx)
        save_raw_playlists(items)
    return 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) >= 2 else "status"
    if cmd == "status":
        print(json.dumps(build_status(), ensure_ascii=False))
        return 0
    if cmd == "play" and len(sys.argv) >= 3:
        return play_uri(sys.argv[2])
    if cmd == "list":
        return cmd_list()
    if cmd == "add" and len(sys.argv) >= 4:
        return cmd_add(sys.argv[2], sys.argv[3])
    if cmd == "remove" and len(sys.argv) >= 3:
        return cmd_remove(sys.argv[2])
    print("Uso: spotify-ctl.py [status | play <uri> | list | add <nome> <url> | remove <idx>]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
