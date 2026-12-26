"""Calibrated points projection fitted on a completed Premier League season.

The model estimates the points of a player who features in a match. Callers scale
that by expected minutes, which already include availability. Coefficients live in
``data/projection-model.json`` and are produced by ``scripts/fit_projection_model.py``,
which builds its training rows with the same ``rate_features`` function.
"""
from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
import json
from typing import Any

SEASON_FIELDS = (
    "total_points", "bps", "expected_goals", "expected_assists", "defensive_contribution",
    "expected_goals_conceded", "saves", "creativity", "threat",
)
# Near-zero for these positions, so a stray value must not move the projection.
IGNORED_FIELDS = {
    "GKP": {"expected_goals", "expected_assists", "creativity", "threat", "defensive_contribution"},
    "DEF": {"saves"}, "MID": {"saves"}, "FWD": {"saves"},
}
RECENT_GAMEWEEKS = 4
# Validation started with four completed Gameweeks; earlier rounds have too little evidence.
MIN_COMPLETED_GAMEWEEKS = 4


def _number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


@lru_cache(maxsize=1)
def load_projection_model() -> dict[str, Any]:
    return json.loads(files("fpl_toolkit").joinpath("data/projection-model.json").read_text())


def season_stats_by_code(bootstrap: dict[str, Any]) -> dict[int, dict[str, float]]:
    """Season totals keyed by stable player code; incomplete rows are left out."""
    rows = {}
    for element in bootstrap.get("elements") or []:
        if not isinstance(element, dict) or element.get("code") is None:
            continue
        if any(element.get(field) is None for field in SEASON_FIELDS + ("minutes",)):
            continue
        rows[int(element["code"])] = {field: _number(element[field]) for field in SEASON_FIELDS + ("minutes",)}
    return rows


def rate_features(stats: dict[str, Any], position: str, recent_minutes: float,
                  position_rates: dict[str, dict[str, float]], shrink_minutes: float) -> dict[str, float]:
    """Per-90 rates pulled toward the position average, plus the recent minutes share."""
    minutes = _number(stats.get("minutes"))
    averages = position_rates[position]
    features = {
        field: averages[field] if field in IGNORED_FIELDS[position] else (_number(stats.get(field)) + averages[field] * shrink_minutes / 90.0) / (minutes + shrink_minutes) * 90.0
        for field in SEASON_FIELDS
    }
    features["recent_share"] = min(1.0, max(0.0, recent_minutes / (90.0 * RECENT_GAMEWEEKS)))
    return features


def build_projection(stats: dict[str, Any] | None, position: str, recent_match_evidence: dict[str, Any] | None,
                     current_gameweek: int | None, model: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Return the fixture-independent part of a player's projection, or None to fall back."""
    model = model or load_projection_model()
    completed = len({row.get("gameweek") for row in (recent_match_evidence or {}).get("gameweeks") or []})
    if (not stats or position not in model["positions"] or current_gameweek in (None, 0)
            or int(current_gameweek) < MIN_COMPLETED_GAMEWEEKS or not completed):
        return None
    recent = [_number(row.get("minutes")) for row in recent_match_evidence["gameweeks"]]
    weights = model["positions"][position]
    features = rate_features(stats, position, sum(recent) * RECENT_GAMEWEEKS / completed,
                             model["position_rates"], model["shrink_minutes"])
    return {
        "model": model["version"],
        "base": round(weights["intercept"] + sum(weight * features[name] for name, weight in weights["features"].items()), 3),
        "home": round(weights["home"], 3),
        "difficulty": round(weights["difficulty"], 3),
        "match_minutes": model["match_minutes"],
        "minutes_reliability": model["minutes_reliability"],
    }


def match_points(projection: dict[str, Any], match: dict[str, Any]) -> float:
    """Expected points for one match if the player features for typical minutes."""
    venue = match.get("venue")
    home = 1.0 if venue == "H" else 0.0 if venue == "A" else 0.5
    difficulty = min(5.0, max(1.0, _number(match.get("difficulty")) or 3.0))
    return max(0.0, projection["base"] + projection["home"] * home + projection["difficulty"] * (difficulty - 3.0))
