#!/usr/bin/env python3
"""Widget de Clima para o Snow Leopard Modernized (Open-Meteo, sem API key).

Uso:
  weather-ctl.py status               # Usa cache de 15 min
  weather-ctl.py refresh              # Força atualização imediata
  weather-ctl.py search <consulta>    # Busca cidades reais via Open-Meteo Geocoding
  weather-ctl.py set <cidade|lat|lon> # Salva cidade escolhida e limpa cache
  weather-ctl.py clear                # Volta para detecção automática por IP
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

CACHE_TTL = 900  # 15 minutos
CACHE_FILE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "snowleopard-weather.json"
CONFIG_FILE = Path.home() / ".config" / "snowleopard" / "widgets" / "weather" / "config.json"

WMO_DESC = {
    0: "Céu limpo",
    1: "Predom. limpo",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Nevoeiro",
    48: "Nevoeiro gelado",
    51: "Garoa leve",
    53: "Garoa moderada",
    55: "Garoa forte",
    61: "Chuva leve",
    63: "Chuva moderada",
    65: "Chuva forte",
    71: "Neve leve",
    73: "Neve moderada",
    75: "Neve forte",
    80: "Pancadas leves",
    81: "Pancadas moderadas",
    82: "Pancadas fortes",
    95: "Tempestade",
    96: "Tempestade c/ granizo",
    99: "Tempestade forte",
}


def http_json(url: str, timeout: float = 4.5) -> dict[str, Any] | None:
    req = urllib.request.Request(url, headers={"User-Agent": "snowleopard-widgets/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def clear_cache() -> None:
    try:
        if CACHE_FILE.exists():
            CACHE_FILE.unlink()
    except OSError:
        pass


def search_cities(query: str) -> list[dict[str, str]]:
    q = query.strip()
    if not q:
        return []
    url = (
        "https://geocoding-api.open-meteo.com/v1/search?count=5&language=pt&format=json&name="
        + urllib.parse.quote(q)
    )
    data = http_json(url)
    results = (data or {}).get("results") or []
    out: list[dict[str, str]] = []
    for r in results:
        name = str(r.get("name") or "").strip()
        lat = r.get("latitude")
        lon = r.get("longitude")
        if not name or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        admin = str(r.get("admin1") or "").strip()
        country = str(r.get("country") or "").strip()
        suffix_parts = [p for p in (admin, country) if p and p != name]
        label = f"{name} — {', '.join(suffix_parts)}" if suffix_parts else name
        out.append({"id": f"{name}|{lat:.4f}|{lon:.4f}", "label": label})
    return out


def set_city(value: str) -> int:
    parts = value.split("|")
    if len(parts) == 3:
        city = parts[0].strip()
        try:
            lat = float(parts[1])
            lon = float(parts[2])
        except ValueError:
            return 2
        payload: dict[str, Any] = {"city": city, "lat": lat, "lon": lon}
    else:
        city = value.strip()
        if not city:
            return 2
        payload = {"city": city}
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    clear_cache()
    return 0


def clear_city() -> int:
    try:
        if CONFIG_FILE.exists():
            CONFIG_FILE.unlink()
    except OSError:
        return 1
    clear_cache()
    return 0


def resolve_location() -> tuple[str, float, float] | None:
    if CONFIG_FILE.is_file():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            city = str(cfg.get("city") or "").strip()
            lat = cfg.get("lat")
            lon = cfg.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                return city or "Local", float(lat), float(lon)
            if city:
                matches = search_cities(city)
                if matches:
                    p = matches[0]["id"].split("|")
                    return p[0], float(p[1]), float(p[2])
        except Exception:
            pass

    ip_data = http_json("https://ipwho.is/")
    if ip_data and ip_data.get("success", True):
        lat = ip_data.get("latitude")
        lon = ip_data.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            return str(ip_data.get("city") or "Local"), float(lat), float(lon)
    return None


def fetch_weather(force: bool = False) -> dict[str, Any]:
    if not force and CACHE_FILE.is_file():
        try:
            cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if time.time() - float(cached.get("_ts", 0)) < CACHE_TTL and cached.get("subtitle"):
                return cached
        except Exception:
            pass

    loc = resolve_location()
    if not loc:
        return {"connected": True, "subtitle": "Sem localização / offline", "active_actions": []}
    city, lat, lon = loc

    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat:.4f}&longitude={lon:.4f}"
        "&current=temperature_2m,weather_code"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=auto&forecast_days=1"
    )
    data = http_json(url)
    if not data:
        return {"connected": True, "subtitle": "Erro ao consultar clima", "active_actions": []}

    cur = data.get("current") or {}
    daily = data.get("daily") or {}
    temp = cur.get("temperature_2m")
    code = cur.get("weather_code")
    tmin_list = daily.get("temperature_2m_min") or []
    tmax_list = daily.get("temperature_2m_max") or []

    desc = WMO_DESC.get(int(code), "Tempo indefinido") if isinstance(code, (int, float)) else ""
    parts = [city]
    if isinstance(temp, (int, float)):
        parts.append(f"{round(temp)}°C")
    if desc:
        parts.append(desc)
    if tmin_list and tmax_list:
        parts.append(f"{round(tmin_list[0])}°/{round(tmax_list[0])}°")

    res = {
        "connected": True,
        "subtitle": " • ".join(parts),
        "active_actions": [],
        "_ts": time.time(),
    }
    try:
        CACHE_FILE.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return res


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) >= 2 else "status"
    if cmd in ("status", "refresh"):
        res = fetch_weather(force=(cmd == "refresh"))
        print(json.dumps({k: v for k, v in res.items() if not k.startswith("_")}, ensure_ascii=False))
        return 0
    if cmd == "search" and len(sys.argv) >= 3:
        print(json.dumps(search_cities(sys.argv[2]), ensure_ascii=False))
        return 0
    if cmd == "set" and len(sys.argv) >= 3:
        return set_city(sys.argv[2])
    if cmd == "clear":
        return clear_city()
    print("Uso: weather-ctl.py [status | refresh | search <q> | set <id> | clear]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
