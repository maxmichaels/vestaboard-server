from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urlencode

from vesta import Color
from vesta.chars import Rows

from vestaboard_server.board import (
    blank_board,
    labeled_line,
    paint_patch,
    weather_rain_sprite,
    weather_sun_sprite,
)
from vestaboard_server.context import PluginContext
from vestaboard_server.plugins.api import plugin
from vestaboard_server.text import sanitize_vestaboard_text


@dataclass(frozen=True)
class _GeoResult:
    name: str
    admin1: str
    latitude: float
    longitude: float


def _pick_geo_result(payload: Mapping[str, Any], zip_code: str) -> _GeoResult:
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError(f"No geocoding results for zip code {zip_code!r}")

    z = zip_code.strip()
    for item in results:
        if not isinstance(item, dict):
            continue
        postcodes = item.get("postcodes")
        if isinstance(postcodes, list) and z in {str(x) for x in postcodes}:
            return _GeoResult(
                name=str(item.get("name", "")),
                admin1=str(item.get("admin1", "")),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
            )

    item = results[0]
    if not isinstance(item, dict):
        raise ValueError("Unexpected geocoding payload")
    return _GeoResult(
        name=str(item.get("name", "")),
        admin1=str(item.get("admin1", "")),
        latitude=float(item["latitude"]),
        longitude=float(item["longitude"]),
    )


def _forecast(ctx: PluginContext, lat: float, lon: float, *, temperature_unit: str) -> tuple[float, float]:
    unit = "fahrenheit" if temperature_unit.lower() in {"f", "fahrenheit"} else "celsius"
    q = urlencode(
        {
            "latitude": f"{lat:.5f}",
            "longitude": f"{lon:.5f}",
            "current": "temperature_2m,precipitation_probability",
            "temperature_unit": unit,
        }
    )
    data = ctx.http_get_json(f"https://api.open-meteo.com/v1/forecast?{q}")
    current = data.get("current")
    if not isinstance(current, dict):
        raise ValueError("Unexpected forecast payload (missing current)")
    temp = float(current["temperature_2m"])
    pop = float(current.get("precipitation_probability", 0.0))
    return temp, pop


@plugin("weather", description="Open-Meteo weather for a postal code (US by default)")
def weather_display(ctx: PluginContext, **kwargs: Any) -> Rows:
    zip_code = str(kwargs.get("zip_code", "")).strip()
    if not zip_code:
        raise ValueError("weather plugin requires args.zip_code")

    country_code = str(kwargs.get("country_code", "US")).strip().upper()
    temperature_unit = str(kwargs.get("temperature_unit", "fahrenheit"))

    geo_q = urlencode({"name": zip_code, "country": country_code, "count": "10"})
    geo = ctx.http_get_json(f"https://geocoding-api.open-meteo.com/v1/search?{geo_q}")
    loc = _pick_geo_result(geo, zip_code)

    temp_f_or_c, pop = _forecast(ctx, loc.latitude, loc.longitude, temperature_unit=temperature_unit)

    unit_letter = "F" if temperature_unit.lower() in {"f", "fahrenheit"} else "C"
    locality = sanitize_vestaboard_text(f"{loc.name} {loc.admin1}".strip(), max_len=14)
    temp_line = sanitize_vestaboard_text(f"{temp_f_or_c:.0f}{unit_letter}", max_len=12)
    rain_line = sanitize_vestaboard_text(f"{pop:.0f}% PRECIP", max_len=14)

    rows = blank_board(fill=Color.BLANK)
    rows[0] = labeled_line(int(Color.BLUE), "LOC", locality, align="left")
    rows[1] = labeled_line(int(Color.ORANGE), "TMP", temp_line, align="left")
    rows[2] = labeled_line(int(Color.GREEN), "RN", rain_line, align="left")

    sprite_top = 3
    sprite_left = 14
    sprite = weather_rain_sprite() if pop >= 40 else weather_sun_sprite()
    paint_patch(rows, top=sprite_top, left=sprite_left, pattern=sprite, transparent=int(Color.BLANK))

    return rows
