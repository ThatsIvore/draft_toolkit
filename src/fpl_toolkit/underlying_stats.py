"""Display-only shot and chance numbers from FPL Core Insights.

Source: https://github.com/olbauday/FPL-Core-Insights (reuse allowed, link back
requested). In a holdout backtest these numbers did not improve points forecasts,
so they are never read by scoring, projections or recommendations.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import csv
import io
from typing import Any, Callable

import requests

SOURCE_URL = "https://github.com/olbauday/FPL-Core-Insights"
RAW_URL = "https://raw.githubusercontent.com/olbauday/FPL-Core-Insights/main/data/{season}/By%20Gameweek/GW{gameweek}/playermatchstats.csv"
FIELDS = {
    "shots": "total_shots",
    "shots_on_target": "shots_on_target",
    "box_touches": "touches_opposition_box",
    "chances_created": "chances_created",
}
MAX_BYTES = 5_000_000


def _number(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if 0 <= number < 1000 else 0.0


def season_label(bootstrap: dict[str, Any]) -> str | None:
    events = bootstrap.get("events") or []
    if isinstance(events, dict):
        events = events.get("data") or []
    first = next((str(e.get("deadline_time") or "") for e in events if e.get("id") == 1), "")
    return f"{first[:4]}-{int(first[:4]) + 1}" if first[:4].isdigit() else None


def _download(url: str) -> str:
    response = requests.get(url, timeout=15, headers={"User-Agent": "fpl-season-toolkit/0.1"})
    response.raise_for_status()
    if len(response.content) > MAX_BYTES:
        raise ValueError("Unexpectedly large file")
    return response.content.decode("utf-8")


def collect_underlying_stats(
    bootstrap: dict[str, Any],
    gameweeks: list[int],
    player_id_map: dict[int, int],
    fetch: Callable[[str], str] = _download,
) -> tuple[dict[int, dict[str, Any]], dict[str, Any]]:
    """Total league-match numbers for recent finished Gameweeks. Failures are neutral."""
    season = season_label(bootstrap)
    summary = {"source_url": SOURCE_URL, "gameweeks": [], "players": 0, "recommendations_affected": False}
    if not season or not gameweeks:
        return {}, {**summary, "status": "no_completed_gameweeks"}

    def load(gameweek: int):
        try:
            rows = list(csv.DictReader(io.StringIO(fetch(RAW_URL.format(season=season, gameweek=int(gameweek))))))
            if not rows or not {"player_id", "match_id", "minutes_played", *FIELDS.values()} <= set(rows[0]):
                return None
            league = [row for row in rows if "-prem-" in str(row["match_id"])]
            return (int(gameweek), league) if league else None
        except (requests.RequestException, ValueError, csv.Error):
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        loaded = [result for result in executor.map(load, gameweeks) if result]
    totals: dict[int, dict[str, float]] = {}
    for _, rows in loaded:
        for row in rows:
            try:
                player_id = player_id_map.get(int(float(row["player_id"])))
            except (TypeError, ValueError):
                continue
            minutes = _number(row["minutes_played"])
            if player_id is None or minutes <= 0:
                continue
            total = totals.setdefault(player_id, {"minutes": 0.0, **{name: 0.0 for name in FIELDS}})
            total["minutes"] += minutes
            for name, column in FIELDS.items():
                total[name] += _number(row[column])
    covered = sorted(gameweek for gameweek, _ in loaded)
    stats = {player_id: {"gameweeks": covered, **{k: int(v) for k, v in total.items()}} for player_id, total in totals.items()}
    status = "unavailable" if not loaded else "available" if len(loaded) == len(gameweeks) else "partial"
    return stats, {**summary, "status": status, "gameweeks": covered, "players": len(stats)}
