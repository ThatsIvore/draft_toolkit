import json

import pytest

from fpl_toolkit.h2h import player_projected_points
from fpl_toolkit.intelligence import attach_intelligence
from fpl_toolkit.projection_model import (
    IGNORED_FIELDS, SEASON_FIELDS, build_projection, load_projection_model, match_points, season_stats_by_code,
)

RECENT = {"gameweeks": [{"gameweek": gw, "minutes": 90, "starts": 1} for gw in (13, 14, 15, 16)]}


def _stats(minutes=1350, **values):
    model = load_projection_model()["position_rates"]["MID"]
    return {**{f: model[f] * minutes / 90 for f in SEASON_FIELDS}, "minutes": minutes, **values}


def _points(stats, position="MID", difficulty=3, venue="H"):
    projection = build_projection(stats, position, RECENT, 16)
    return match_points(projection, {"difficulty": difficulty, "venue": venue})


def test_shipped_model_is_complete_and_beats_the_previous_formula_on_unseen_data():
    model = load_projection_model()
    assert set(model["positions"]) == {"GKP", "DEF", "MID", "FWD"}
    assert model["trained_on"] != model["validation"]["season"]
    regulars = model["validation"]["regulars"]
    assert regulars["calibrated"]["mae"] < regulars["previous"]["mae"]
    assert regulars["mae_reduction_95"][0] > 0
    assert abs(regulars["calibrated"]["bias"]) < 0.1
    for position, weights in model["positions"].items():
        assert weights["difficulty"] < 0 < weights["home"]
        assert not set(weights["features"]) & IGNORED_FIELDS[position]


def test_expected_goals_now_move_the_projection():
    average = _stats()
    assert _points(_stats(expected_goals=average["expected_goals"] + 5)) > _points(average) + 0.5


def test_short_hot_streak_is_pulled_toward_the_position_average():
    hot = {f: v * 3 for f, v in _stats(90).items()} | {"minutes": 90}
    steady = {f: v * 3 for f, v in _stats(1350).items()} | {"minutes": 1350}
    average = _points(_stats())
    assert average < _points(hot) < average + 0.5 * (_points(steady) - average)


def test_fixture_and_venue_direction_and_floor():
    assert _points(_stats(), difficulty=2) > _points(_stats(), difficulty=5)
    assert _points(_stats(), venue="H") > _points(_stats(), venue="A")
    assert match_points({"base": -9, "home": 0, "difficulty": 0}, {}) == 0


def test_stray_goalkeeper_attacking_value_is_ignored():
    assert _points(_stats(threat=500, expected_goals=3), "GKP") == _points(_stats(), "GKP")


@pytest.mark.parametrize("stats,recent,gameweek", [
    (None, RECENT, 16), (_stats(), RECENT, 3), (_stats(), {"gameweeks": []}, 16), (_stats(), RECENT, None)])
def test_missing_evidence_falls_back(stats, recent, gameweek):
    assert build_projection(stats, "MID", recent, gameweek) is None


def test_incomplete_source_rows_are_left_out():
    full = {"code": 7, "minutes": 90, **{f: "1.0" for f in SEASON_FIELDS}}
    assert set(season_stats_by_code({"elements": [full, {**full, "code": 8, "saves": None}, {"code": 9}]})) == {7}


def _row(chance=None, matches=1, stats=True):
    row = {
        "player_id": 1, "player": "P", "position": "MID", "total_points": 66, "minutes": 1350, "starts": 15,
        "goals_scored": 3, "assists": 3, "expected_goal_involvements": "5.0", "chance_next_round": chance, "news": "",
        "fixtures": [{"gameweek": 17, "matches": [{"difficulty": 3, "venue": "H"}] * matches}],
    }
    if stats:
        row["_season_stats"] = _stats()
    return attach_intelligence([row], current_gameweek=16, recent_match_evidence={1: RECENT})[0]


def test_projection_uses_calibrated_model_and_keeps_the_previous_value():
    result = player_projected_points(_row(), 17)
    assert result["projection_model"].startswith("calibrated-")
    assert result["previous_model_points"] > 0
    fallback = player_projected_points(_row(stats=False), 17)
    assert fallback["projection_model"] == "points-per-90-v1"
    assert fallback["projected_points"] == fallback["previous_model_points"] == result["previous_model_points"]


def test_calibrated_projection_scales_with_availability_doubles_and_blanks():
    fit = player_projected_points(_row(), 17)["projected_points"]
    assert player_projected_points(_row(chance=50), 17)["projected_points"] == pytest.approx(fit / 2, abs=0.1)
    assert player_projected_points(_row(chance=0), 17)["projected_points"] == 0
    assert player_projected_points(_row(matches=2), 17)["projected_points"] == pytest.approx(2 * fit, abs=0.1)
    assert player_projected_points(_row(matches=0), 17)["projected_points"] == 0


def test_public_report_carries_no_raw_season_totals():
    assert "_season_stats" not in json.dumps({k: v for k, v in _row().items() if not k.startswith("_")})
