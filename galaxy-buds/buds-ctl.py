#!/usr/bin/env python3
"""Helper CLI para o widget Galaxy Buds 4 no Snow Leopard Modernized.

Comunica-se com o GalaxyBudsClient via CLI/IPC D-Bus nativo:
  - galaxybudsclient device --get-all --json
  - galaxybudsclient action --execute <Action>

Uso:
  buds-ctl.py status                  # JSON normalizado para o widget
  buds-ctl.py mode <anc|ambient|off>  # Define modo de controle de ruído
  buds-ctl.py raw                     # Imprime JSON bruto do GalaxyBudsClient
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from typing import Any


def find_gbc() -> str | None:
    return shutil.which("galaxybudsclient") or shutil.which("GalaxyBudsClient")


def run_gbc(args: list[str], timeout: float = 3.0) -> tuple[int, str, str]:
    exe = find_gbc()
    if not exe:
        return 127, "", "galaxybudsclient não encontrado no PATH"
    try:
        proc = subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timeout ao consultar galaxybudsclient"
    except OSError as exc:
        return 1, "", str(exc)


def fetch_raw_device() -> tuple[dict[str, Any] | None, str]:
    code, out, err = run_gbc(["device", "--get-all", "--json"])
    text = out or err
    if code != 0 or not out or out.lower().startswith("error:"):
        return None, text or "Desconectado"
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return None, "Resposta inválida do GalaxyBudsClient"
    if not isinstance(data, dict):
        return None, "Resposta inesperada"
    return data, ""


def flatten_dict(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, val in data.items():
        norm = f"{prefix}{key}".lower().replace("-", "_").replace(" ", "_")
        if isinstance(val, dict):
            flat.update(flatten_dict(val, f"{norm}."))
        else:
            flat[norm] = val
    return flat


def pick_int(flat: dict[str, Any], candidates: list[str]) -> int | None:
    for c in candidates:
        for k, v in flat.items():
            if k == c or k.endswith(f".{c}"):
                if isinstance(v, bool):
                    continue
                if isinstance(v, (int, float)):
                    iv = int(v)
                    if 0 <= iv <= 100:
                        return iv
                elif isinstance(v, str) and v.strip().isdigit():
                    iv = int(v.strip())
                    if 0 <= iv <= 100:
                        return iv
    return None


def detect_noise_mode(flat: dict[str, Any]) -> str | None:
    """Retorna 'anc', 'ambient', 'off' ou None se não identificável."""
    for key, val in flat.items():
        if not any(tok in key for tok in ("noisecontrol", "noise_control", "anc_mode", "ambient_mode")):
            continue
        if isinstance(val, str):
            low = val.strip().lower()
            if "noise" in low or "anc" in low or "cancel" in low or "adaptive" in low:
                return "anc"
            if "ambient" in low or "transpar" in low:
                return "ambient"
            if "off" in low or "none" in low or "normal" in low or "disabled" in low:
                return "off"
        elif isinstance(val, int) and not isinstance(val, bool):
            # Padrão comum no protocolo Samsung: 0=Off, 1=NoiseCanceling, 2=AmbientSound, 3=Adaptive
            if val == 0:
                return "off"
            if val in (1, 3):
                return "anc"
            if val == 2:
                return "ambient"

    # Fallback para flags booleanas separadas
    anc_flag = None
    amb_flag = None
    for key, val in flat.items():
        if not isinstance(val, bool):
            continue
        if key.endswith("noisecanceling") or key.endswith("noise_canceling") or key.endswith("anc_enabled") or key == "anc":
            anc_flag = val
        if key.endswith("ambientsound") or key.endswith("ambient_sound") or key.endswith("ambient_enabled") or key == "ambient":
            amb_flag = val
    if anc_flag is True:
        return "anc"
    if amb_flag is True:
        return "ambient"
    if anc_flag is False or amb_flag is False:
        return "off"
    return None


def build_status() -> dict[str, Any]:
    data, err = fetch_raw_device()
    if data is None:
        if "não encontrado" in err:
            subtitle = "GalaxyBudsClient não encontrado"
        elif "no device" in err.lower() or "desconectado" in err.lower():
            subtitle = "Desconectado"
        else:
            subtitle = err
        return {
            "connected": False,
            "subtitle": subtitle,
            "active_actions": [],
        }

    flat = flatten_dict(data)
    bat_l = pick_int(flat, ["batteryleft", "battery_left", "left_battery", "battery_l"])
    bat_r = pick_int(flat, ["batteryright", "battery_right", "right_battery", "battery_r"])
    bat_c = pick_int(flat, ["batterycase", "battery_case", "case_battery", "battery_c"])

    parts: list[str] = []
    if bat_l is not None:
        parts.append(f"L {bat_l}%")
    if bat_r is not None:
        parts.append(f"R {bat_r}%")
    if bat_c is not None:
        parts.append(f"Estojo {bat_c}%")

    mode = detect_noise_mode(flat)
    active = [mode] if mode in ("anc", "ambient", "off") else []
    subtitle = " • ".join(parts) if parts else "Conectado"

    return {
        "connected": True,
        "subtitle": subtitle,
        "active_actions": active,
    }


def set_mode(target: str) -> int:
    target = target.strip().lower()
    if target not in ("anc", "ambient", "off"):
        print(f"Modo inválido: {target}", file=sys.stderr)
        return 2

    data, _ = fetch_raw_device()
    if data is None:
        return 1

    current = detect_noise_mode(flatten_dict(data))
    if current == target:
        return 0

    if target == "anc":
        code, _, _ = run_gbc(["action", "--execute", "AncToggle"])
        return code
    if target == "ambient":
        code, _, _ = run_gbc(["action", "--execute", "AmbientToggle"])
        return code
    # target == "off"
    if current == "ambient":
        code, _, _ = run_gbc(["action", "--execute", "AmbientToggle"])
        return code
    code, _, _ = run_gbc(["action", "--execute", "AncToggle"])
    return code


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
