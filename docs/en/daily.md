# Daily Automation

Daily Automation (`AutoDailyTask`) runs the integrated daily modules from one entry point and records a combined result.

**Its current scope is ordinary City Estate income only.** Coffee Workshop and Redvine Card Game must be entered and started manually, and are not part of Daily Automation yet. Sign-in, mail, and similar modules are not automated either. This task does not complete every daily activity in the game automatically.

## Before running

- The game is on its main screen with Simplified Chinese UI, visible in the foreground in 16:9.
- No unresolved [estate claim guard](estate.md#claim-guard) exists. If one does, verify the balance and resolve it manually first.
- Decide whether you want a preview or an actual claim. Daily Automation uses its own task configuration and previews by default.

## What happens

1. It checks that the main screen is ready and that no claim guard is pending. If a condition is not met, no game action is taken.
2. It enters **City Moves → Estate → City Estate** and reads ordinary income using the same recognition flow as the estate task.
3. By default it previews only. Only when `Read Only (No Claim)` is turned off does it click to claim, check the balance change, and verify the cooldown.
4. It presses `Esc` to return to the main screen. The run reports success only if the module completed, the game returned to the main screen, and no new unconfirmed claim guard remained.

## Results and reports

Each run writes a JSON report to `reports/daily/`. The app keeps up to the 30 most recent reports.

| Status | Meaning |
| --- | --- |
| `completed` | The estate module succeeded (preview or verified claim) and confirmed the return to the main screen |
| `partial` | Some steps ran, but the module did not fully succeed; review the details |
| `failed` | The run could not start or failed to execute, such as wrong screen, recognition timeout, or failed confirmation |
| `blocked` | An unresolved estate claim guard exists, so the task refused to act |

Reports help you see whether a run previewed, claimed, or stopped early. They do not replace checking the game balance. If a report says incomplete, or you cannot tell whether a claim happened, read [Claim Guard](estate.md#claim-guard) before doing anything else.

## Limitations

- Start on the main screen. It does not search for an entry from the login screen or another activity.
- Switching windows, stopping the task, or freezing game frames can end a run early. An incomplete run is never reported as successful.
- Current modules are mainly verified with offline screenshots and simulated input, not long real-game sessions. Start with the read-only preview and compare the recognized values with the game screen.
