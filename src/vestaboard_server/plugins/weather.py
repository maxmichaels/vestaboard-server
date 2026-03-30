from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping
from urllib.parse import urlencode

from vesta import Color
from vesta.chars import COLS, Rows

from vestaboard_server.board import (
    blank_board,
    labeled_line_truncated,
    paint_patch,
    weather_rain_sprite,
    weather_sun_sprite,
)
from vestaboard_server.context import PluginContext
from vestaboard_server.plugins.api import plugin
from vestaboard_server.text import sanitize_vestaboard_text
from vestaboard_server.us_states import abbreviate_us_admin1

_FORECAST_DAYS = 5
# Leave columns 14–21 for the sprite on forecast rows (encode length for chip + label + text).
_DAY_LINE_MAX_ENCODED = 14

# Monday = 0 … Sunday = 6 (matches datetime.date.weekday())
_DOW_ABBR = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")

_ROW_COLORS = (
    Color.ORANGE,
    Color.VIOLET,
    Color.GREEN,
    Color.YELLOW,
    Color.RED,
)


@dataclass(frozen=True)
class _GeoResult:
    name: str
    admin1: str
    country_code: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class _ForecastDay:
    day_abbr: str
    high: float
    precip_pct: float


@dataclass(frozen=True)
class _ForecastBundle:
    days: tuple[_ForecastDay, ...]
    current_temp: float
    current_precip_pct: float


def _day_abbr_from_iso(time_iso: str) -> str:
    d = date.fromisoformat(time_iso)
    return _DOW_ABBR[d.weekday()]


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
                country_code=str(item.get("country_code", "")),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
            )

    item = results[0]
    if not isinstance(item, dict):
        raise ValueError("Unexpected geocoding payload")
    return _GeoResult(
        name=str(item.get("name", "")),
        admin1=str(item.get("admin1", "")),
        country_code=str(item.get("country_code", "")),
        latitude=float(item["latitude"]),
        longitude=float(item["longitude"]),
    )


def _forecast(ctx: PluginContext, lat: float, lon: float, *, temperature_unit: str) -> _ForecastBundle:
    unit = "fahrenheit" if temperature_unit.lower() in {"f", "fahrenheit"} else "celsius"
    q = urlencode(
        {
            "latitude": f"{lat:.5f}",
            "longitude": f"{lon:.5f}",
            "timezone": "auto",
            "current": "temperature_2m,precipitation_probability",
            "daily": "temperature_2m_max,precipitation_probability_max",
            "forecast_days": str(_FORECAST_DAYS),
            "temperature_unit": unit,
        }
    )
    data = ctx.http_get_json(f"https://api.open-meteo.com/v1/forecast?{q}")

    current = data.get("current")
    if not isinstance(current, dict):
        raise ValueError("Unexpected forecast payload (missing current)")
    current_temp = float(current["temperature_2m"])
    current_precip_pct = float(current.get("precipitation_probability", 0.0))

    daily = data.get("daily")
    if not isinstance(daily, dict):
        raise ValueError("Unexpected forecast payload (missing daily)")

    times = daily.get("time")
    highs = daily.get("temperature_2m_max")
    pops = daily.get("precipitation_probability_max")
    if not isinstance(times, list) or not isinstance(highs, list) or not isinstance(pops, list):
        raise ValueError("Unexpected forecast payload (daily arrays)")
    if len(times) < _FORECAST_DAYS or len(highs) < _FORECAST_DAYS or len(pops) < _FORECAST_DAYS:
        raise ValueError(f"Unexpected forecast payload (need {_FORECAST_DAYS} daily rows)")

    out: list[_ForecastDay] = []
    for i in range(_FORECAST_DAYS):
        t_iso = times[i]
        if not isinstance(t_iso, str):
            raise ValueError("Unexpected forecast payload (daily time)")
        out.append(
            _ForecastDay(
                day_abbr=_day_abbr_from_iso(t_iso),
                high=float(highs[i]),
                precip_pct=float(pops[i]),
            )
        )

    return _ForecastBundle(
        days=tuple(out),
        current_temp=current_temp,
        current_precip_pct=current_precip_pct,
    )


@plugin(
    "weather",
    description="5-day Open-Meteo outlook (weekday labels) for a postal code (US by default)",
)
def weather_display(ctx: PluginContext, **kwargs: Any) -> Rows:
    zip_code = str(kwargs.get("zip_code", "")).strip()
    if not zip_code:
        raise ValueError("weather plugin requires args.zip_code")

    country_code = str(kwargs.get("country_code", "US")).strip().upper()
    temperature_unit = str(kwargs.get("temperature_unit", "fahrenheit"))

    geo_q = urlencode({"name": zip_code, "country": country_code, "count": "10"})
    geo = ctx.http_get_json(f"https://geocoding-api.open-meteo.com/v1/search?{geo_q}")
    loc = _pick_geo_result(geo, zip_code)

    wx = _forecast(ctx, loc.latitude, loc.longitude, temperature_unit=temperature_unit)

    unit_letter = "F" if temperature_unit.lower() in {"f", "fahrenheit"} else "C"
    region = (
        abbreviate_us_admin1(loc.admin1)
        if loc.country_code.upper() == "US"
        else loc.admin1
    )
    locality = sanitize_vestaboard_text(f"{loc.name} {region}".strip())

    rows = blank_board(fill=Color.BLANK)
    rows[0] = labeled_line_truncated(
        int(Color.BLUE), "LOC", locality, align="left", max_encoded=COLS
    )

    for i, fd in enumerate(wx.days):
        if i == 0:
            body_raw = f"{wx.current_temp:.0f}{unit_letter} {wx.current_precip_pct:.0f}%"
        else:
            body_raw = f"{fd.high:.0f}{unit_letter} {fd.precip_pct:.0f}%"
        body = sanitize_vestaboard_text(body_raw)
        rows[1 + i] = labeled_line_truncated(
            int(_ROW_COLORS[i % len(_ROW_COLORS)]),
            fd.day_abbr,
            body,
            align="left",
            max_encoded=_DAY_LINE_MAX_ENCODED,
        )

    sprite_left = 14
    sprite_top = 1
    sprite = (
        weather_rain_sprite()
        if wx.current_precip_pct >= 40
        else weather_sun_sprite()
    )
    paint_patch(
        rows,
        top=sprite_top,
        left=sprite_left,
        pattern=sprite,
        transparent=int(Color.BLANK),
    )

    return rows
