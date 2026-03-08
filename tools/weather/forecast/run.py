#!/usr/bin/env python3
"""Multi-day weather forecast via Open-Meteo API (free, no API key required)."""

import json
import sys
import urllib.request
import urllib.error

# WMO Weather Codes → descriptions
WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

input_data = json.load(sys.stdin)

latitude = input_data.get("latitude", 48.21)
longitude = input_data.get("longitude", 16.37)
timezone = input_data.get("timezone", "Europe/Vienna")
days = min(max(input_data.get("days", 3), 1), 7)

API_URL = (
    f"https://api.open-meteo.com/v1/forecast"
    f"?latitude={latitude}&longitude={longitude}"
    f"&daily=weather_code,temperature_2m_max,temperature_2m_min,"
    f"apparent_temperature_max,apparent_temperature_min,"
    f"precipitation_sum,wind_speed_10m_max"
    f"&timezone={timezone}&forecast_days={days}"
)

try:
    req = urllib.request.Request(API_URL, headers={"User-Agent": "agent-tools/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
    print(f"Open-Meteo API error: {e}", file=sys.stderr)
    sys.exit(1)

daily = data.get("daily", {})
dates = daily.get("time", [])

forecast = []
for i in range(len(dates)):
    weather_code = daily["weather_code"][i]
    forecast.append({
        "date": dates[i],
        "weather_code": weather_code,
        "weather_description": WMO_CODES.get(weather_code, f"Unknown ({weather_code})"),
        "temperature_max_c": daily["temperature_2m_max"][i],
        "temperature_min_c": daily["temperature_2m_min"][i],
        "apparent_temperature_max_c": daily["apparent_temperature_max"][i],
        "apparent_temperature_min_c": daily["apparent_temperature_min"][i],
        "precipitation_sum_mm": daily["precipitation_sum"][i],
        "wind_speed_max_kmh": daily["wind_speed_10m_max"][i],
    })

result = {
    "latitude": latitude,
    "longitude": longitude,
    "forecast": forecast,
}

json.dump(result, sys.stdout)
