"""Wetter von Open-Meteo (kostenlos, ohne Schluessel), nur lesend.

In der Schweiz und in Liechtenstein mit dem Modell von MeteoSchweiz (ICON-CH2, 2 km, 5 Tage),
sonst mit dem besten Modell, das Open-Meteo fuer den Ort waehlt. Gibt einen kurzen deutschen
Text zurueck, den Claude in die Antwort umsetzt.
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime

from backend import config

_GEO = "https://geocoding-api.open-meteo.com/v1/search"
_WETTER = "https://api.open-meteo.com/v1/forecast"
_ICON_CH_LAENDER = {"CH", "LI"}
_ICON_CH_TAGE = 5

# WMO Wetter Codes, wie Open-Meteo sie liefert
_CODES = {
    0: "klar", 1: "meist klar", 2: "teils bewölkt", 3: "bedeckt", 45: "Nebel", 48: "Nebel mit Reif",
    51: "leichter Niesel", 53: "Niesel", 55: "starker Niesel", 56: "gefrierender Niesel", 57: "gefrierender Niesel",
    61: "leichter Regen", 63: "Regen", 65: "starker Regen", 66: "gefrierender Regen", 67: "gefrierender Regen",
    71: "leichter Schneefall", 73: "Schneefall", 75: "starker Schneefall", 77: "Schneegriesel",
    80: "leichte Regenschauer", 81: "Regenschauer", 82: "heftige Regenschauer",
    85: "leichte Schneeschauer", 86: "Schneeschauer", 95: "Gewitter", 96: "Gewitter mit Hagel", 99: "Gewitter mit Hagel",
}
_TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _holen(url: str, werte: dict) -> dict:
    # Mit den Zertifikaten von certifi: Die Windows Liste, die Python sonst nimmt, lehnte
    # api.open-meteo.com als "abgelaufen" ab (2026-12-02), PowerShell und certifi nicht.
    import ssl
    import certifi
    anfrage = urllib.request.Request(f"{url}?{urllib.parse.urlencode(werte)}",
                                     headers={"User-Agent": "Jarvis-Sprachassistent"})
    with urllib.request.urlopen(anfrage, timeout=10,
                                context=ssl.create_default_context(cafile=certifi.where())) as antwort:
        return json.loads(antwort.read().decode("utf-8"))


def ort_finden(name: str) -> dict | None:
    """Ort per Namen, Schweizer Orte zuerst. None, wenn nichts gefunden."""
    treffer = _holen(_GEO, {"name": name, "count": 10, "language": "de", "format": "json"}).get("results") or []
    if not treffer:
        return None
    schweiz = [t for t in treffer if t.get("country_code") in _ICON_CH_LAENDER]
    return (schweiz or treffer)[0]


def _code(c) -> str:
    return _CODES.get(int(c), f"Code {c}") if c is not None else "?"


def abfragen(ort: str = "", tage: int = 3) -> str:
    """Wetter fuer einen Ort als kurzer Text: jetzt, die naechsten 36 Stunden in 3 Stunden Schritten,
    dazu pro Tag Hoechst und Tiefstwert, Niederschlag und Wind. Ohne Ort: config.WETTER_ORT."""
    ort = (ort or "").strip() or config.WETTER_ORT
    tage = max(1, min(int(tage or 3), 14))
    gefunden = ort_finden(ort)
    if gefunden is None:
        return f"Ort '{ort}' nicht gefunden."
    schweiz = gefunden.get("country_code") in _ICON_CH_LAENDER and tage <= _ICON_CH_TAGE
    werte = {
        "latitude": gefunden["latitude"], "longitude": gefunden["longitude"], "timezone": "auto",
        "forecast_days": max(tage, 2),
        "current": "temperature_2m,apparent_temperature,weather_code,precipitation,wind_speed_10m",
        "hourly": "temperature_2m,precipitation,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code,wind_speed_10m_max,"
                 "sunrise,sunset",
    }
    if schweiz:
        werte["models"] = "meteoswiss_icon_ch2"
    d = _holen(_WETTER, werte)
    name = ", ".join(x for x in (gefunden.get("name"), gefunden.get("admin1"), gefunden.get("country")) if x)
    zeilen = [f"Wetter für {name} (Modell: {'MeteoSchweiz ICON-CH2' if schweiz else 'Open-Meteo Standard'}), "
              "Temperaturen in °C, Niederschlag in mm, Wind in km/h."]
    c = d.get("current") or {}
    if c:
        zeilen.append(f"Jetzt ({c.get('time', '')[-5:]}): {c.get('temperature_2m')} °C, gefühlt "
                      f"{c.get('apparent_temperature')} °C, {_code(c.get('weather_code'))}, "
                      f"Niederschlag {c.get('precipitation')} mm, Wind {c.get('wind_speed_10m')} km/h.")
    h = d.get("hourly") or {}
    jetzt = (c.get("time") or "")[:13]
    stunden = []
    for i, zeit in enumerate(h.get("time", [])):
        if zeit[:13] < jetzt or len(stunden) >= 13:
            continue
        if int(zeit[11:13]) % 3 == 0:
            tag = _TAGE[datetime.fromisoformat(zeit).weekday()]
            stunden.append(f"{tag} {zeit[11:16]}: {h['temperature_2m'][i]} °C, {_code(h['weather_code'][i])}, "
                           f"{h['precipitation'][i]} mm, Wind {h['wind_speed_10m'][i]}")
    if stunden:
        zeilen.append("Nächste Stunden: " + "; ".join(stunden) + ".")
    t = d.get("daily") or {}
    for i, datum in enumerate(t.get("time", [])[:tage]):
        tag = _TAGE[datetime.fromisoformat(datum).weekday()]
        zeilen.append(f"{tag} {datum}: {t['temperature_2m_min'][i]} bis {t['temperature_2m_max'][i]} °C, "
                      f"{_code(t['weather_code'][i])}, Niederschlag {t['precipitation_sum'][i]} mm, "
                      f"Wind bis {t['wind_speed_10m_max'][i]} km/h, Sonne {t['sunrise'][i][-5:]} bis {t['sunset'][i][-5:]}.")
    return "\n".join(zeilen)
