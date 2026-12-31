#!/usr/bin/env python3
"""Helper rápido via D-Bus para o widget Galaxy Buds 4 no Snow Leopard Modernized.

Fala diretamente com a interface D-Bus do GalaxyBudsClient (sem o overhead de
inicialização do CLI .NET), respondendo em poucos milissegundos:
  - Serviço:   me.timschneeberger.GalaxyBudsClient
  - Device:    /me/timschneeberger/galaxybudsclient/device
  - App:       /me/timschneeberger/galaxybudsclient

Uso:
  buds-ctl.py status                  # JSON normalizado para o widget
  buds-ctl.py mode <anc|ambient|off>  # Define modo de controle de ruído
  buds-ctl.py raw                     # Imprime propriedades brutas do D-Bus
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

BUS_NAME = "me.timschneeberger.GalaxyBudsClient"
DEV_PATH = "/me/timschneeberger/galaxybudsclient/device"
DEV_IFACE = "me.timschneeberger.GalaxyBudsClient.Device"
APP_PATH = "/me/timschneeberger/galaxybudsclient"
APP_IFACE = "me.timschneeberger.GalaxyBudsClient.Application"
CASE_CACHE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "snowleopard-buds-case.json"

MODE_TO_DBUS = {
    "anc": "NoiseReduction",
    "ambient": "AmbientSound",
    "off": "Off",
}


def fetch_raw_device() -> tuple[dict[str, Any] | None, str]:
    try:
        proc = subprocess.run(
            [
                "busctl",
                "--user",
                "--json=short",
                "call",
                BUS_NAME,
                DEV_PATH,
                "org.freedesktop.DBus.Properties",
                "GetAll",
                "s",
                DEV_IFACE,
            ],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except FileNotFoundError:
        return None, "busctl não encontrado"
    except subprocess.TimeoutExpired:
        return None, "Timeout no D-Bus"

    if proc.returncode != 0 or not proc.stdout.strip():
        return None, "Desconectado"

    try:
        payload = json.loads(proc.stdout)
        entries = payload["data"][0]
        return {k: v["data"] for k, v in entries.items() if isinstance(v, dict) and "data" in v}, ""
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        return None, "Resposta D-Bus inválida"


def normalize_mode(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    low = raw.strip().lower()
    if "noisereduction" in low or "noisecancel" in low or "anc" in low or "adaptive" in low:
        return "anc"
    if "ambient" in low or "transpar" in low:
        return "ambient"
    if "off" in low or "none" in low or "normal" in low:
        return "off"
    return None


def resolve_case_battery(raw_val: Any) -> int | None:
    """Galaxy Buds enviam BatteryCase=0 quando o estojo está fechado; guarda o último valor válido."""
    if isinstance(raw_val, int) and 1 <= raw_val <= 100:
        try:
            CASE_CACHE.write_text(json.dumps({"case": raw_val}), encoding="utf-8")
        except OSError:
            pass
        return raw_val
    try:
        cached = json.loads(CASE_CACHE.read_text(encoding="utf-8")).get("case")
        if isinstance(cached, int) and 1 <= cached <= 100:
            return cached
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return None


def build_status() -> dict[str, Any]:
    data, err = fetch_raw_device()
    if data is None:
        return {
            "connected": False,
            "subtitle": err or "Desconectado",
            "active_actions": [],
        }

    parts: list[str] = []
    bat_l = data.get("BatteryLeft")
    bat_r = data.get("BatteryRight")
    wear_l = str(data.get("WearStateLeft") or "").strip().lower()
    wear_r = str(data.get("WearStateRight") or "").strip().lower()
    bat_c = resolve_case_battery(data.get("BatteryCase"))
    if wear_l == "disconnected":
        parts.append("L desconectado")
    elif isinstance(bat_l, int) and 0 <= bat_l <= 100:
        parts.append(f"L {bat_l}%")
    if wear_r == "disconnected":
        parts.append("R desconectado")
    elif isinstance(bat_r, int) and 0 <= bat_r <= 100:
        parts.append(f"R {bat_r}%")
    if bat_c is not None:
        parts.append(f"Estojo {bat_c}%")

    single_side = (wear_l == "disconnected") != (wear_r == "disconnected")
    mode = normalize_mode(data.get("NoiseControlMode"))
    if single_side:
        active = ["off"]
        disabled = ["anc", "ambient"]
    else:
        active = [mode] if mode else []
        disabled = []
    subtitle = " • ".join(parts) if parts else "Conectado"

    return {
        "connected": True,
        "subtitle": subtitle,
        "active_actions": active,
        "disabled_actions": disabled,
    }


def set_mode(target: str) -> int:
    dbus_mode = MODE_TO_DBUS.get(target.strip().lower())
    if not dbus_mode:
        print(f"Modo inválido: {target}", file=sys.stderr)
        return 2
    try:
        proc = subprocess.run(
            ["busctl", "--user", "call", BUS_NAME, DEV_PATH, DEV_IFACE, "SetNoiseControlMode", "s", dbus_mode],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        return proc.returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] == "status":
        print(json.dumps(build_status(), ensure_ascii=False))
        return 0
    cmd = sys.argv[1]
    if cmd == "raw":
        data, err = fetch_raw_device()
        if data is None:
            print(json.dumps({"error": err}, ensure_ascii=False))
            return 1
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    if cmd == "mode" and len(sys.argv) >= 3:
        return set_mode(sys.argv[2])
    print("Uso: buds-ctl.py [status | raw | mode <anc|ambient|off>]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
