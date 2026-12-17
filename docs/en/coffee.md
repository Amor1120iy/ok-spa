# Coffee Workshop

Coffee Workshop (`AutoCoffeeTask`) automates coffee service: it reads customer orders, prepares drinks, handles heat or milk-foam minigames when required, and completes settlement and reward collection.

Enter the Coffee Workshop service screen manually before starting this task. It does not find the entrance from the main screen. Once enabled and running, it actually consumes in-game service opportunities and claims rewards, but it **never buys stamina or refills it with other resources**.

## Before running

- Coffee Workshop is unlocked and the game is on its service screen.
- The game is in Simplified Chinese, in the foreground, at 16:9 with a client resolution of at least 1280×720.
- Do not take over the mouse or keyboard during the run, and do not run another one-time task at the same time.
- Make sure you have enough stamina for the number of rounds you expect. Check your current state yourself if you only want to finish remaining attempts.

## Service modes

Choose a mode under `Mode` in the task configuration. The default is **Daily**.

| Mode | How it works | When it ends |
| --- | --- | --- |
| Daily | Serves customers through the daily flow, handles non-full-star daily stages, and plays minigames automatically | Ends normally when there are no more daily stages to run |
| Fast | Serves in quick rounds of 5 cups, settles and claims rewards, then starts another round | Cancels and stops when an insufficient-stamina prompt is detected |
| Peak | Repeats the complete peak-service flow: customers, preparation, minigames, settlement, and rewards | Cancels and stops when an insufficient-stamina prompt is detected |

In every mode, the task never clicks to buy or replenish stamina or exchange other resources for it. If a refill prompt appears, it cancels and stops rather than consuming resources to continue.

## What it handles automatically

- Recognizes the workshop menu, customer orders, drink recipes, service progress, settlement, and reward screens.
- Prepares and delivers drinks for orders, and plays heat, milk-foam, and similar minigames that need manual input.
- Claims available rewards at the end of a round and decides whether to continue according to the selected mode.
- Releases keys held during the task, such as a long-press on Space during a minigame, when execution is paused or stopped or the game loses focus.

## When the task stops

These conditions are not treated as normal completion. The task stops or waits for manual inspection:

- the game loses focus, is minimized, or the screen no longer shows that it is inside the workshop;
- you pause the executor or turn off the coffee task;
- stamina is insufficient or a refill prompt appears;
- the screen makes no progress for a long time, actions keep failing, or a key screen or order cannot be identified confidently;
- the task reaches its step or retry limit for preventing loops.

When stopping, the task normally keeps a screenshot or log so you can see where it stopped. Check the actual game state and restart from the matching screen rather than running it repeatedly without knowing why it stopped.

## Tips and limitations

- For your first run, enter the service screen and watch one round to confirm the task recognizes your UI and settings correctly.
- Changing game resolution, UI scale, or language may require recalibrating templates. Aspect ratios other than 16:9 are outside the supported scope.
- Current checks mainly use offline screenshots, OCR data, and simulated input; the full flow has not been tested over long live sessions in the current game version. Reward amounts, stamina costs, and event rules are governed by what the game actually shows.
