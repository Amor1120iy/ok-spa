# Tasks at a Glance

ok-spa has two kinds of tasks:

- **One-time tasks** run once when you start them manually.
- **Background trigger tasks** stay enabled on the Tasks page. The executor checks the game screen repeatedly and acts when the matching screen or prompt appears.

All tasks support Simplified Chinese game UI only and require the game window to be visible and in the foreground. Read [Settings and Configuration](configuration.md) first.

## One-time tasks

One-time tasks never start just because the app is open. Start them manually from the task list. Only Daily Automation starts from the game's main screen; the others require you to enter their activity screen first.

| Task | Start from | What it does |
| --- | --- | --- |
| [Daily Automation](daily.md) | Game main screen | Runs the integrated daily modules in sequence: ordinary City Estate income, plus the free rewards on 城中漫游, 侦探行令, and 阶段计划 |
| [City Estate Income](estate.md) | Game main screen | Reads the forecast, balance, and cooldown of ordinary income. Previews by default; claiming is optional |
| [Coffee Workshop](coffee.md) | Inside the Coffee Workshop service screen | Serves customers, prepares drinks, and handles minigames in Daily, Fast, or Peak mode |
| [Redvine Card Game](cardgame.md) | Inside the Redvine Card Game screen | Reads your hand, plays cards, discards, handles in-game shop trades, and settles |

## Combat Assistance {#combat-assistance}

Combat assistance consists of three independent background tasks: **Auto Battle**, **Auto Resolve**, and **Auto Dodge**. They act only when a matching combat screen or prompt is visible in the foreground.

Before using them, enable **Simplified Combat** and **Offensive Assist** in the game. ok-spa is not a complete combat AI: it does not move your character, find paths, turn the camera, select targets, or cast active skills. Bring your character to the fight yourself. Without Simplified Combat enabled in the game, Auto Battle sends no combo input.

### Auto Battle

- After recognizing the Simplified Combat skill bar, with `Auto Lock` enabled (the default), presses `Lock Button` (middle mouse by default) once to try to lock a target, then holds the left button to perform basic combos. With `Auto Lock` off, it holds left only after you lock a target manually. It does not press again when a locked reticle is already visible. You can still lock a target manually; Auto Battle does not cancel or repeatedly switch an existing lock.
- Combat effects can briefly hide the skill bar. By default, the hold survives gaps shorter than 0.35 seconds and is released after longer gaps. It resumes only after the bar is confirmed visible again. Adjust this grace period with `HUD Loss Grace (s)`.
- The task settings also expose `Lock Threshold` (reticle score for treating a target as already locked), `Combat HUD Threshold` (score for recognizing the combat HUD), and `Lock Session Gap (s)` (how long without the HUD before a new fight gets another automatic lock click). The defaults are suitable for normal use.
- Immediately releases the left button and ends the current lock session when the game loses focus, the screen pauses, the task is turned off, or the executor is paused. It reassesses the next combat session after conditions are met again.
- When Auto Resolve or Auto Dodge needs the mouse or keyboard, Auto Battle releases the left button first. It resumes holding it afterward only if the skill bar is still visible.

### Auto Resolve

- Recognizes a visible resolve prompt and performs a right-click resolve at the prompt.
- Triggers only while the prompt is visible. Keep the game screen clear and uncovered, and do not rely on it when the game is paused or unresponsive.

### Auto Dodge

- After recognizing a dodge prompt, releases any held mouse button and presses the dodge key.
- The default dodge key is left `Shift`. If you rebind dodge in the game, select the same key under `Dodge Key` in the task settings, or dodges may not trigger.
- When Auto Battle is enabled at the same time, Auto Dodge checks whether the skill bar is still in a combat-ready state after a dodge before resuming the held left button.

!!! tip "Turn off what you do not use"
    All three combat assistance tasks are on by default. If you only want Daily Automation, Coffee Workshop, or Redvine Card Game, turn off the combat tasks you do not need on the Tasks page.

## Background trigger tasks

In addition to combat assistance, the following tasks check the screen repeatedly while enabled. They are on by default and can be turned off individually on the Tasks page.

Screen recognition in these tasks keeps the original templates and thresholds. A direct match is used unchanged when it succeeds. Only a failed direct match falls back to grayscale contour matching, which is more tolerant of darker, brighter, or slightly resized renders. The fallback does not edit template images or accept low-scoring results.

### Auto Login

When the login title screen is visible, clicks `CLICK TO START` at the bottom to enter the game. It only handles that start click and does not replace account login, CAPTCHA, server selection, or game updates.

### Auto Advance Story

By default, it automatically clicks the advance prompt at the lower right of story dialogue. When story subtitles are visible but no clickable advance prompt is found, it sends Space to advance the dialogue. If choices appear beside the subtitles, it leaves them for you and does not send Space.

- **Story skipping is off by default.** Only after you turn on "Skip Story" in the task settings does it click Skip buttons and the confirm button in the "Skip Story" dialog (risky wording such as reward, payment, or cost prevents confirmation).
- Character control and exploration screens do not trigger advancement. The task only acts while the game window is foreground; losing focus cancels the click.
- For unattended play, configure `Skip Story` (off), `Click Cooldown (s)` (1 second), and `Match Threshold` (0.8).

### Auto Collect Clues

Once you enter the clue collection screen, recognizes the clue icons currently visible and clicks them one by one.

- **The same clue can have several icon appearances.** For example, "Clue 1", "Clue 2", and "Clue 3" may be three styles for the same type of clue, not a fixed set of three targets. The task recognizes and handles these different appearances, and collects a clue only once when several appearance samples match the same position.
- **The number shown varies.** There may be 1–5 or more in a scene. The task processes as many as are visible and does not assume a fixed count.
- If an icon disappears after a click, it continues with the remaining visible clues. If the icon is still there, it retries after a short wait. It does not click outside the clue collection screen, look for clues that are not visible, or unlock clues for you.

## Defaults and things to know

| Task | Default behavior |
| --- | --- |
| City Estate Income | `Read Only (No Claim)` is on by default: it only previews and does not claim. Turn it off to click the claim button |
| Daily Automation | Uses its own settings and stays read-only by default. Once read-only is off, the `Claim Daily Rewards` master switch and the per-page `Claim Roam Rewards`, `Claim Pass Rewards`, and `Claim Stage Plan Rewards` switches select which free rewards on the pages above are claimed. Reports completion only if every enabled module succeeds |
| Redvine Card Game | `Claim Rewards` is off by default, so rewards are skipped and no 5 travel passes are spent. Each claim costs 5 passes when enabled |
| Coffee Workshop | Once started inside the service screen, it actually serves, settles, and claims rewards. It never buys or refills stamina |
| Auto Advance Story | Only advances dialogue by default; turn on `Skip Story` in the task settings to skip story |
| Auto Battle, Auto Resolve, Auto Dodge | On by default and send foreground keyboard/mouse input. Set up the matching in-game assistance options first |

See each task page for its detailed flow, stop conditions, and recovery steps.
