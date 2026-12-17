# Daily Automation

Daily Automation runs the integrated daily modules from one starting point and records the result.

**For now, it only includes ordinary City Estate income.** Enter Coffee Workshop and Redvine Card Game manually and start their own tasks; sign-in, mail, and other activities are not integrated yet. Daily Automation therefore cannot complete every daily activity in the game for you.

## Before running

- The game is logged in and on its main screen, with Simplified Chinese UI and a visible 16:9 picture.
- There is no unresolved [estate claim guard](estate.md#claim-guard). If one exists, check your in-game balance and handle it first.
- Decide whether this run is a preview or an actual claim. Daily Automation uses its own settings; `Read Only (No Claim)` is on by default and it will not claim.

## What happens

1. It checks that the game is on the main screen and that no claim guard is pending. If a condition is not met, it does not operate the game.
2. It opens **City Moves → Estate → City Estate** and reads the forecast, balance, and cooldown of ordinary income.
3. In read-only mode it records the result without claiming. Only after you turn off `Read Only (No Claim)` does it click to claim, verify the balance change, and check the cooldown.
4. It presses `Esc` to return to the main screen. The run is marked complete only if the estate module succeeded fully, the game returned to the main screen, and no unconfirmed claim guard was left behind.

If you switch windows, pause or stop the task, or the game screen stops updating, the run may end early. An incomplete run is never marked successful.

## Run reports

Each run saves a report in `reports/daily/`, keeping up to the 30 most recent reports.

| Result | Meaning |
| --- | --- |
| Completed | The estate module succeeded (preview or verified claim) and returned to the main screen |
| Partial | Some steps ran, but the module did not complete fully. Check the report to see where it stopped |
| Failed | The run could not start or failed to execute, for example because it was on the wrong screen, recognition timed out, or a claim could not be confirmed |
| Blocked | An unconfirmed estate claim guard exists, so the task did not continue |

A report helps you see what happened, but it does not replace checking your in-game balance. If a report says incomplete or you cannot tell whether a claim succeeded, follow the [Claim Guard instructions](estate.md#claim-guard) before trying again.

For your first runs, keep read-only mode on and compare the forecast and balance readings with the game screen.
