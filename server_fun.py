"""MCP tools server: free, no-key APIs for Weekend Wizard."""

from __future__ import annotations

import html
from typing import Any, Dict, List

import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("FunTools")

REQUEST_TIMEOUT = 20


# ---- Weather (Open-Meteo) ----
@mcp.tool()
def get_weather(latitude: float, longitude: float) -> Dict[str, Any]:
    """Current weather at coordinates via Open-Meteo."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "timezone": "auto",
    }
    r = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    return data.get("current", {})


@mcp.tool()
def city_to_coords(city: str) -> Dict[str, Any]:
    """Convert a city name to latitude and longitude using Open-Meteo Geocoding."""
    url = "https://geocoding-api.open-meteo.com/v1/search"
    r = requests.get(url, params={"name": city, "count": 1}, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    results = r.json().get("results")
    if not results:
        return {"error": f"City '{city}' not found."}
    return {
        "latitude": results[0].get("latitude"),
        "longitude": results[0].get("longitude"),
        "name": results[0].get("name"),
        "country": results[0].get("country")
    }


# ---- Book recs (Open Library) ----
@mcp.tool()
def book_recs(topic: str, limit: int = 5) -> Dict[str, Any]:
    """Simple book suggestions for a topic via Open Library search."""
    r = requests.get(
        "https://openlibrary.org/search.json",
        params={"q": topic, "limit": limit},
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    docs = r.json().get("docs", [])
    picks: List[Dict[str, Any]] = []
    for d in docs:
        picks.append(
            {
                "title": d.get("title"),
                "author": (d.get("author_name") or ["Unknown"])[0],
                "year": d.get("first_publish_year"),
                "work": d.get("key"),
            }
        )
    return {"topic": topic, "results": picks}


# ---- Jokes (JokeAPI) ----
@mcp.tool()
def random_joke() -> Dict[str, Any]:
    """Return a safe, single-line joke."""
    r = requests.get(
        "https://v2.jokeapi.dev/joke/Any?type=single&safe-mode",
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    data = r.json()
    return {"joke": data.get("joke", "No joke found")}


# ---- Dog pic (Dog CEO) ----
@mcp.tool()
def random_dog() -> Dict[str, Any]:
    """Return a random dog image URL."""
    r = requests.get(
        "https://dog.ceo/api/breeds/image/random",
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    return r.json()


# ---- (Optional) Trivia (Open Trivia DB) ----
@mcp.tool()
def trivia() -> Dict[str, Any]:
    """Return one multiple-choice trivia question."""
    r = requests.get(
        "https://opentdb.com/api.php?amount=1&type=multiple",
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    data = r.json().get("results", [])
    if not data:
        return {"error": "no trivia"}
    q = dict(data[0])
    q["question"] = html.unescape(q["question"])
    q["correct_answer"] = html.unescape(q["correct_answer"])
    q["incorrect_answers"] = [html.unescape(x) for x in q["incorrect_answers"]]
    return q


if __name__ == "__main__":
    mcp.run()
