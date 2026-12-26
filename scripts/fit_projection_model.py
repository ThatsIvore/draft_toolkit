"""Fit and validate the calibrated points projection.

Needs numpy, and a local clone of https://github.com/olbauday/FPL-Core-Insights
(the author allows reuse and asks for a link back). Nothing here runs in the collector.

    python scripts/fit_projection_model.py CLONE --train 2025-2026 --test 2026-2027 --test-through 16 --write
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fpl_toolkit.projection_model import IGNORED_FIELDS, RECENT_GAMEWEEKS, SEASON_FIELDS, _number, rate_features  # noqa: E402

POSITIONS = {"Goalkeeper": "GKP", "Defender": "DEF", "Midfielder": "MID", "Forward": "FWD"}
FIRST_GAMEWEEK = 5
SHRINK_MINUTES = 360.0
PLAYED_MINUTES = 45
FEATURES = list(SEASON_FIELDS) + ["recent_share", "home", "difficulty"]


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def team_difficulty(teams: list[dict]) -> dict[tuple[int, str], float]:
    """Official 1-5 rating faced when the opponent plays at home ("H") or away ("A")."""
    ratings = {}
    for team in teams:
        home, away = _number(team["strength_overall_home"]), _number(team["strength_overall_away"])
        if home > 5:  # Older files store 1000-scale strengths next to the 1-5 rating.
            home = away = _number(team["strength"])
        ratings[int(team["code"]), "H"], ratings[int(team["code"]), "A"] = home, away
    return ratings


def load(root: Path, season: str, through: int):
    base = root / "data" / season
    players = {int(r["player_id"]): (int(r["player_code"]), POSITIONS.get(r["position"]), int(r["team_code"]))
               for r in read(base / "players.csv")}
    ratings = team_difficulty(read(base / "teams.csv"))
    stats, matches = defaultdict(dict), defaultdict(list)
    for gameweek in range(1, through + 1):
        folder = base / "By Gameweek" / f"GW{gameweek}"
        for row in read(folder / "player_gameweek_stats.csv"):
            values = {field: _number(row["event_points" if field == "total_points" else field]) for field in SEASON_FIELDS}
            stats[int(row["id"])][gameweek] = {**values, "minutes": max(0.0, _number(row["minutes"])), "starts": _number(row["starts"]),
                                                "chance": 100.0 if row["chance_of_playing_next_round"] in ("", None) else _number(row["chance_of_playing_next_round"])}
        for row in read(folder / "matches.csv"):
            if "-prem-" not in row["match_id"]:
                continue
            home, away = int(float(row["home_team"])), int(float(row["away_team"]))
            # FPL rates a fixture by the opponent's home strength for the home side, and vice versa.
            matches[home, gameweek].append(("H", ratings[away, "H"]))
            matches[away, gameweek].append(("A", ratings[home, "A"]))
    return players, stats, matches


def position_rates(players, stats) -> dict[str, dict[str, float]]:
    totals, minutes = defaultdict(lambda: defaultdict(float)), defaultdict(float)
    for player_id, weeks in stats.items():
        position = players.get(player_id, (0, None, 0))[1]
        if position is None:
            continue
        for row in weeks.values():
            minutes[position] += row["minutes"]
            for field in SEASON_FIELDS:
                totals[position][field] += row[field]
    return {p: {f: totals[p][f] / minutes[p] * 90.0 for f in SEASON_FIELDS} for p in sorted(minutes)}


def build_rows(players, stats, matches, rates, through):
    rows = []
    for player_id, weeks in stats.items():
        code, position, team = players.get(player_id, (0, None, 0))
        if position is None:
            continue
        for gameweek in range(FIRST_GAMEWEEK, through + 1):
            fixtures, target = matches.get((team, gameweek)), weeks.get(gameweek)
            past = [row for week, row in weeks.items() if week < gameweek]
            if not fixtures or target is None or not past:
                continue
            season = {f: sum(row[f] for row in past) for f in SEASON_FIELDS + ("minutes", "starts")}
            recent = [weeks.get(w, {}).get("minutes", 0.0) for w in range(gameweek - RECENT_GAMEWEEKS, gameweek)]
            features = rate_features(season, position, sum(recent), rates, SHRINK_MINUTES)
            features["home"] = np.mean([venue == "H" for venue, _ in fixtures])
            features["difficulty"] = np.mean([rating for _, rating in fixtures]) - 3.0
            rows.append({"player": player_id, "code": code, "gameweek": gameweek, "position": position, "features": features,
                         "season": season, "recent": recent,
                         # The previous round's snapshot is known before this deadline.
                         "chance": weeks.get(gameweek - 1, {}).get("chance", 100.0) / 100.0, "matches": fixtures,
                         "points": target["total_points"], "minutes": target["minutes"]})
    return rows


def design(rows, positions):
    """Shared effects plus shrunken position-specific deviations."""
    raw = np.array([[row["features"][name] for name in FEATURES] for row in rows])
    member = np.array([[float(row["position"] == p) for p in positions] for row in rows])
    return np.hstack([raw] + [raw * member[:, [i]] for i in range(len(positions))] + [member])


def fit(rows, positions, rates):
    x, y = design(rows, positions), np.array([row["points"] / len(row["matches"]) for row in rows])
    mean, scale = x.mean(0), x.std(0)
    scale[scale == 0] = 1.0
    z, target = (x - mean) / scale, y - y.mean()
    folds = np.array([row["gameweek"] for row in rows]) % 5
    best = None
    for penalty in np.logspace(1, 4.5, 15):  # Chosen by cross-validation inside the training season only.
        error = 0.0
        for fold in range(5):
            a, b = folds != fold, folds == fold
            beta = np.linalg.solve(z[a].T @ z[a] + penalty * np.eye(z.shape[1]), z[a].T @ target[a])
            error += ((target[b] - z[b] @ beta) ** 2).sum()
        if best is None or error < best[0]:
            best = (error, penalty)
    beta = np.linalg.solve(z.T @ z + best[1] * np.eye(z.shape[1]), z.T @ target) / scale
    intercept, n = y.mean() - mean @ beta, len(FEATURES)
    result = {}
    for i, position in enumerate(positions):
        combined = beta[:n] + beta[n * (i + 1):n * (i + 2)]
        named = {name: float(round(value, 5)) for name, value in zip(FEATURES, combined)}
        constant = intercept + beta[n * (len(positions) + 1) + i]
        for name in IGNORED_FIELDS[position]:  # Constant inputs: fold them into the intercept.
            constant += named.pop(name) * rates[position][name]
        result[position] = {"intercept": float(round(constant, 5)),
                            "home": named.pop("home"), "difficulty": named.pop("difficulty"), "features": named}
    return result, float(best[1])


def predict(row, model):
    weights = model["positions"][row["position"]]
    base = weights["intercept"] + sum(v * row["features"][k] for k, v in weights["features"].items())
    return [max(0.0, base + weights["home"] * (venue == "H") + weights["difficulty"] * (rating - 3.0)) for venue, rating in row["matches"]]


def expected_minutes(row, prior_minutes=85.0):
    """The toolkit's role estimate: two prior matches plus the last four rounds."""
    return min(90.0, (2 * prior_minutes + min(sum(row["recent"]), 360)) / 6) * row["chance"]


