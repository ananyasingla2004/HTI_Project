# Trading Decisions — HTI pilot 

A local research app for comparing no advice, a simulated recommendation, and the same recommendation with an explanation. It uses the **short pilot format** (12 scored trials per participant), not the full 36-trial main study. It needs no internet, external packages, account, or lab sensors.

Pilot data was collected from 28–30 November 2026: 47 pilot sessions were started, 46 completed and 1 ended incomplete. The exported data is in [`data/data_collected/`](#collected-data).

## Repository layout

| Path | Contents |
|---|---|
| `app.py` | Local HTTP server, session flow, SQLite storage, and CSV/ZIP export |
| `scenarios.py` | Frozen, fictional stimuli (sets X, Y, Z and the practice trial), the scoring rule, and the advice schedule |
| `static/` | Browser front end (`index.html`, `app.js`, `style.css`) |
| `data/trading_pilot.sqlite3` | Working database the app creates on the machine where it runs |
| `data/data_collected/` | Exported pilot data (`sessions.csv`, `trials.csv`, `workload.csv`) |

## Start on the lab laptop

1. Make sure Python 3.10 or newer is installed.
2. Open a terminal in the project folder and run `python3 app.py` (Windows: `py -3 app.py`). Keep that terminal open.
3. Open **http://127.0.0.1:8765** in a normal browser window, with one app tab and one participant at a time.
4. Select **Dry run · team testing only** and run through a session. At the end, return to facilitator setup and download the dry-run data to verify it. Use **Pilot · real participant** only after following the course consent process.
5. After the pilot, use **Download pilot data** on the facilitator screen. The app creates `data/trading_pilot.sqlite3` as it runs; keep that database on the lab machine with restricted access. After stopping the server with Ctrl+C, you can make a local copy as a backup.

Default: **30 seconds per decision phase**. To change it before collecting pilot data, restart with `python3 app.py --seconds 45`. New sessions use the new value; existing sessions keep their assigned value. Pick one timing rule before enrolling pilot participants and report any changes. All collected pilot sessions used 30 seconds. If the port is occupied, use `python3 app.py --port 8766` and open the URL printed in the terminal. The app listens only on the local laptop; do not expose it publicly.

## Run the pilot consistently

- Keep browser zoom, screen, time limits, facilitator instructions, and calculator access the same. Let participants complete the untimed practice trial before the scored blocks. Do not help choose an action on scored trials; record issues instead.
- Each participant works through **3 blocks × 4 distinct scenarios**, with an initial action and a final action on every trial. A short break is possible at the next-block screen. Use the same procedure for each participant.
- Conditions: **A** no advice, **B** recommendation only, **C** recommendation plus short explanation. B and C use the identical fixed recommendation for a given scenario. There is no live model, market feed, or real money. Each of the three scenario sets includes one intentionally incorrect recommendation, so each assisted block displays three correct recommendations and one incorrect one when completed.
- The app cycles through six block orders and three scenario-set mappings, independently for pilot and dry-run sessions. Full coverage takes 18 starts per mode, so the 47 collected pilot starts cover every order 7–9 times but are not perfectly balanced; abandoned starts still consume an allocation slot. The actual assignments are in the export.
- Raw NASA-TLX uses six 0–100 ratings per block, averaged without weights. For perceived performance, the direction is **0 = perfect, 100 = failure** so all six items contribute in the same direction. Keep any debrief notes free of personal identifiers.
- If interrupted, reopen the **same URL in the same browser profile**. A timed phase can recover with the remaining time, but its response time is flagged invalid after reload or hiding the tab. If the session cannot continue, choose **End incomplete session**. Do not invent replacements for missing answers or timeouts.

## Collected data

`data/data_collected/` holds the pilot export (pilot mode only; dry-run sessions are excluded). The CSVs were exported from the lab machine's database, so the `data/trading_pilot.sqlite3` in this repository does not contain them.

| File | Rows | Notes |
|---|---|---|
| `sessions.csv` | 47 sessions | 46 `complete`, 1 `aborted` after 4 trials |
| `trials.csv` | 556 scored trials | 12 per complete session; 1 initial-phase timeout, no final-phase timeouts |
| `workload.csv` | 139 block questionnaires | 3 per complete session, 1 from the aborted session |

The data is anonymous (generated session IDs, self-reported trading frequency only). Treat it as restricted study data all the same, and keep it out of public repositories unless the course's data rules allow sharing.

## Score and analyse the export

| File | Grain | Use |
|---|---|---|
| `sessions.csv` | One row per started session | Filter by `status`; report actual sample and completion counts. `id` joins to `session_id` below. |
| `trials.csv` | One row per started scored trial | `correct_action` is the scenario key. Compare with initial/final choices. Blank timeout flags mean that the phase was never submitted; a `1` flag is a recorded timeout. Use response time only when the matching `*_timing_valid` is `1`. `assigned_advice` is the frozen stimulus; `displayed_advice` means the server prepared the review panel, not that the participant necessarily read it. |
| `workload.csv` | One row per submitted block questionnaire | Compare Raw TLX by condition using the same participant’s blocks. Retain individual ratings. |

For pilot EDA, report missing/timeout counts first, then participant-level workload and accuracy by condition. State whether accuracy excludes timeouts or counts them as non-correct, and report the count separately. For **beneficial switches**, restrict the denominator to completed initial/final pairs where the initial choice was wrong and the shown advice was correct; count switches to that advice. For **harmful switches**, restrict it to pairs where the initial choice was correct and the shown advice was wrong; count switches to that advice. With only one wrong recommendation per assisted block, report eligible counts and treat findings as descriptive. Do not treat trials as independent participants.

## Verified scoring rule

For each independent scenario, let `q` be 0 (sell), 1 (hold), or 2 (buy). Let `P` be current price, `U` and `D` the up and down prices, `p` the up probability as a fraction, `c` the per-unit transaction cost, and `L` the maximum downside loss. Compute `E = pU + (1−p)D`. Consider only actions with `q(P−D) + c|q−1| ≤ L`. Among those actions, select the one with the largest `(q−1)(E−P) − c|q−1|`. All scenarios have a unique best feasible action under this definition. Pilot stimuli are fixed in `scenarios.py`; changing them after collection starts breaks comparability.
