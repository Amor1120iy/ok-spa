# Daily Tasks (formerly Daily Automation)

**Daily Tasks** is a dedicated sidebar page and the only entry point for daily steps. It runs the integrated daily modules and records the result. The manual task list no longer shows a separate Daily Automation card, while the execution engine stays registered for the page to start, stop, and report progress.

**What is integrated:** ordinary City Estate income, plus three free reward pages — 城中漫游 (claiming finished task rows and the 20–100 activity-tier gifts), 侦探行令 (the 纪事 / 行录 one-click collect), and 阶段计划 (red-dotted stage rewards). Auto Training is a separate manual task outside these six steps (see [Standalone Auto Training](#auto-training)); this page also has two optional OCR claim sections, off by default: sign-in (only when exactly one `待领取` card and its same-column `领取` button are confirmed) and mail (only a single explicit `领取全部` / `一键领取`; it does not open or read messages and leaves single attachments alone). These optional sections have offline recognition and flow tests but still need a complete live-client verification, so observe one run before enabling them. Coffee Workshop and Redvine Card Game remain separate tasks and are not started automatically by Daily Tasks. Dispatch, activity top-up, and other activities are not integrated yet. Daily Tasks therefore cannot complete every daily activity in the game for you.

Reward and training UI templates were adapted from the interface patches referenced by [ok-sp](https://github.com/Els00Qan/ok-sp) and [Xicheng-Z/ok-sp](https://github.com/Xicheng-Z/ok-sp). Only templates needed to locate controls are kept (`assets/daily/ui.npz`); this project's flows, claim guard, and OCR validation are independent implementations, with no upstream Python code included.

The conservative recognition and boundary-control approach was also informed by [Xicheng-Z/ok-sp](https://github.com/Xicheng-Z/ok-sp)'s training, sign-in, and mail modules. The optional claim actions and fail-closed rules here are independent implementations. Unknown pages, inconsistent readings, or an unconfirmed bill stop the task instead of falling back to a guessed click.

## Before running

- The game is logged in and on its main screen, with Simplified Chinese UI and a visible 16:9 picture.
- There is no unresolved [claim guard](estate.md#claim-guard). The City Estate step on the Daily Tasks page uses `configs/estate-guard.json`, and the reward sections use a separate `configs/daily-guard.json` in the same directory. If either file exists, check the corresponding in-game state and resolve it first.
- Decide whether this run is a preview or an actual claim. **Daily Tasks** uses its own task configuration; `Read Only (No Claim)` is on by default and it will not claim anything.
- On the **Daily Tasks** page in the game navigation, the left pane lists six steps with independent small switches: City Estate income, Roam rewards, Detective Pass (纪事 and 行录), Stage Plan rewards, Opening sign-in, and Mail claim-all. The first four are on by default; the two experimental OCR steps are off by default. Drag a row's handle to change the top-to-bottom execution order (or focus the handle and press ↑ / ↓). Switches and order save immediately to the task configuration. Select a row to see only its step name and description on the right; the bottom bar selects all steps or starts and stops the task. No current state, execution order, run options, or safety rules are shown there.
- After you turn off `Read Only (No Claim)`, the enabled steps may actually claim. In read-only mode only an enabled City Estate step may run; other enabled steps are skipped without opening their pages. The task only claims and never spends: it does not buy levels, unlock passes, or confirm any purchase or choice dialog.

## What happens

1. It checks that the game is on the main screen and that no claim guard is pending. If a condition is not met, it does not operate the game.
2. It follows the enabled steps in the saved top-to-bottom order; a disabled step is skipped without opening its page. Adjacent enabled steps for the same reward pages may share one reward run (for example, consecutive Roam, Detective Pass, and Stage Plan steps). Placing an optional OCR step between them runs the groups in your chosen order instead. If every step is off, it does not operate the game.
3. **City Estate income** (on by default): opens **City Moves → Estate → City Estate** and reads the forecast, balance, and cooldown of ordinary income. In read-only mode it records the result without claiming. Only after you turn off `Read Only (No Claim)` does it click to claim, verify the balance change and cooldown, and return to the main screen. If this step is off while read-only is on, all other reward steps are also skipped by read-only and the run is not marked complete.
4. **Roam rewards** (on by default): presses `F2` for the to-do panel and switches to 城中漫游. It claims finished task rows whose progress is full (such as `进度3/3`), then the red-dotted gifts at 20 / 40 / 60 / 80 / 100 activity, and stops scanning that area once the 100 tier is claimed. Only buttons recognized as 领取 with their points badge are clicked; 前往 is never clicked.
5. **Detective Pass** (on by default): opens it from the `Esc` menu. Only when the 纪事 or 行录 tab shows a red dot does it click that page's 一键收取 and handle the 已获得 receipt or the level-up prompt.
6. **Stage Plan rewards** (on by default): opens it from the `Esc` menu and claims only red-dotted stage rewards.
7. **Opening sign-in** (experimental OCR, off by default): opens 开幕签到 from the events entry and clicks only when exactly one `待领取` card and one same-column `领取` button are read consistently. It confirms with a receipt, a changed card state, or a receipt seen consistently for at least two frames within the window.
8. **Mail claim-all** (experimental OCR, off by default): clicks only after two consecutive readings confirm a single explicit `领取全部` / `一键领取` on the mail page, then confirms via a receipt or the vanished claim control. Ambiguous or unrecognized pages stop without a click. It does not open or read individual messages or handle individual attachments.
9. Each execution group tries to return to the main screen with `Esc`. The run is marked complete only if every enabled step finished, the game returned to the main screen, and no unconfirmed claim guard was left behind.

Every page state must read the same on two consecutive frames before any click. A red dot without a confirmed 一键收取 button stops that section instead of clicking blindly. If any section stops, later sections do not run; the task still tries to return to the main screen and reports partial completion or failure honestly.

If you switch windows, pause or stop the task, or the game screen stops updating, the run may end early. An incomplete run is never marked successful.

Before sending any input, the task confirms read-only that it has not been stopped, the game window is valid, and the executor is not paused. When the game is actually in the foreground, it also confirms that you are not physically holding `Ctrl`, `Alt`, `Shift`, `Win`, or a mouse button. If that cannot be confirmed it refuses input and ends the run instead of trying again. Before every claim click on a reward page it writes a pending record to `configs/daily-guard.json`; training claims use `configs/training-guard.json`. It is cleared only after the screen confirms the receipt or the claimed state. A failed click, timeout, or inconsistent reading keeps the record; the corresponding module does not run on the next attempt and the report is marked Blocked. Resolve it as for the estate claim guard: confirm the actual in-game reward and stamina state first, then delete the matching file manually. Do not delete the record just to keep the run going.

## Standalone Auto Training {#auto-training}

Auto Training is a separate manual task, **not one of the six steps on this page**, and it has no separate card toggle in Daily Tasks.

1. In the task configuration, choose a dungeon category and then a specific dungeon from the second-level options. Changing category clears an inapplicable old selection; the default `暂未选择` does not run and the task never guesses a dungeon.
2. Start Auto Training from the normal game view. It has no read-only mode: choosing a dungeon and starting it actually runs training, spends stamina, and claims rewards. The task enters the selected dungeon and takes the highest unlocked difficulty; it never chooses a party, buys stamina, or handles the weekly party-page flow.
3. By default it uses a fixed completed-round target; the configured multiplier can extend the run. It stops at the target or when insufficient stamina is detected and does not keep clicking through screens it cannot identify.
4. It checks the bill, multiplier, and reward receipt, then writes a separate report under `reports/training` without changing the daily step state.

This is an experimental task with offline simulated-test evidence only; it has not been verified end to end in the live game. Review its logs and reports before using it in your regular routine.

## Run reports

Each run saves a report in `reports/daily/`, keeping up to the 30 most recent reports. It contains the `city_estate`, `daily_rewards` (template rewards), and `daily_extras` (optional OCR) modules that actually ran, with per-section results (`roam` / `pass` / `plan` / `signin` / `mail`) recorded in your chosen order within each run group. Optional section outcomes include `claimed`, `already_done`, `waiting`, and `nothing_confirmed`. The report message lists disabled steps and steps skipped by read-only. If every step is off, no game input is sent and the result is not reported as completed.

The standalone Auto Training task writes its own run report under `reports/training/` each time, recording the chosen dungeon, mode, target, verified completed rounds and stamina, reward receipt, and whether it returned to the main screen. A daily report includes an `auto_training` module and its training report only when the embedded compatibility switch is enabled; normal UI does not expose that switch and standalone Auto Training does not need it.

When upgrading an older configuration, if the former `Claim Daily Rewards` master switch was off, non-estate steps migrate to off; if it was on, each step keeps its individual saved switch value. After migration, only the six independent step switches and saved order determine behavior. The legacy key remains only in stored configuration for migration compatibility and is hidden from task settings; it no longer overrides the individual switches or leaves steps locked off.

| Result | Meaning |
| --- | --- |
| Completed | Every enabled training, estate, reward, and optional section succeeded, and the game returned to the main screen |
| Partial | Some steps ran, but a module or section did not complete fully. Check the report to see where it stopped |
| Failed | The run could not start or failed to execute, for example because it was on the wrong screen, recognition timed out, the window became invalid, the executor paused, or a claim could not be confirmed |
| Blocked | An unconfirmed estate claim guard or reward claim record exists, so the task did not continue |

A report helps you see what happened, but it does not replace checking your in-game balance. If a report says incomplete or you cannot tell whether a claim succeeded, follow the [Claim Guard instructions](estate.md#claim-guard) before trying again.

For your first runs, keep read-only mode on and compare the forecast and balance readings with the game screen. After turning read-only off, watch one full run report of the reward sections before relying on it daily.
