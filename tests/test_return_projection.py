from datetime import datetime, timezone

import pytest

from fpl_toolkit.h2h import player_projected_points
from fpl_toolkit.intelligence import attach_intelligence, parse_expected_return
from fpl_toolkit.optimizer import player_start_score
from fpl_toolkit.waivers import attach_replacement_analysis


NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)
KICKOFFS = {17: "2026-12-26T15:00:00Z", 18: "2026-12-30T19:30:00Z",
            19: "2027-01-02T15:00:00Z", 20: "2027-01-06T19:30:00Z"}


def _player(player_id=1, chance=None, news="", points=90, minutes=1260, starts=14, **extra):
    return {
        "player_id": player_id, "player": f"P{player_id}", "position": "MID",
        "total_points": points, "minutes": minutes, "starts": starts,
        "goals_scored": 5, "assists": 5, "expected_goal_involvements": "9.0",
        "chance_next_round": chance, "news": news,
        "fixtures": [{"gameweek": gw, "matches": [{"difficulty": 3, "kickoff_time": kickoff}]}
                     for gw, kickoff in KICKOFFS.items()],
        "_completed_fixture_counts": {str(gw): 1 for gw in range(1, 17)},
        **extra,
    }


def _recent(minutes):
    return {"status": "available", "score": 60, "adjustment": 0, "gameweeks": [
        {"gameweek": gw, "minutes": value, "starts": int(value > 0)}
        for gw, value in zip(range(16, 12, -1), reversed(minutes))]}


def _enrich(player, minutes=(90, 90, 90, 90)):
    return attach_intelligence([player], now=NOW, current_gameweek=16,
                               recent_match_evidence={player["player_id"]: _recent(minutes)})[0]


def test_suspension_date_is_parsed():
    assert parse_expected_return("Suspended until 30 Dec", NOW) == "2026-12-30"
    assert parse_expected_return("Suspended until 2 Jan", NOW) == "2027-01-02"
    assert parse_expected_return("Suspended for one match", NOW) is None


@pytest.mark.parametrize("news,availability", [
    ("Suspended until 30 Dec", 100.0), ("Thigh injury - Expected back 30 Dec", 75.0)])
def test_dated_return_restores_later_rounds_only(news, availability):
    row = _enrich(_player(chance=0, news=news))
    assert row["intelligence"]["return_projection"]["gameweek"] == 18
    assert player_projected_points(row, 17)["projected_points"] == 0
    assert player_projected_points(row, 18)["projected_points"] > 0
    assert player_start_score(row, 17)["availability"] == 0
    assert player_start_score(row, 18)["availability"] == availability


def test_long_absence_does_not_erase_the_role_held_when_fit():
    row = _enrich(_player(chance=0, news="Thigh injury - Expected back 30 Dec", minutes=630, starts=7),
                  minutes=(0, 0, 0, 0))
    assert row["intelligence"]["return_projection"]["fit_minutes"] >= 80


def test_undated_or_distant_absence_stays_unprojected():
    for news in ("Knee injury - 25% chance of playing", "Hamstring injury - Unknown return date",
                 "Knee injury - Expected back 20 Feb"):
        row = _enrich(_player(chance=0, news=news))
        assert row["intelligence"]["return_projection"] is None
        assert player_projected_points(row, 20)["projected_points"] == 0


def test_official_chance_governs_the_first_planning_round():
    row = _enrich(_player(chance=0, news="Suspended until 26 Dec"))
    assert player_start_score(row, 17)["availability"] == 0
    assert player_start_score(row, 18)["availability"] == 100


def test_transfer_block_overrides_a_dated_return():
    row = _enrich(_player(chance=0, news="Suspended until 30 Dec",
                          transfer_intel={"blocks_selection": True, "blocks_acquisition": True}))
    assert row["intelligence"]["return_projection"] is None
    assert player_projected_points(row, 18)["projected_points"] == 0


def _swap(news):
    pool = [_player(1, 0, news, points=70), _player(2, points=95), _player(3, points=20)]
    rows = attach_intelligence(pool, now=NOW, current_gameweek=16,
                               recent_match_evidence={p["player_id"]: _recent((90,) * 4) for p in pool})
    return attach_replacement_analysis([rows[1]], [rows[0]], 17)[0]["replacement"]


def test_short_dated_absence_blocks_a_priority_drop_but_undated_does_not():
    blocked = _swap("Thigh injury - Expected back 30 Dec")
    assert blocked["action"] == "CONSIDER"
    assert blocked["priority_checks_failed"] == [
        "P1 is due back in GW18; a short absence does not justify a drop."]
    assert _swap("Thigh injury - Unknown return date")["action"] == "PRIORITY MOVE"


def test_absence_longer_than_two_rounds_can_still_be_a_priority_drop():
    assert _swap("Thigh injury - Expected back 6 Jan")["action"] == "PRIORITY MOVE"
