# Coffee Workshop

Coffee Workshop automates service at the café: it reads customer orders, prepares and delivers drinks, plays heat and milk-foam minigames when needed, and completes settlement and reward collection.

Enter the Coffee Workshop service screen manually before starting the task. It does not find the entrance from the main screen. Once started, it consumes actual service opportunities and claims rewards, but **never buys stamina or refills it**.

## Before starting

- Coffee Workshop is unlocked and the game is on its service screen.
- The game uses Simplified Chinese UI, a resolution of at least 1280×720, and a 16:9 picture in the foreground.
- You have enough stamina for the number of rounds you plan to run. If you only want to finish remaining attempts, check your current state first.
- Do not use the mouse or keyboard while the task runs, and do not run another one-time task at the same time.

## Service modes

Choose a mode under `Mode` in the task settings. The default is **Daily**.

| Mode | How it works | When it ends |
| --- | --- | --- |
| Daily | Serves customers through the daily flow, handles non-full-star daily stages, and plays minigames automatically | Ends normally when there are no more daily stages available |
| Fast | Serves in quick rounds of 5 cups, settles and claims rewards, then begins the next round | Cancels and exits when an insufficient-stamina prompt appears |
| Peak | Repeats the full peak-service flow: customers, preparation, minigames, settlement, and rewards | Cancels and exits when an insufficient-stamina prompt appears |

In every mode, the task never clicks to buy stamina, refill stamina, or exchange other resources for it. If a refill prompt appears, it cancels and stops instead of spending resources to continue.

## What it handles automatically

- Recognizes the Coffee Workshop menu, customer orders, drink recipes, service progress, settlement, and reward screens.
- Prepares and delivers drinks according to orders, including heat, milk-foam, and similar minigames that normally require manual input.
- Claims available rewards after a round and decides whether to continue based on the selected mode.
- Releases any keys held by the task, such as Space during a long-press minigame, when execution is paused or stopped or the game loses focus.

## When the task stops

The following are not treated as normal completion. The task stops or waits for manual review:

- the game loses the foreground, is minimized, or no longer shows the expected service screen;
- you pause the executor or turn off the Coffee Workshop task;
- stamina runs low or a refill prompt appears;
- the screen stops changing for a long time, actions keep failing, or a key screen or order cannot be recognized reliably;
- the task reaches its configured step or retry limit.

When it stops, the screen state is usually left in `screenshots/` or the log. Check where the game actually stopped and restart from the matching screen. Do not run it repeatedly without understanding why it stopped.

For your first run, keep the default Daily mode and watch one round to confirm recognition and your settings work. Changing resolution, UI scale, or game language may require recalibrating templates. Aspect ratios other than 16:9 are not supported.
