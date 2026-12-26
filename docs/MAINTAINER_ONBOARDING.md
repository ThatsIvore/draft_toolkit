# Maintainer onboarding

Last reviewed: 26 December 2026

This is the repository-owned handoff for agents and maintainers. The source and tests remain authoritative; update this document when a durable data boundary or recommendation meaning changes.

## Product boundary

The public product is an advisory FPL Draft Head-to-Head dashboard. It may recommend actions but never submits them. The repository also contains an isolated private Standard FPL proof of concept. Standard squad, price, bank, transfer, captaincy, and chip state must never enter the Draft collector or `public/data/latest.json`.

FPL Draft Classic scoring and odd-sized H2H average-team fixtures remain unsupported until their separate report paths are implemented and validated. See [Authenticated FPL Draft Setup Audit](FPL_DRAFT_LIVE_SETUP_AUDIT.md).

## Sources of truth

| Output | Authoritative input | Gameweek | Important rule |
|---|---|---:|---|
| Current squad and opponent ownership | Current Draft `element-status` ownership | Now | Ownership can change after a deadline and must not rewrite a locked historical lineup. |
| Official Lineup | Draft entry-event picks | Scoring Gameweek | Resolve all 15 historical picks against the complete normalized player pool, because a post-deadline waiver may have removed one from the current squad. Reject an incomplete exact lineup instead of displaying 14 players. |
| Recommended XI | Current squad and selection model | Decision Gameweek | This is toolkit advice, not a submitted lineup. Start Score is not projected FPL points. |
| Recent Match Evidence | Finalized and data-checked Standard FPL event feed | Completed Gameweeks | Standard and Draft element IDs can differ. Map them through the official stable player `code`; never join cross-feed evidence by numeric element ID alone. |
| Transfer eligibility | Official availability plus curated, expiring transfer evidence | Decision horizon | A reliable agreed or confirmed league exit is a hard selection/acquisition block. Every lineup, waiver, H2H, threat, outlook, and planner consumer must enforce it independently. |
| Available recommendation | Same-position waiver comparison | Decision Gameweek and four-Gameweek value | `PRIORITY MOVE`, `ALTERNATIVE`, `CONSIDER`, or `HOLD / WATCH` is the primary roster-action verdict. |
| Locked players | Draft `element-status` value `l` | After the next deadline | Recently dropped and not addable yet. Keep them out of `available_players`, priority groups and H2H moves. |
| Dated return | Official news date plus fixtures | From the return Gameweek | Read availability and minutes per round through `availability_for_gameweek`; never apply the next-round chance to later rounds when a return is dated. |
| Projected points | `data/projection-model.json` coefficients plus official season totals | Every collection | Refit with `scripts/fit_projection_model.py`; build features only through `rate_features` so training and production match. Keep `previous_model_points` until the check has enough rounds. |
| Shots and chances | FPL Core Insights | Last completed rounds | Display only. Do not feed scoring without a new holdout test that shows a gain. |
| H2H tactical move | Simulation of a waiver-supported candidate in the likely XI | Next matchup | This is a secondary one-Gameweek countermeasure. It must be labelled as tactical and must not silently override a stronger season-value verdict on Available. When the surfaces differ, inspect both models and explain the criteria rather than presenting either as universally authoritative. |
| Frozen outcome | First eligible pre-deadline forecast | Scoring Gameweek | Never rewrite a frozen forecast with later information. Exclude first-time mid-Gameweek baselines from calibration. |

## Main data flow

1. `collector.py` fetches Draft ownership, Draft bootstrap, fixtures, and the separate Standard bootstrap/event feed used for recent evidence.
2. `normalize.py`, `fixtures.py`, `transfer_intel.py`, `recent_match_evidence.py`, and `intelligence.py` build the shared player evidence.
3. `waivers.py`, `optimizer.py`, `injury_stash.py`, `h2h.py`, `planner.py`, `outcomes.py`, and `changefeed.py` produce distinct decision surfaces.
4. `privacy.py` is the final public redaction boundary.
5. `public/data/latest.json` is rendered by the feature-versioned dashboard assets. `public/about.html` defines user-facing terminology and limitations.

Do not assume that attaching a field once guarantees every consumer uses it safely. Eligibility rules that prevent a player from being selected or treated as a threat require downstream regression coverage.

## Recommendation precedence

The dashboard deliberately answers different questions:

1. **Available:** Is this a sufficiently strong same-position roster upgrade after immediate value, floor, upside, future value, and evidence are considered?
2. **H2H:** If a waiver-supported candidate were added, which legal swap produces the largest projected XI gain for the next matchup?

Available v0.6.0 selects at most one PRIORITY MOVE per outgoing player, grouping qualifying fallback targets as ALTERNATIVE. CONSIDER and HOLD / WATCH cannot be promoted by H2H. No priority is required. See README action-priority gates; keep evidence, immediate timing, and production-value protection separate from raw score differences. Historical action labels may remain in archived Decision Updates; new events and current urgency use the new verdict.

## Gameweek lifecycle

- `current_gameweek` is the live or most recent scoring round.
- `decision_gameweek` is the first round a new lineup or transaction can affect.
- During a live round, keep official lineup, live score, and outcome diagnostics on the scoring Gameweek while advancing Recommended XI, Available, Health & Transfers, H2H scouting, and Planner.
- Require the planning window to begin with the decision Gameweek.

