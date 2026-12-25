import subprocess

from fpl_toolkit.swap_points import attach_projected_gains


def _player(player_id, position, rate, availability=100):
    return {
        "player_id": player_id, "player": f"P{player_id}", "position": position,
        "fixtures": [{"gameweek": gw, "matches": [{"difficulty": 3}]} for gw in (17, 18)],
        "intelligence": {"points_per_90": rate, "expected_minutes": 90 * availability / 100,
                         "availability_score": availability, "sample_confidence": 100,
                         "floor_score": rate * 10, "upside_score": rate * 10, "roster_score": rate * 10},
    }


def _squad(**overrides):
    positions = ["GKP"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
    return [overrides.get(f"p{i}", _player(i, position, 4)) for i, position in enumerate(positions, 1)]


def _gain(candidate, squad, drop_id, action="PRIORITY MOVE"):
    candidate["replacement"] = {"action": action, "drop_player_id": drop_id}
    attach_projected_gains([candidate], squad, [17, 18])
    return candidate["replacement"].get("projected_points_gain")


def test_gain_is_measured_on_the_xi_across_the_window():
    gain = _gain(_player(99, "MID", 7), _squad(), 8)
    assert gain == {"gameweeks": [17, 18], "next": 3.0, "window": 6.0}


def test_bench_only_upgrade_shows_no_xi_gain():
    # Replacing an unavailable benched forward with another bench-level forward.
    gain = _gain(_player(99, "FWD", 1), _squad(p15=_player(15, "FWD", 4, availability=0)), 15)
    assert gain["window"] == 0


def test_hold_and_illegal_squads_are_left_without_a_number():
    assert _gain(_player(99, "MID", 7), _squad(), 8, "HOLD / WATCH") is None
    assert _gain(_player(99, "MID", 7), _squad()[:6], 8) is None


def test_card_leads_with_points_and_survives_older_reports():
    subprocess.run(["node", "-e", r"""
const vm = require('vm'), fs = require('fs'), assert = require('assert');
const context = {esc:String,openPlayer:()=>{},recommendationClass:x=>x};
vm.createContext(context);vm.runInContext(fs.readFileSync('public/waiver-v4.js','utf8'),context);
const r = {combined_delta:38.4,floor_delta:1,upside_delta:1,projected_points_gain:{gameweeks:[17,18,19,20],next:0.2,window:-1.4}};
const html = context.replacementSummary({replacement:r});
assert(html.includes('Projected XI +0.2 pts in GW17 · -1.4 over 4 GWs'));
assert(html.includes('Model score +38.4'));
delete r.projected_points_gain;
assert(!context.replacementSummary({replacement:r}).includes('Projected XI'));
"""], check=True)
