# FPL Draft Season Toolkit

This project turns public FPL and FPL Draft data into an in-season decision toolkit:

1. fetch the official Draft player pool;
2. fetch league details and ownership/availability;
3. normalize every player's owner and status;
4. persist a minimal, name-free ownership state across GitHub Actions runs;
5. infer opponent adds/drops by diffing state snapshots;
6. attach a four-Gameweek fixture matrix;
7. score roster value, floor, upside, role evidence and return-aligned stash value;
8. grade recent finalized performances from the official Standard FPL event feed, retaining xG/xA and using official defensive contribution as a small outfield tie-break when present, while mapping safely to Draft players through the shared stable player code;
9. optionally collect finalized API-Football process evidence into a provider-neutral shadow state without changing recommendations;
10. apply expiring, source-linked transfer evidence to availability, destination fixtures, acquisition advice and H2H eligibility;
11. compare same-position waiver replacements and recommend a legal starting XI;
12. project and audit H2H matchups across a four-Gameweek window;
13. retain aggregate opponent transfer and completed-lineup decisions;
14. use a verified 90-pick draft history as a small, decaying opponent prior;
15. retain material updates throughout each actionable Gameweek decision cycle and surface decision-relevant health/transfer cases;
16. summarize urgent user-relevant signals on a decision-first Overview; and
17. produce a redacted machine-readable report for a GitHub Pages dashboard.

## Identifier

The live Draft entry ID for this repository is `336654`, from:

`https://draft.premierleague.com/entry/336654/`