def minutes_reliability(rows, model):
    """Share of projected points that unflagged regulars deliver after rests, knocks and benchings."""
    regulars = [r for r in rows if r["chance"] == 1 and sum(r["recent"]) >= 144]
    projected = sum(sum(predict(r, model)) * expected_minutes(r) / model["match_minutes"] for r in regulars)
    return sum(r["points"] for r in regulars) / projected


def evaluate(rows, model, prior):
    """Compare with the previous formula, on a season the fit has never seen."""
    out = []
    for row in rows:
        season, last = row["season"], prior.get(row["code"])
        minutes = season["minutes"]
        current = season["total_points"] / minutes * 90 if minutes else 0.0
        weight = min(0.85, minutes / 1350)
        has_prior = bool(last and last["minutes"] > 0 and last["starts"] > 0)
        rate = last["total_points"] / last["minutes"] * 90 * (1 - weight) + current * weight if has_prior else current
        prior_minutes = min(90.0, last["minutes"] / last["starts"]) if has_prior else 60.0
        expected = expected_minutes(row, prior_minutes)
        old = sum(rate * expected / 90 * min(1.16, max(0.78, 1 + ((6 - d) * 20 - 60) / 250)) for _, d in row["matches"])
        new = sum(predict(row, model)) * expected / model["match_minutes"] * model["minutes_reliability"]
        out.append((row["gameweek"], row["player"], row["points"], old, new, sum(row["recent"]), minutes, row["minutes"], row["position"]))
    table = np.array([r[:8] for r in out], float)
    position = np.array([r[8] for r in out])
    gameweeks, actual = table[:, 0], table[:, 2]
    masks = {"regulars": table[:, 5] >= 144, "all with minutes": table[:, 6] > 0, "under 180 minutes": (table[:, 6] > 0) & (table[:, 6] < 180) & (table[:, 5] > 0)}
    summary = {}
    for name, mask in masks.items():
        def score(column):
            p, a, g = table[mask, column], actual[mask], gameweeks[mask]
            top = [a[g == w][np.argsort(-p[g == w])[:30]].mean() for w in np.unique(g)]
            return {"mae": round(float(np.abs(p - a).mean()), 3), "rmse": round(float(np.sqrt(((p - a) ** 2).mean())), 3),
                    "bias": round(float((p - a).mean()), 3), "top30_actual": round(float(np.mean(top)), 2)}
        summary[name] = {"rows": int(mask.sum()), "previous": score(3), "calibrated": score(4)}
    mask, rng = masks["regulars"], np.random.default_rng(7)
    ids = table[mask, 1]
    gain = np.abs(table[mask, 3] - actual[mask]) - np.abs(table[mask, 4] - actual[mask])
    groups = [np.flatnonzero(ids == i) for i in np.unique(ids)]
    draws = [gain[np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])].mean() for _ in range(1000)]
    summary["regulars"]["mae_reduction_95"] = [round(float(q), 3) for q in np.percentile(draws, [2.5, 97.5])]
    summary["by_position"] = {p: {"previous_mae": round(float(np.abs(table[mask & (position == p), 3] - actual[mask & (position == p)]).mean()), 3),
                                  "calibrated_mae": round(float(np.abs(table[mask & (position == p), 4] - actual[mask & (position == p)]).mean()), 3),
                                  "calibrated_bias": round(float((table[mask & (position == p), 4] - actual[mask & (position == p)]).mean()), 3)} for p in np.unique(position)}
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clone", type=Path)
    parser.add_argument("--train", default="2025-2026")
    parser.add_argument("--test")
    parser.add_argument("--test-through", type=int, default=38)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    players, stats, matches = load(args.clone, args.train, 38)
    rates = position_rates(players, stats)
    every = build_rows(players, stats, matches, rates, 38)
    rows = [r for r in every if r["minutes"] >= PLAYED_MINUTES * len(r["matches"])]
    positions = sorted(rates)
    weights, penalty = fit(rows, positions, rates)
    model = {
        "version": f"calibrated-v1-{args.train}", "trained_on": args.train, "fitted_at": date.today().isoformat(),
        "source": "https://github.com/olbauday/FPL-Core-Insights", "training_rows": len(rows), "ridge_penalty": round(penalty, 2),
        "shrink_minutes": SHRINK_MINUTES,
        "match_minutes": round(float(np.mean([r["minutes"] / len(r["matches"]) for r in rows])), 2),
        "position_rates": {p: {f: round(v, 5) for f, v in rates[p].items()} for p in positions}, "positions": weights,
    }
    model["minutes_reliability"] = round(float(minutes_reliability(every, model)), 4)
    if args.test:
        prior = {}
        for player_id, weeks in stats.items():
            if player_id in players:
                prior[players[player_id][0]] = {f: sum(r[f] for r in weeks.values()) for f in ("total_points", "minutes", "starts")}
        test_players, test_stats, test_matches = load(args.clone, args.test, args.test_through)
        test_rows = build_rows(test_players, test_stats, test_matches, model["position_rates"], args.test_through)
        model["validation"] = {"season": args.test, "gameweeks": [FIRST_GAMEWEEK, args.test_through], **evaluate(test_rows, model, prior)}
    print(json.dumps(model, indent=2))
    if args.write:
        path = Path(__file__).resolve().parents[1] / "src" / "fpl_toolkit" / "data" / "projection-model.json"
        path.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