## Privacy and state

- The Draft entry ID in repository configuration is intentionally public, but it must not leak into the published report.
- Public opponent labels may use chosen league team names. Remove real manager names and internal entry/owner identifiers.
- Raw payloads, full snapshots, and private Standard reports remain gitignored.
- Compact ownership and decision state may be committed only through the established collection workflow.
- Do not infer unsubmitted waiver, trade, or lineup intent.

## Change workflow

1. Fetch current `main` and inspect `git status`, recent commits, and applicable instructions.
2. For old work, run `git rev-list --left-right --count origin/main...<branch>` and inspect changes made since the merge base. Refresh before trusting previous tests.
3. Trace a behavior through generator, report schema, renderer, About documentation, and tests.
4. Add focused behavioral coverage; then run the full suite and `git diff --check`.
5. Open an unmerged pull request. Merge only after explicit approval for that PR and its verified head.
6. Report merge, Pages deployment, collection, and live-data behavior as separate states.

## Test map

| Concern | Primary coverage |
|---|---|
| Scoring versus decision horizon and collector integration | `tests/test_collector_horizon.py` |
| Current ownership versus locked lineup | `tests/test_collector_horizon.py`, `tests/test_lineup_frontend.py` |
| Cross-feed player identity and recent grades | `tests/test_recent_match_evidence.py`, `tests/test_collector_horizon.py` |
| Transfer eligibility and downstream H2H behavior | `tests/test_transfer_intel.py`, `tests/test_optimizer.py`, `tests/test_h2h.py` |
| Waiver semantics | `tests/test_waivers.py` |
| Public privacy | `tests/test_h2h_privacy.py`, mode-isolation and POC tests |
| Dashboard behavior | `tests/*frontend.py` plus rendered desktop/mobile inspection |

## Version vocabulary

`pyproject.toml` and `fpl_toolkit.__version__` contain the installable Python package version. Model and dashboard components use independent feature versions such as intelligence v0.6, H2H v1.3, and Overview v1.0. Do not infer deployment or model behavior from the package version alone.

## Documentation status

Feature documents should identify whether they describe **implemented**, **discovery**, **unsupported**, or **superseded** behavior and include a review date when rules or external interfaces can change. Keep `README.md` as the product and local-run overview, this file as the maintainer handoff, and `public/about.html` as the user-facing explanation.


## Outcome and scoring corrections (implemented, 9 September 2026)

Keep the scoring fixture matrix alive through outcome calculation while recommendations retain the actionable fixture window. Outcome diagnostics v0.2 store at most one `pending_forecasts` entry for the next decision Gameweek, promote it unchanged on rollover, and retain eight completed outcome records. Legacy zero forecasts are quarantined for calibration without overwriting original projection values.

Resolve forecast actuals using the complete scoring player pool. An unknown actual is `null`, not zero, and cannot support calibration. Temporary role fixture counts and scoring fixtures must not reach public output. Player percentile ties use equal ranks. Role opportunities count completed matches independently of player minutes, and H2H points sum fixture contributions rather than treating a double as a small difficulty bonus.

`tests/test_scoring_integrity.py` covers ID invariance, missed appearances, partial-live stability, double/blank projections, forecast promotion, legacy migration, and ownership-independent actuals. `tests/test_collector_horizon.py` verifies scoring fixtures, pre-deadline capture, and public field isolation through collection.

Transfer refinement: bounded recent-evidence exceptions are fallback-only; see README for exact gates. Preserve the fully qualified lead even when a fallback has a higher combined score. Equal-rank label changes use neutral badges, including retained migration events.


## Paired deadline evaluation (21 September 2026)

Evaluation v0.3 preserves the original planning forecast and separately saves the last collected pre-deadline recommendation with a points-only experimental XI from the same squad and timestamp. The latest pair refreshes while the decision Gameweek is actionable, then freezes together on rollover; kickoff alone is not the deadline check. No historical deadline pairs are invented. Completed comparisons use raw XI player points without simulated autosubs; missing player results invalidate the paired comparison. The challenger maximises the existing projected points across legal formations, respects transfer selection blocks and does not affect Recommended XI, waivers or H2H advice. Last collected does not mean collected exactly at deadline. One pending pair and eight completed rounds are retained. The first post-deployment collection starts prospective tracking; the existing early GW6 forecast is preserved.

Transfer evidence now includes observed rounds from ongoing and stopped reviews, weighted by observation duration within the existing cap. Acquisition performance is independent of whether the player was started; submitted-XI points remain descriptive. These are heuristic signals, not proof of skill. The small historical replay (GW4 tied; GW5 +4 raw points for the challenger) motivates an experiment, not a production optimiser switch. No new prediction weights have been fitted.

`selection_trial.py` is evaluation-only. `pending_deadline_selections` stores the latest valid pair separately from immutable `pending_forecasts`; `deadline_selection` and `selection_comparison` follow the existing bounded outcome history. Capture must use actionable fixtures and evaluation must use scoring fixtures and the complete scoring player pool. Partial transfer review confidence uses observed rounds, never the number of collections.