If league auto-discovery is unavailable for the current API response, set the repository variable `FPL_DRAFT_LEAGUE_ID` once. No Premier League password or session cookie is stored.

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
export FPL_DRAFT_ENTRY_ID=336654
# Optional fallback if entry payload does not expose league ID:
export FPL_DRAFT_LEAGUE_ID=12345
fpl-toolkit --publish
```

Open `public/index.html` through a local web server after collection.

## Maintainer onboarding

Agents and maintainers should begin with [Maintainer Onboarding](docs/MAINTAINER_ONBOARDING.md). It records the source-of-truth boundaries between current ownership, locked historical lineups, next-Gameweek advice, cross-feed player identity, transfer eligibility, Available recommendations and H2H tactical simulations. Root `AGENTS.md` contains the concise repository instructions.

## Private Standard FPL Phase 1 POC

The repository also contains an isolated, read-only proof of concept for the budget-and-transfer game at `fantasy.premierleague.com`. It does not alter or publish to the existing Draft dashboard.

Supply an ordinary standard FPL entry URL; developer tools and authentication data are not required for the public locked-squad prototype:

```bash
export FPL_STANDARD_ENTRY_URL='https://fantasy.premierleague.com/en/entry/123456/event/1'
fpl-toolkit --mode standard-fpl
```

The command writes `data/private/standard-fpl-poc.json`, which is gitignored because it contains squad and recommendation state. The configured entry identifier is used only during collection and is omitted from the saved report. The report:

- imports the newest publicly locked 15-player squad;
- reuses the shared player, availability, fixture and role intelligence;
- recommends a legal XI and orders the three outfield substitutes;
- recommends a captain and vice-captain using a transparent heuristic; and
- preserves the scoring-Gameweek versus next-actionable-Gameweek distinction.

Public picks can be stale for the next deadline after the manager makes a transfer. The POC labels that limitation and does not claim to know current purchase/selling prices, banked free transfers or chip availability. It does not submit any FPL action, and `--publish` is deliberately rejected in Standard FPL mode.

The source-independent [private snapshot contract](docs/STANDARD_FPL_PRIVATE_SNAPSHOT.md) is also implemented. The personal [browser-local snapshot helper](docs/STANDARD_FPL_SNAPSHOT_HELPER.md) produces that identifier-free file; wait for its installer to report ready, and reinstall the bookmark after helper updates. Set `FPL_STANDARD_PRIVATE_SNAPSHOT` to the downloaded JSON file under `data/private/`. The toolkit will then validate and use the exact decision-Gameweek squad, purchase/selling prices, bank, free transfers and chip state. Credentials or raw browser storage must not be used to create this file.

The private report now validates the squad against the season-versioned 2026/27 rules. The isolated [single-transfer legality and ranking layer](docs/STANDARD_FPL_TRANSFER_LEGALITY.md) checks same-position replacement, selling-price affordability, club quota, free-transfer use and incremental point-hit cost, then ranks legal candidates with transparent heuristics. Point hits remain a separate `HIT REVIEW` warning, not a fake net-points projection. Without exact private team state, transfer ranking is explicitly unavailable.

With an exact private snapshot, the report now turns that shortlist into one conservative `CONSIDER` or `HOLD` decision with plain-language reasons. It can explain an insufficient heuristic gain, low evidence, a point hit, weak fixture or Start Score improvement, selling-value risk and the option to bank a transfer. The first pre-deadline decision is frozen in the private report and compared with the same Gameweek's player points afterward. This is a bounded counterfactual, not proof that the manager followed the advice or a claim about total-team causality.

The [four-Gameweek squad outlook](docs/STANDARD_FPL_SQUAD_OUTLOOK.md) now adds a legal XI, ordered bench, captaincy, availability pressure, bench-cover count, core starters and rotation players for every actionable round. It stays inside the private Standard report and uses Start Score and Captain Score only as transparent selection heuristics.

For hands-on visual testing, the [browser-local private report viewer](docs/STANDARD_FPL_PRIVATE_VIEWER.md) is published as a standalone Pages asset. It asks the manager to choose the locally generated `standard-fpl-poc.json`, renders it only in the current tab's memory and performs no report upload or browser persistence. It remains unlinked from the public Draft dashboard because it is not secure hosted report delivery.

The [self-hosted runner discovery](docs/STANDARD_FPL_SELF_HOSTED_RUNNER.md) recommends a separate, ephemeral Standard FPL container on the manager's own Unraid server as the next personal-use step. It would remove the laptop Python requirement without publishing private state or entering the Draft/H2H pipeline; it is documented but not yet implemented.

The future toolkit page is planned to offer `Draft H2H` and `Standard FPL` as separate modes in a shared shell. That selector is intentionally not exposed on the public Draft dashboard until secure private Standard report delivery exists; switching modes must never mix their report objects.

## Recent Match Evidence

The report's `intelligence_model.recent_match_evidence.freshness` records whether the scoring round is included, still awaiting Standard FPL's finish/data-check flags, or missing from collection. Draft results can be final before this separate evidence feed is ready. Transfer reviews consume the same checked feed and can therefore lag the official result. A fresh report timestamp alone does not mean every evidence section includes that round.

New pre-deadline evaluation pairs retain all 15 players' Start Score components, projected points and baseline/challenger selection flags in `selection_inputs`. These inputs freeze with the pair; older pairs are never backfilled. Use them to investigate disagreements prospectively without changing selection weights after a single result.

Recent Match Evidence v1 remains outcome-led and uses only finalized official FPL Gameweeks. Points, BPS, expected goal involvement and minutes retain the dominant share. The collector also retains official xG and xA for diagnosis and, for outfield position groups where the feed contains real defensive-contribution values, reallocates only 10 percentage points of the match grade to position-relative defensive contribution. If that signal is absent, the exact legacy weights are used; goalkeeper scoring is unchanged. Recency weighting, sample-confidence shrinkage and the existing ±5 intelligence adjustment cap are preserved.

## External Match Evidence shadow mode

API-Football is the first optional external provider. Set `FPL_EXTERNAL_STATS_PROVIDER=api_football` and provide `API_FOOTBALL_KEY` as a GitHub Actions secret. Missing credentials, provider failures, unmatched fixtures and ambiguous player mappings fail neutral and do not block the normal FPL collector.

External Match Evidence v1 currently uses only finalized Premier League process activity that adds information beyond the official outcome-led grade: shots, shots on target, key passes and successful dribbles. It does not use API-Football's match rating in the model, and it deliberately excludes external tackle/interception activity from this first process score to avoid double-counting official FPL defensive contribution. Goalkeepers receive no external process score.

Provider players are mapped to the official FPL stable player `code` through an exact team-scoped identity check. Ambiguous or unmatched players are excluded rather than fuzzy-joined, with an explicit override hook available for verified edge cases. The derived shadow state is saved at `data/state/external-match-evidence.json`; raw provider payloads, provider player/fixture IDs, credentials and raw per-match statistics are not persisted. The public report exposes only aggregate provider status and mapping counts.

Shadow scores are recency weighted and confidence shrunk. A diagnostic combined score allows at most a 20% external share at full confidence; after one 90-minute appearance the effective external weight is only about 2.2%. Crucially, the shadow score is not passed into `attach_intelligence`, so Available, Recommended XI, H2H, Planner and every current recommendation remain unchanged while the evidence is evaluated over several Gameweeks.

## GitHub Actions

The workflow runs every four hours at minute 17 and can also be run manually. `FPL_DRAFT_ENTRY_ID` is configured as `336654` in the workflow. `FPL_DRAFT_LEAGUE_ID` is optional unless live API validation shows it is needed. API-Football shadow collection requires `FPL_EXTERNAL_STATS_PROVIDER=api_football` and an `API_FOOTBALL_KEY` repository Actions secret to be exposed to the collector environment.

The notification email address is deliberately not committed. When email alerts are implemented, the address and provider API key should be GitHub Actions secrets.

## Privacy

League payloads can contain manager names. Raw API responses and full historical snapshots are gitignored. Minimal ownership and aggregate manager-decision states persist only what is needed for change detection and opponent profiling. External shadow state contains derived scores keyed by the public official FPL player code, not raw API-Football records or provider identifiers. The public report strips real manager names and entry IDs, but keeps each manager's chosen league team name as the H2H label.

## Current boundary

The toolkit now includes projections, recent finalized-match evidence, recommendation scoring, injury-return timing, transfer-aware selection eligibility, stash/roster value, opponent-drop monitoring, personalised add/drop comparisons, Recommended XI, a decision-first Overview, H2H scouting and evidence-weighted opponent decision profiles. API-Football process evidence is currently a shadow experiment only and cannot change any recommendation. Material Decision Updates persist through the current actionable Gameweek, while the previous two completed decision cycles remain available as a compact archive. Once a Gameweek locks, live scoring and outcome diagnostics remain attached to that round while every actionable recommendation advances to the next open Gameweek. The Available view supplies the primary season-value add/drop verdict; an H2H move is a secondary one-Gameweek simulation and can differ because it ranks projected XI gain. It remains decision support rather than an automated transaction system. Opponent profiles observe outcomes rather than intent: unsubmitted waiver requests are invisible, draft influence is deliberately small, and early samples are pulled toward neutral. Return dates come only from readable official FPL news, expected minutes and projected points remain transparent heuristics, and the model does not ingest press conferences or specialist medical reporting.

The Python package version in `pyproject.toml` is separate from feature/model versions shown in the dashboard. Do not use package version `0.1.0` as evidence that a particular intelligence, H2H or interface model is deployed.

## Commercial-access concept

The current feasibility findings, agreed product directions, league-configuration research, model-generalization risks and paid-beta release gates are maintained in [Commercial Access Feasibility and Onboarding Concept](docs/COMMERCIAL_FEASIBILITY.md). It is the handover record for future work on selling access to the toolkit; it does not describe features that are already implemented unless explicitly marked as confirmed.

The separate [Standard FPL Mode Analysis](docs/STANDARD_FPL_MODE_ANALYSIS.md) records the feasibility, reusable modules, new calculations, data risks and phased design for supporting the budget-and-transfer game at `fantasy.premierleague.com`. It deliberately distinguishes standard FPL from Classic scoring inside FPL Draft. The [current-team authentication discovery](docs/STANDARD_FPL_AUTH_DISCOVERY.md) documents why FPL's login client cannot be reused by the GitHub Pages app, the no-credentials boundary and the next bounded personal experiment. The [private snapshot contract](docs/STANDARD_FPL_PRIVATE_SNAPSHOT.md) defines the strict source-independent handoff into the current analysis pipeline, while [Standard FPL Squad and Single-Transfer Legality](docs/STANDARD_FPL_TRANSFER_LEGALITY.md) records the dated rules and evaluator boundary.


## Scoring and outcome integrity (9 September 2026)

Development tests require Node.js (CI uses Node 22) as well as the Python development dependencies, because the outcome renderer is exercised as JavaScript.

- Equal statistics receive equal percentile ranks; player IDs do not break scoring ties.
- Draft role estimates use completed fixture opportunities, including missed matches, with two match-equivalents of prior evidence. Finalized recent minutes and starts take precedence over live cumulative statistics. Blank weeks add no opportunities; doubles add both. Missing event evidence falls back to completed-season totals when no player fixture is active. Historical production and role remain distinct, heuristic inputs.
- H2H projected points sum each fixture's contribution. Expected minutes in player components remain per match; `expected_gameweek_minutes` and `fixture_count` expose the aggregate. Blank weeks have zero projected points and zero range.
- Outcome diagnostics v0.2 retain separate scoring-week fixtures and freeze the first valid next-actionable-week forecast before rollover. A first capture after the lineup deadline cannot become eligible merely because kickoff is still pending.
- Forecast actuals resolve against the complete scoring player pool, independent of current ownership. Missing player points stay unknown and exclude the sample from calibration.
- Legacy zero forecasts are preserved with an exclusion reason and removed from calibration, including retained history. Their original predictions are never reconstructed with hindsight. This migration runs on collection; deploying source alone does not update existing JSON.

The scheduled collector reads the optional GitHub Actions repository secret `API_FOOTBALL_KEY`. If it is absent, external evidence remains `missing_api_key`; connecting the secret enables shadow collection only, not recommendation changes. Never put the key in repository files or public reports.


## Recommendation integrity (25 December 2026)

- **Season totals:** the raw-points part of baseline and floor blends last season's total with this season's total scaled to 38 matches, on the existing minutes-based evidence weight. A zero-minute prior row counts as missing history, not as evidence.
- **Dated returns:** `return_projection` restores availability (100% after a suspension, 75% after an injury) and fit-role minutes from the return Gameweek. The official chance always governs the first planning Gameweek; undated absences and transfer blocks are unchanged.
- **Short absences:** a dated absence of at most two rounds does not make a drop timely.
- **Projected points:** availability is applied once, through expected minutes.
- **Locked players:** `locked_players` holds dropped players with Draft status `l`. They cannot be added until the next deadline passes, so their comparison is capped at CONSIDER.
- **Swap value:** `projected_points_gain` is the change in the Recommended XI's projected points, next round and across the window. It is display evidence and changes no verdict.
- **Forecast record:** `outcome_diagnostics.calibration` keeps one compact row per eligible round after detailed history expires.

Forecasts already frozen before this change keep their original values.

## Action priorities (10 September 2026)

Available now groups one PRIORITY MOVE and qualifying ALTERNATIVE targets per outgoing player. Other comparisons are CONSIDER or HOLD / WATCH; no priority is forced. Priority requires combined improvement >=20, HIGH comparison evidence, full availability, >=65 expected minutes, a fixture in the decision week, non-negative floor/future deltas, and baseline production no more than five points below the outgoing player. It must address <=50 availability or a >=15-minute role improvement with >=15 immediate-value gain. These are conservative heuristic gates, not calibrated guarantees. Among qualifying targets, the highest combined score leads.

Overview and H2H use that shared priority: H2H can simulate leading priority moves but cannot promote a marginal comparison or fallback. Stash comparisons remain monitoring decisions. Existing comparison numbers and the old classification remain diagnostic data (`comparison_action`); the public action is the new label. A collector run after merge is needed to update the report.

### Transfer explanation refinement (10 September 2026)

Priority gates remain unchanged. A candidate that fails only production protection may join an existing priority group as an **ALTERNATIVE** when its baseline is at most 10 points below the outgoing player's, and available recent evidence has confidence ≥70, score ≥70, at least three completed Gameweeks and at least 240 minutes. This bounded heuristic recognises recent improvement without treating a short run as proof of lasting quality. Such a fallback cannot become the lead, create a priority group, or be promoted by H2H. All other eligibility, evidence, timing and value checks still apply.

Cards explain the specific failed priority checks, including the baseline comparison. Transfer reasons remain readable on mobile. Equal-rank waiver-label changes use a neutral badge; retained SWAP NOW → PRIORITY MOVE events are corrected without deleting decision history.

### League Activity and transfer outcomes (21 September 2026)

League Activity retains the latest 500 observed ownership changes across unchanged collections, with collection timestamps, first actionable Gameweeks and chosen team names. Existing manager add/drop records are migrated using “Released by” and “Signed by” when counterparties were not recorded; missing historical changes cannot be reconstructed. Only new snapshot changes feed Decision Updates and manager transaction capture.

Transfer reviews compare balanced, same-position add/drop batches across up to four completed Gameweeks, without guessing individual pairings. Original roster-value differences remain descriptive. New batches freeze projected incoming-minus-outgoing points for each round; final official points are joined from Standard to Draft through stable player codes. Missing final points or exact historical squads remain pending; missing original forecasts are unrated. A subsequent sale or re-acquisition of a dropped player stops further observations but retains results already observed; legacy and unbalanced batches are unrated. Incoming started points describe submitted-XI usage, not autosub-adjusted team gain.

The transfer component now uses performance above that frozen forecast, averaged per player per Gameweek; acquisition performance and submitted-XI usage are tracked separately. It replaces the previous heuristic transfer bonus within the same ±0.8 future-point budget, reaches full weight only after twenty observed batch-Gameweeks (five full four-round reviews), and leaves missing/unrated evidence neutral. This avoids rewarding already-projected squad gains twice; results remain noisy evidence rather than proof of managerial skill. Lineup evidence keeps its separate ±0.8 budget, the draft prior fades over ten observed completed rounds, and the total adjustment stays capped at ±2 points. Frozen active-Gameweek forecasts are unchanged. State retains 200 batches per manager; the public view shows the latest 100 reviews. The first collection after deployment activates this schema; each observed completed round contributes a small amount of evidence, including reviews stopped early.


### Prospective selection evaluation (21 September 2026)

Evaluation v0.3 preserves the original planning forecast and separately saves the last collected pre-deadline recommendation with a points-only experimental XI from the same squad and timestamp. The latest pair refreshes while the decision Gameweek is actionable, then freezes together on rollover; kickoff alone is not the deadline check. No historical deadline pairs are invented. Completed comparisons use raw XI player points without simulated autosubs; missing player results invalidate the paired comparison. The challenger maximises the existing projected points across legal formations, respects transfer selection blocks and does not affect Recommended XI, waivers or H2H advice. Last collected does not mean collected exactly at deadline. One pending pair and eight detailed completed rounds are retained, plus a compact `calibration` row for every eligible round. The first post-deployment collection starts prospective tracking; the existing early GW6 forecast is preserved.

Transfer evidence now includes observed rounds from ongoing and stopped reviews, weighted by observation duration within the existing cap. Acquisition performance is independent of whether the player was started; submitted-XI points remain descriptive. These are heuristic signals, not proof of skill. The small historical replay (GW4 tied; GW5 +4 raw points for the challenger) motivates an experiment, not a production optimiser switch. No new prediction weights have been fitted.

### Reviewed external ratings

The collector attaches `intelligence.external_ratings` to players and publishes coverage under `intelligence_model.reviewed_external_ratings`. This descriptive shadow evidence does **not** change XI, waiver or points scores. It is not an independent prediction. Provider algorithms can share underlying event data.

Reviewed inputs live in `src/fpl_toolkit/data/reviewed-ratings.json`. Each record requires an official stable player code, provider (FotMob, Sofascore or Flashscore), HTTPS provider source URL, UTC observation timestamp, season start year, Premier League competition, last fully covered Gameweek, rating on a 0–10 scale, appearances, starts and minutes. Verify the actual page includes the latest completed round before updating the record; a fresh crawl of an old page is insufficient. Never mix cup ratings into league averages or combine different providers into one average. Records expire after 48 hours and are rejected when the season or completed-Gameweek coverage differs. Missing evidence is neutral, not a zero rating. Samples below five appearances or 450 minutes are marked small. Only explicit public fields are retained.

The initial three reviewed FotMob records are a limited comparison, not league-wide coverage. Renew them from verified sources or allow them to expire. Broader coverage and prospective validation are required before adding any production scoring weight. No past predictions are reconstructed. Player drawers display accepted ratings with source links, collection time, season, finalized round, appearances, minutes and small-sample warnings. Missing starts are shown as unavailable, never inferred.

The scheduled collector now enables `FPL_FOTMOB_RATINGS=true`: a bounded public-page pilot for explicit entries in `data/fotmob-mappings.json` inside the package (the current 15-player squad plus Rayan and Doku). It reads embedded structured page data, not search snippets or blocked API routes, and verifies provider identity, current club, season, and latest finalized league fixture by date/opponent/venue. Cup matches are excluded; later unchecked league matches invalidate the record. Requests time out after 15 seconds, use at most three workers and 30 mappings, and never bypass challenges. Failed collection is explicit and neutral; automatic mode does not substitute curated records after failure. Public page structure is not a guaranteed API and may break.

A prospective `ratings-shadow-v1` selection experiment requires FotMob coverage for **all 15 squad members** with matching season/round. Mapping coverage alone does not meet that gate: injured players absent from the latest match log, stale pages or failed requests can still prevent a comparison. It applies an experimental, uncalibrated multiplier to the existing points-only selection objective: `(rating - 7) * 0.05`, capped at ±5%, shrunk by appearances/5 and minutes/450. It does not change the production XI, waiver scores, or points forecasts. Frozen deadline pairs retain source inputs and experimental multipliers; completed raw-XI points are compared against the existing points-only challenger, without simulated autosubs. Existing locked rounds are not backfilled. Maintain verified mappings after squad changes. No experiment is emitted when coverage is incomplete.


## Outside Match Evidence v0.1.0

An optional, display-only release makes verified UEFA or club match usage available in selected Draft player drawers. The small GW13 pilot shows whether a player started or came off the bench, the competition, opponent, date, and source. It makes no external browser requests until the reader follows a source link, and has no dependency on the collector or on API credentials. It does not change points, lineup, waiver, Planner, or H2H decisions. No live collection has been added.

Release and rollback: see [the v0.1.0 runbook](docs/OUTSIDE_MATCH_EVIDENCE_V01.md).
