#!/usr/bin/env python3
"""
Monitor Córdoba - recolector de datos.

Junta tres cosas y las guarda en site/data.json:
  1. Clima de la ciudad de Córdoba (Open-Meteo, sin clave).
  2. Noticias locales (Google News RSS, sin clave).
  3. Focos de calor en la provincia (NASA FIRMS, clave gratuita opcional).

Si una fuente falla, el script conserva el dato anterior publicado
(si existe) y lo marca como "desactualizado" para que la página lo avise.

Uso local:
    pip install -r requirements.txt
    python scripts/fetch_data.py
"""

import csv
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import mktime
from urllib.parse import quote_plus

import feedparser
import requests

# ----------------------------------------------------------------------
# Configuración (acá es donde conviene tocar cosas)
# ----------------------------------------------------------------------

SITE_DIR = Path(__file__).resolve().parent.parent / "site"
OUT_FILE = SITE_DIR / "data.json"

TIMEOUT = 25  # segundos de espera por pedido
HEADERS = {"User-Agent": "monitor-cordoba/1.0"}

# Ciudad de Córdoba
LAT, LON = -31.4201, -64.1888

# Caja que cubre la provincia: oeste, sur, este, norte
BBOX = (-65.8, -35.0, -61.8, -29.6)
FIRE_DAYS = 2  # cuántos días hacia atrás mirar (1 a 5)

# Cada consulta se hace en Google News. "when:2d" limita a los últimos 2 días.
# Podés agregar o sacar medios cambiando esta lista.
NEWS_QUERIES = [
    "Córdoba Argentina when:2d",
    "site:lavoz.com.ar when:2d",
    "site:cadena3.com when:2d",
    "site:eldoce.tv when:2d",
    "site:cba24n.com.ar when:2d",
]
MAX_NEWS = 40


# ----------------------------------------------------------------------
# Fuentes
# ----------------------------------------------------------------------

def fetch_weather():
    """Clima actual y pronóstico de 5 días (Open-Meteo)."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,"
                   "precipitation,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max,weather_code",
        "timezone": "America/Argentina/Cordoba",
        "forecast_days": 5,
    }
    r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    j = r.json()

    cur = j["current"]
    daily = j["daily"]
    days = []
    for i, date in enumerate(daily["time"]):
        days.append({
            "date": date,
            "tmax": daily["temperature_2m_max"][i],
            "tmin": daily["temperature_2m_min"][i],
            "rain_prob": daily["precipitation_probability_max"][i],
            "code": daily["weather_code"][i],
        })

    return {
        "current": {
            "temp": cur["temperature_2m"],
            "humidity": cur["relative_humidity_2m"],
            "wind": cur["wind_speed_10m"],
            "rain": cur["precipitation"],
            "code": cur["weather_code"],
        },
        "daily": days,
    }


def fetch_news():
    """Titulares locales desde Google News RSS (solo título, medio y enlace)."""
    items = []
    seen = set()
    answered = 0

    for query in NEWS_QUERIES:
        url = (
            "https://news.google.com/rss/search?q="
            + quote_plus(query)
            + "&hl=es-419&gl=AR&ceid=AR:es-419"
        )
        try:
            r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            r.raise_for_status()
        except requests.RequestException as exc:
            print(f"  [noticias] falló '{query}': {exc}", file=sys.stderr)
            continue

        answered += 1
        feed = feedparser.parse(r.content)
        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            link = entry.get("link") or ""
            source = ""
            if entry.get("source"):
                source = entry["source"].get("title", "") or ""
            # Google agrega " - Medio" al final del título: lo sacamos.
            if source and title.endswith(" - " + source):
                title = title[: -(len(source) + 3)]
            if not title or not link:
                continue

            key = title.lower()
            if key in seen:
                continue
            seen.add(key)

            published = None
            if entry.get("published_parsed"):
                ts = mktime(entry["published_parsed"])
                published = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()

            items.append({
                "title": title,
                "link": link,
                "source": source,
                "published": published,
            })

    if answered == 0:
        raise RuntimeError("ninguna consulta de noticias respondió")

    items.sort(key=lambda x: x["published"] or "", reverse=True)
    return items[:MAX_NEWS]


def fetch_fires():
    """Focos de calor satelitales (NASA FIRMS, VIIRS). Requiere clave gratuita."""
    key = os.environ.get("FIRMS_MAP_KEY", "").strip()
    if not key:
        return {"enabled": False}

    west, south, east, north = BBOX
    url = (
        "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
        f"{key}/VIIRS_SNPP_NRT/{west},{south},{east},{north}/{FIRE_DAYS}"
    )
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    text = r.text.strip()

    if not text.lower().startswith("latitude"):
        # FIRMS responde con un mensaje de texto cuando la clave es inválida
        raise RuntimeError(f"respuesta inesperada de FIRMS: {text[:120]}")

    points = []
    for row in csv.DictReader(io.StringIO(text)):
        conf = (row.get("confidence") or "").strip().lower()
        if conf in ("l", "low"):
            continue  # descartamos baja confianza para evitar falsos positivos
        try:
            points.append({
                "lat": float(row["latitude"]),
                "lon": float(row["longitude"]),
                "date": row.get("acq_date", ""),
                "time": row.get("acq_time", ""),
                "frp": float(row["frp"]) if row.get("frp") else None,
            })
        except (KeyError, ValueError):
            continue

    return {
        "enabled": True,
        "days": FIRE_DAYS,
        "count": len(points),
        "points": points[:600],
    }


# ----------------------------------------------------------------------
# Datos anteriores (para no perder paneles si una fuente falla)
# ----------------------------------------------------------------------

def load_previous():
    """Intenta leer el data.json ya publicado (o el local si existe)."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        owner, name = repo.split("/", 1)
        url = f"https://{owner}.github.io/{name}/data.json"
        try:
            r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            if r.ok:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
    if OUT_FILE.exists():
        try:
            return json.loads(OUT_FILE.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


# ----------------------------------------------------------------------
# Principal
# ----------------------------------------------------------------------

def main():
    previous = load_previous()
    sections = {
        "weather": fetch_weather,
        "news": fetch_news,
        "fires": fetch_fires,
    }

    data = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "stale": [],
        "errors": [],
    }

    for name, fn in sections.items():
        print(f"Actualizando {name}...")
        try:
            data[name] = fn()
        except Exception as exc:  # noqa: BLE001 - queremos seguir con el resto
            print(f"  ERROR en {name}: {exc}", file=sys.stderr)
            data["errors"].append({"section": name, "message": str(exc)})
            data[name] = previous.get(name)
            if data[name] is not None:
                data["stale"].append(name)

    if all(data.get(n) is None for n in sections):
        print("Fallaron todas las fuentes y no hay datos previos.", file=sys.stderr)
        sys.exit(1)

    SITE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Listo: {OUT_FILE}")


if __name__ == "__main__":
    main()
