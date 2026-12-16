# Daily Automation (`AutoDailyTask`)

`AutoDailyTask` is a one-time foreground task started from the main screen (HUD). It chains the modules in this repository that can **navigate, verify their result and return to the HUD by themselves**. Currently it contains:

| Order | Module | Behaviour |
| --- | --- | --- |
| 1 | City Estate ordinary income | From the main screen, open **City Trends → Estate → City Estate**, preview or claim once, verify the receipt and return to the main screen |

## Why only City Estate for now

The local `AutoCoffeeTask` and `AutoCardGameTask` are state machines that start on an already-open Coffee Workshop or card-game screen. They cannot enter from the HUD or confirm a return to it. Wiring them directly into Daily Automation would wait or send input on the wrong page, so they remain separate one-time tasks. Sign-in, mail, roaming, detective and other modules from the upstream reference that require user-captured templates were not copied either: this repository has no corresponding authorised templates or configuration.

`AutoDailyTask` is therefore an **extensible daily skeleton plus the modules that can be verified today**, not a promise that every daily activity is connected. A future module should be added only after it can enter from the HUD, verify its result and return to the HUD under the same constraints.

## Settings

The task inherits all City Estate settings with unchanged defaults:

| Key | Default | Meaning |
| --- | --- | --- |
| `Read Only (No Claim)` | `True` | Preview without clicking 「当前可领取」; set to `False` to claim after checking the live readings |
| `Accept One Extra Column` | `False` | Accept a balance change one larger than the preview in one column; enable only after checking the game rules |
| `OCR Threshold` | `0.75` | Minimum OCR confidence for estate text and numbers, 0–1 |
| `Navigation Timeout (s)` | `30.0` | Maximum time to reach the estate page from the main screen, 3–120 seconds |
| `Step Timeout (s)` | `10.0` | Maximum wait for each page transition or the claim receipt, 2–120 seconds |

Simplified Chinese UI, a foreground game window and 16:9 only. A non-16:9 capture, failed capture, background game or conflicting page state stops before input.

## Success conditions and safety guard

- It shares `configs/estate-guard.json` with `AutoEstateTask`; there is no second pending-action ledger. If the guard is unresolved at start, Daily Automation is blocked before capture or any input.
- Before the claim click the preview balance is persisted to the guard. The guard is cleared only when the receipt matches the preview. Timeouts, send errors and mismatches leave it in place, so the next run still refuses input. Check the in-game balance manually and delete the guard file to unlock.
- Daily is stricter than the standalone estate task: a module must be successful, **confirm a return to the main screen and leave no unresolved guard** to count as `completed`. A successful preview without a confirmed return is `partial`, not success.
- A failed guard clear never retries the claim. The report is marked `partial` and warns that the next run will be blocked.

## Status and reports

Each run atomically writes a JSON report under `reports/daily/` named `YYYYMMDD-HHMMSS-<run_id>.json`; only the latest 30 reports created by this task are kept. Reports contain no raw frames, OCR boxes or UIDs; `notes` may contain in-game values such as estate preview and balance.

| Top-level `status` | Meaning |
| --- | --- |
| `completed` | The module succeeded, returned to the main screen and left no unresolved guard |
| `partial` | The module itself succeeded, but the return to the main screen was not confirmed or the guard is still pending |
| `failed` | The module did not succeed (for example unconfirmed receipt, capture failure or background game) |
| `blocked` | An unverified claim guard already existed; no capture or input was attempted |

The module entry records `outcome`, `returned_home`, `claim_confirmed`, `guard_pending`, `notes` and a readable `report`. A report write failure only logs a warning: it never retries an already-verified game action or changes the game result to a failure.

## Tests

`tests/TestDaily.py` covers report aggregation, atomic writes and retention, completed/partial/failed/blocked outcomes, a leftover guard, and report-write failure without retry. All tests run offline and send no input to the real game.
