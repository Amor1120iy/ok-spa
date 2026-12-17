# Redvine Card Game

Redvine Card Game (`AutoCardGameTask`) reads the cards in your hand and the current state, then chooses plays, discards, and in-game shop transactions and handles settlement and character changes.

Enter the Redvine Card Game screen manually before starting. The task does not unlock the activity, purchase entry attempts, or find the entrance for you.

## Before running

- The game is in Simplified Chinese, in the foreground at 16:9, and already on the Redvine Card Game hand screen.
- The tutorial is complete, and your hand, target score, shop, and reward buttons display correctly.
- Do not take over input or run another one-time task during the run.
- Know the reward setting: `Claim Rewards` is **off by default**. A completed run then skips rewards and does **not spend 5 travel passes**. Only when you turn it on does each reward claim cost 5 travel passes.

## What the task does

1. **Reads your hand**: recognizes suit, rank, card count, and confidence for your own hand. If recognition is uncertain, it will not play a guess.
2. **Chooses an action**: scores the current position and selects a legal, higher-value play, or discards to draw replacements when needed.
3. **Checks the target**: verifies the target score and whether the round entered settlement after a play. It stops on unexplained screen changes.
4. **Retries and progresses**: after a lost round it retries up to a limit and switches characters or difficulty according to progress.
5. **Uses the in-game shop**: exchanges or refreshes cards with resources earned inside the game and checks the displayed price against the resource balance after purchase. It never tops up real-money currency or buys stamina.
6. **Avoids unsafe choices**: it never selects **Redvine's End**. If it meets an option it cannot continue safely, insufficient stamina, or a refill prompt, it cancels and stops.

The task operates the normal game interface only through foreground mouse and keyboard input. It does not read or modify game memory or account data.

## Settings

| Option | Default | Meaning |
| --- | --- | --- |
| `Claim Rewards` | Off | When off, skips the reward settlement and spends no travel passes. When on, each claim spends 5 passes and the task stops if passes or stamina run out |

Keep `Claim Rewards` off for your first run and watch whether the task reads the hand and finishes a round correctly. Confirm that you accept the travel-pass cost before enabling it.

## When the task stops

The task will not keep acting when it cannot proceed safely:

- the game loses focus, is minimized, stops updating frames, or is covered by another window;
- you pause execution, turn the task off, or reach the retry or step limit;
- key readings such as hand cards, target score, settlement, or shop price cannot be confirmed reliably;
- actions keep having no effect, the screen makes no progress for a long time, or character progress cannot be checked;
- rewards, stamina, or travel passes are insufficient, or a refill prompt appears;
- it encounters an unknown character, difficulty, or unexpected popup.

Diagnostic screenshots may be saved under `screenshots/` when a character finishes or the task stops. They can contain in-game names and card screens, so check for private content before sharing a screenshot.

## Pausing and Restarting

Progress is saved under `configs/cardgame/`, including the current match in `state.json` and character or difficulty progress in `character.json`. Normally you can pause and resume, and the app uses these files as the source of progress after a restart.

To start completely from scratch, stop the task and close ok-spa, then delete both `configs/cardgame/state.json` and `configs/cardgame/character.json`. Deleting only one may leave inconsistent progress.

## Tips and limitations

- Rewards are skipped and travel passes are preserved by default. Whether to claim is your choice.
- Automatic play is based only on visible cards and a scoring strategy. It is not a guaranteed-win strategy and may not finish every character.
- Current verification mainly uses offline screenshots, OCR data, strategy replays, and simulated input, not a complete live account run on the current game version. Game updates can change cards, UI, or strategy assumptions; check where the task stopped and review the logs.
