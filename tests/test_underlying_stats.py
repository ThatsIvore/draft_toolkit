import subprocess

import requests

from fpl_toolkit.underlying_stats import collect_underlying_stats, season_label

BOOTSTRAP = {"events": [{"id": 1, "deadline_time": "2026-08-21T17:30:00Z"}]}
HEADER = "player_id,match_id,minutes_played,total_shots,shots_on_target,touches_opposition_box,chances_created\n"


def _csv(*rows):
    return HEADER + "".join(",".join(map(str, row)) + "\n" for row in rows)


def test_league_matches_are_totalled_and_mapped_to_draft_ids():
    pages = {15: _csv((10, "26-27-prem-a-vs-b", 90, 3, 1, 6, 2), (10, "26-27-efl-cup-a-vs-c", 90, 9, 9, 9, 9)),
             16: _csv((10, "26-27-prem-a-vs-d", 45, 1, "", 2.0, 1), (11, "26-27-prem-a-vs-d", 0, "", "", "", ""),
                      (99, "26-27-prem-a-vs-d", 90, 5, 5, 5, 5))}
    urls = []

    def fetch(url):
        urls.append(url)
        return pages[int(url.split("/GW")[1].split("/")[0])]

    stats, summary = collect_underlying_stats(BOOTSTRAP, [15, 16], {10: 1, 11: 2}, fetch)
    assert stats == {1: {"gameweeks": [15, 16], "minutes": 135, "shots": 4, "shots_on_target": 1, "box_touches": 8, "chances_created": 3}}
    assert summary["status"] == "available" and summary["recommendations_affected"] is False
    assert all("/2026-2027/" in url for url in urls)


def test_failures_and_schema_changes_are_neutral():
    def fetch(url):
        if "GW15" in url:
            raise requests.ConnectionError("down")
        return "wrong,columns\n1,2\n" if "GW14" in url else _csv((10, "x-prem-y", 90, 1, 1, 1, 1))

    stats, summary = collect_underlying_stats(BOOTSTRAP, [14, 15, 16], {10: 1}, fetch)
    assert summary["status"] == "partial" and summary["gameweeks"] == [16] and stats[1]["shots"] == 1
    assert collect_underlying_stats(BOOTSTRAP, [15], {10: 1}, fetch) == (
        {}, {"source_url": summary["source_url"], "gameweeks": [], "players": 0, "recommendations_affected": False, "status": "unavailable"})
    assert collect_underlying_stats({"events": []}, [15], {}, fetch)[0] == {}
    assert season_label({"events": {"data": BOOTSTRAP["events"]}}) == "2026-2027"


def test_drawer_panel_shows_rates_source_and_escapes():
    subprocess.run(["node", "-e", r"""
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const c = {esc: v => String(v).replaceAll('&','&amp;').replaceAll('<','&lt;')};
vm.createContext(c); vm.runInContext(fs.readFileSync('public/intelligence-v3.js','utf8'), c);
const stats = {gameweeks:[13,14,15,16],minutes:180,shots:4,shots_on_target:'<b>',box_touches:9,chances_created:0};
const html = c.underlyingStatsPanel({intelligence:{underlying_stats:stats}});
assert(html.includes('GW13–16') && html.includes('2.0 per 90') && html.includes('FPL-Core-Insights'));
assert(html.includes('&lt;b>') && !html.includes('<b><b>'));
assert.strictEqual(c.underlyingStatsPanel({intelligence:{}}), '');
"""], check=True)
