#!/usr/bin/env python3
"""Widget de Clima para o Snow Leopard Modernized (Open-Meteo, sem API key).

Configuração opcional em ~/.config/snowleopard/widgets/weather/config.json:
  { "city": "São Paulo", "lat": -23.55, "lon": -46.63 }
Se não existir, detecta automaticamente a cidade aproximada via ipwho.is.

Uso:
  weather-ctl.py status   # Usa cache de 15 min
  weather-ctl.py refresh  # Força atualização imediata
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


def http_json(url: str, timeout: float = 4.0) -> dict[str, Any] | None:
    req = urllib.request.Request(url, headers={"User-Agent": "snowleopard-widgets/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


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
                geo = http_json(
                    "https://geocoding-api.open-meteo.com/v1/search?count=1&language=pt&name="
                    + urllib.parse.quote(city)
                )
                results = (geo or {}).get("results") or []
                if results:
                    r = results[0]
                    return r.get("name", city), float(r["latitude"]), float(r["longitude"])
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
    force = len(sys.argv) >= 2 and sys.argv[1] == "refresh"
    res = fetch_weather(force=force)
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("_")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
