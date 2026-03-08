#!/usr/bin/env python3
"""Current weather via Open-Meteo API (free, no API key required)."""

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

API_URL = (
    f"https://api.open-meteo.com/v1/forecast"
    f"?latitude={latitude}&longitude={longitude}"
    f"&current=temperature_2m,apparent_temperature,relative_humidity_2m,"
    f"precipitation,wind_speed_10m,wind_direction_10m,weather_code"
    f"&timezone={timezone}"
)

try:
    req = urllib.request.Request(API_URL, headers={"User-Agent": "agent-tools/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
    print(f"Open-Meteo API error: {e}", file=sys.stderr)
    sys.exit(1)

current = data.get("current", {})
weather_code = current.get("weather_code", -1)

result = {
    "latitude": latitude,
    "longitude": longitude,
    "temperature_c": current.get("temperature_2m"),
    "apparent_temperature_c": current.get("apparent_temperature"),
    "humidity_percent": current.get("relative_humidity_2m"),
    "precipitation_mm": current.get("precipitation"),
    "wind_speed_kmh": current.get("wind_speed_10m"),
    "wind_direction_deg": current.get("wind_direction_10m"),
    "weather_code": weather_code,
    "weather_description": WMO_CODES.get(weather_code, f"Unknown ({weather_code})"),
    "timestamp": current.get("time", ""),
}

json.dump(result, sys.stdout)
