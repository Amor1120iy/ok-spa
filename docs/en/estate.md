# City Estate Income

City Estate Income (`AutoEstateTask`) recognizes and handles one **ordinary income** payout. It does not process other estate activities or daily features.

The task starts from the game's main screen, enters **City Moves → Estate → City Estate**, and reads the forecast, current balance, and cooldown for ordinary income. **By default it only previews; it does not claim.**

## Before running

- The game is on its main screen with Simplified Chinese UI, visible in the foreground in 16:9.
- If you plan to claim, first compare the forecast, balance, and cooldown recognized by the task with the actual game screen.
- Check for an old claim guard. If one exists, follow [Claim Guard](#claim-guard) before trying to claim again.

## Settings

| Option | Default | Meaning |
| --- | --- | --- |
| `Read Only (No Claim)` | On | Reads the forecast and balance, then returns to the main screen. Turn it off to actually claim |
| `Accept One Extra Column` | Off | After a claim, permits the balance reading to have one more digit column than forecast. Use this only when you have confirmed the difference is rounding in the game; keep it off when unsure |

OCR thresholds and step timeouts normally need no changes. If recognition is unstable, check aspect ratio, language, UI scale, and image clarity before relaxing thresholds.

## What happens

1. From the main screen, it opens the estate income screen and reads the current ordinary income state.
2. In read-only mode it does not click the claim button. It records the result and returns.
3. In claim mode it checks that the forecast is claimable and the readings agree, then clicks **Claim Available**.
4. It checks that the balance changes as expected, confirms the cooldown state, then presses `Esc` to return to the main screen.

If the screen is unexpected, a number cannot be read, the claim receipt cannot be confirmed, or the game loses focus, the task stops instead of continuing to click. Treat the actual state shown in the game as authoritative.

## Claim Guard

Before entering the actual claim phase, the task writes `configs/estate-guard.json`. This guard prevents a second claim while an earlier claim result is still unconfirmed.

The guard is kept when:

- waiting for the balance or cooldown to change after a claim times out;
- the balance change does not match expectations, or the claim result cannot be confirmed;
- sending the click fails, or the task is stopped or exits abnormally during the claim phase.

While the guard exists, further runs of the estate task and Daily Automation are refused without sending any game input. **To recover:**

1. Open City Estate manually in the game and check the ordinary income button, balance, and cooldown to determine whether the claim completed.
2. Fully stop the related tasks before retrying.
3. After confirming that `configs/estate-guard.json` belongs to this unresolved action, delete that file manually.
4. Run again in read-only mode first to make sure the screen is recognized correctly, then decide whether to claim.

Do not delete the guard just to dismiss the warning. Check the task report, logs, or screenshots first to understand the real in-game state.

## Troubleshooting

- **It did not claim.** `Read Only (No Claim)` is on by default. Make sure you changed the setting used by the task you actually ran: Daily Automation or City Estate Income.
- **It reports a balance mismatch.** Keep `Accept One Extra Column` off and compare the forecast and received balance manually. Enable it only if the difference is definitely game rounding.
- **The task stays on one screen.** Check that the game is still in the foreground, not covered or minimized, and uses 16:9. Review the task report and any diagnostic screenshot under `screenshots/`.
- **It stopped recognizing anything after a game update.** Updates can change UI layouts or fonts and require template recalibration. Keep the screenshot and logs from that run when reporting it.

## Current Verification Scope

The existing logic is mainly tested with real offline screenshots and simulated input. The full claim flow has not been verified end to end in the current live game. Keep the first run read-only, confirm that OCR values are reliable, and then decide for yourself whether to enable claims.
