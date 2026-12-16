# City Estate Income (AutoEstateTask)

`AutoEstateTask` is a one-time task (not a trigger): from the main screen it opens **City Trends → Estate → City Estate**, reads the **ordinary income** panel once, optionally claims it, verifies the receipt, then presses Esc to return to the main screen. The default is a **read-only preview** and never clicks 「当前可领取」.

## Scope

- Simplified Chinese UI and a **16:9 client area** only (calibrated on 1920×1080 and scaled proportionally; a 1924×1134 full-desktop capture is also accepted). Any other aspect (such as 16:10) stops before any keyboard or mouse input, with the reason reported.
- Requires the game window in the foreground: every action is preceded by a foreground check and a brand-new captured frame.
- Does not handle milestone rewards, rent/plan stages, or other estate panels—only ordinary income.

## Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `Read Only (No Claim)` | `True` | Only read and report ordinary income; never click 「当前可领取」. Keep this on until the reader has been checked on the live game. |
| `Accept One Extra Column` | `False` | Accept a receipt whose balance gain is one more than the preview in one column (rounding observed upstream). Enable only after checking the game rules. |
| `OCR Threshold` | `0.75` | Minimum OCR confidence (0-1) for estate text and numbers. |
| `Navigation Timeout (s)` | `30.0` | Total seconds allowed to reach the estate page (3-120 s). |
| `Step Timeout (s)` | `10.0` | Seconds allowed for each page transition, return, or claim receipt (2-120 s). |

## Behavior

1. At start, if an unverified claim guard file exists (see below), the task stops at once without any input.
2. OCR classifies the current page in fixed regions of a 1920×1080 coordinate space; a page is accepted only after two identical frames with a sane cooldown.
3. It follows the fixed path `main → Esc → City Trends → Estate → City Estate`, clicking only uniquely identified targets.
4. On the estate page it reads both ordinary-income preview columns (amount and per-minute rate), both wallet balance columns, and either the cooldown or the 「当前可领取」 label. Missing values stay `None`—they are never guessed or zero-filled.
5. If on cooldown, not ready, labels conflict, or readings are incomplete, it does not claim and simply returns.
6. Only when 「当前可领取」 is shown with complete readings does it prepare a claim: on a **fresh frame** it re-checks the page, target uniqueness, and unchanged income state; then it writes the guard file, clicks, and waits for the receipt.
7. A receipt is accepted only when the preview amount becomes zero, 「当前可领取」 disappears, the rate is unchanged, a cooldown appears and decreases, and the balance change exactly matches the preview in both columns. Otherwise there is no retry and no second click, and the failure is reported.

## Safety guard (`configs/estate-guard.json`)

- Before clicking 「当前可领取」, the pre-claim readings are written atomically to `configs/estate-guard.json`.
- The guard is cleared only after a verified receipt. If verification times out, the input call raises, the task is stopped, or the app crashes, the guard remains and **blocks all input** on the next run.
- When blocked, check the in-game balance first; once the result is clear, delete `configs/estate-guard.json` manually and run again.
- A corrupt or malformed file is treated as an unverified pending claim (fail closed).

## Results and failure codes

The task reports through `info_set("Task Result", ...)` and a notification log. Typical `outcome` values:

- `verified`: receipt verified and returned.
- `read_only`: read-only preview (default).
- `skipped`: on cooldown, skipped and returned.
- `not_ready` / `incomplete`: not ready or incomplete readings, nothing claimed.
- `state_conflict`: conflicting labels, nothing claimed.
- `unconfirmed`: receipt after a click was not confirmed; no retry.
- `not_foreground` / `guard_failed` / `send_error` / `reader_error` / `timeout`: stopped before the action or after an input error; see the result text.

## Tests

- `tests/TestEstate.py`: pure state machine and receipt verification.
- `tests/TestEstateGuard.py`: guard persistence and fail-closed corruption handling.
- `tests/TestEstateReader.py`: aspect normalization, number/button uniqueness, and rejection of a rearranging milestone frame.
- `tests/TestAutoEstateTask.py`: default read-only, validation, guard blocking, fresh-frame confirmation, background refusal, and error handling.

## Live verification status

The OCR regions and click points come from public UI coordinates and are covered by unit tests, but this repository has **not yet completed a live in-game end-to-end run**. For the first use, keep `Read Only (No Claim)` enabled: confirm the reported preview, balance, and cooldown values first, then consider turning off read-only to claim.
