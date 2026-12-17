# Tasks at a Glance

ok-spa has two kinds of tasks. **One-time tasks** run once when you start them. **Background trigger tasks** stay enabled and repeatedly inspect the game screen while the executor is running.

All tasks support only Simplified Chinese game UI and are designed for a visible, foreground 16:9 window. Read [Settings and App Configuration](configuration.md) first, and make sure the game is not minimized or covered.

## One-time tasks

One-time tasks never start just because you opened the app. Start them from the task list. Daily Automation expects the game's main screen; the other tasks require you to enter their activity screen first.

| Task | Start from | What it does |
| --- | --- | --- |
| [Daily Automation](daily.md) (`AutoDailyTask`) | Game main screen | Runs the daily modules that are integrated; currently only ordinary City Estate income |
| [City Estate Income](estate.md) (`AutoEstateTask`) | Game main screen | Reads the forecast, balance, and cooldown of ordinary income. Previews by default and can be configured to claim |
| [Coffee Workshop](coffee.md) (`AutoCoffeeTask`) | Inside the workshop service screen | Runs service, minigames, settlement, and rewards in Daily, Fast, or Peak mode |
| [Redvine Card Game](cardgame.md) (`AutoCardGameTask`) | Inside the Redvine Card Game screen | Reads your hand and automatically plays, discards, trades in the in-game shop, and settles |

## Combat Assistance

Three independent trigger tasks provide help in combat: **Auto Battle** (`AutoBattleTask`), **Auto Resolve** (`AutoResolveTask`), and **Auto Dodge** (`AutoDodgeTask`). They share screen recognition and act only when the matching combat screen or prompt is visible in the foreground.

Enable **Simplified Combat** and **Offensive Assist** in the game first. ok-spa is not a full combat AI: it does not move, pathfind, aim, or cast active skills. Without the in-game simplified combat UI, Auto Battle sends no combo input.

### Auto Battle

- When the simplified combat skill bar is recognized, holds the left mouse button for basic attacks.
- Does not move the character, turn the camera, or choose targets. Position the character near the fight yourself first.
- Releases the left button immediately when the game loses focus, the screen pauses, the skill bar disappears, the task is turned off, or the executor is paused. Resumes when the conditions are valid again.
- When Auto Resolve or Auto Dodge needs to click or press a dodge key, it first releases the left button and resumes holding it only if the skill bar is still visible afterward.

### Auto Resolve

- Recognizes a visible resolve prompt and moves the pointer to perform a right-click resolve.
- Triggers only while the prompt is visible and the cooldown has elapsed. The default match threshold is 0.60 and the click cooldown is 0.8 seconds. The default search area covers the usual 16:9 combat layout.
- No additional user-facing foreground option is needed for normal use. Do not rely on it while the game is covered.

### Auto Dodge

- Recognizes a dodge prompt, releases any held mouse button, and presses the in-game dodge key.
- The default dodge key is left `Shift`, held for 0.05 seconds. The default match threshold is 0.60 and the cooldown is 0.8 seconds.
- If you rebind dodge in the game, update `Dodge Key` in the task configuration to the same key, or dodges may not trigger.
- When Auto Battle is enabled too, the task confirms that the skill bar is still in a combat state after a dodge before resuming the held left button.

!!! tip "Turn off what you do not use"
    All three combat assistance tasks are enabled by default on the Tasks page. If you only want Daily, Coffee, or Card Game automation, turn off the combat tasks you do not need.

## Background trigger tasks

Besides combat assistance, three utility trigger tasks inspect the screen at a fixed interval. They are also enabled by default.

### Auto Login (`AutoLoginTask`)

- When the login title screen is visible, clicks `CLICK TO START` at the bottom to enter the game.
- Handles only that start click. It does not fill in accounts, solve CAPTCHAs, choose a server, or install game updates.
- Default template threshold is 0.8 and trigger cooldown is 10 seconds. Useful for getting past the title screen after launching the game.

### Auto Skip Story (`AutoSkipStoryTask`)

- Recognizes the skip button, clicks it, and confirms when the "Skip Story" dialog appears.
- Default template threshold is 0.8 and trigger cooldown is 1 second.
- Enabling this skips story scenes as they appear, including dialogue you might want to read for the first time. Turn it off while reading story content.

### Auto Collect Clues (`AutoCollectCluesTask`)

- Works only inside the clue collection screen. It recognizes clue icons currently visible and clicks them one by one to collect.
- One clue can have several icon appearances. These are all treated as clue icons and handled as they appear. The task does not assume a fixed number of clues in the scene.
- When a click makes an icon disappear, it continues with the remaining visible clues. If an icon is still visible, it waits for the cooldown and retries. It does not click outside the clue collection screen, find hidden clues, or unlock clues that have not appeared yet.
- Default template threshold is 0.8, trigger cooldown is 1 second, and the game must be focused before each action.

## Defaults and risks at a glance

| Task | What the default setting does |
| --- | --- |
| City Estate Income | `Read Only (No Claim)` is on by default. It previews without claiming; turn it off to click the claim button |
| Daily Automation | Uses its read-only estate setting by default, so it does not claim. It reports completion only after the estate module fully succeeds |
| Redvine Card Game | `Claim Rewards` is off by default, so rewards are skipped and no travel passes are consumed. Each claim consumes 5 passes when enabled |
| Coffee Workshop | Once enabled and started inside the workshop, it actually serves customers, settles, and claims rewards. It never buys or refills stamina |

See each task page for stopping conditions, how to check results, and how to recover.
