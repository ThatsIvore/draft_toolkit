"""Express waiver comparisons as projected points for the recommended XI."""
from __future__ import annotations

from typing import Any

from .h2h import _lineup_projection
from .optimizer import recommend_lineup


def _xi_total(squad: list[dict[str, Any]], gameweek: int) -> float | None:
    lineup = recommend_lineup(squad, gameweek)
    return _lineup_projection(lineup, gameweek)["total"] if lineup.get("is_valid") else None


def attach_projected_gains(
    players: list[dict[str, Any]],
    my_squad: list[dict[str, Any]],
    gameweeks: list[int],
) -> list[dict[str, Any]]:
    """Add the change in projected XI points from each compared swap.

    This is display evidence only: it does not change any recommendation. A
    swap that improves the bench but not the XI correctly shows about zero.
    """
    gameweeks = [int(gameweek) for gameweek in gameweeks]
    before = {gameweek: _xi_total(my_squad, gameweek) for gameweek in gameweeks}
    if not gameweeks or any(total is None for total in before.values()):
        return players
    for player in players:
        replacement = player.get("replacement")
        if not replacement or replacement.get("action") == "HOLD / WATCH":
            continue
        drop_id = replacement.get("drop_player_id")
        swapped = [player if row.get("player_id") == drop_id else row for row in my_squad]
        after = {gameweek: _xi_total(swapped, gameweek) for gameweek in gameweeks}
        if any(total is None for total in after.values()):
            continue
        gains = [after[gameweek] - before[gameweek] for gameweek in gameweeks]
        replacement["projected_points_gain"] = {
            "gameweeks": gameweeks,
            "next": round(gains[0], 1),
            "window": round(sum(gains), 1),
        }
    return players
