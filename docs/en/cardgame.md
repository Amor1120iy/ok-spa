# Redvine Card Game (AutoCardGameTask)

`AutoCardGameTask` is a one-time task that progresses the Redvine Card Game campaign in *Silver Palace*: it reads its own hand, chooses cards to play or discard, handles the shop, retries after defeats and advances characters and difficulties until everything is cleared. The task logic, strategy and card-glyph templates are ported from the MIT-licensed [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto); the upstream licence is preserved in [`third_party/silverpalace-auto/LICENSE`](https://github.com/Gloaming02/silverpalace-auto/blob/main/LICENSE).

## Scope

- Supports only the **Simplified Chinese UI**, a **16:9 game client area**, and a game window in the foreground. Recognition and clicks use a 1920×1080 reference with proportional scaling for other 16:9 resolutions; 1924×1134 frames with a title bar are also accepted.
- Reads only your own hand, not the opponent's cards, and does not modify game data. It occupies the real mouse through ok-script foreground input.
- Enter the card-game screen and finish any required tutorial manually first. The task does not find the mode entry by itself and must not run alongside Coffee Workshop or another foreground task.
- When the UI, font or button positions change, the card templates and coordinates may need recalibration.

## Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `Claim Rewards` | `False` | After a win, click **Settle → Continue → Claim rewards** instead of **Skip**. Each claim costs 5 stamina, so this is **off by default**: rewards are skipped and no stamina is spent. Only booleans are accepted. |

Safety rules:

- Whether `Claim Rewards` is on or off, any insufficient-stamina, replenishment or buy-resource prompt is **cancelled only**, and the task stops. It never tops up stamina or purchases anything.
- Turning `Claim Rewards` on does not create stamina: if enough stamina cannot be read before claiming, or a replenishment prompt appears, the task cancels and stops.
- It **never selects "红藤尽头" (Redvine's End)**: although that button ends the current challenge, upstream found that it can lose rewards or harm later progress, so the task only recognises and avoids it.
- In-run shop purchases use in-game resources to change or refresh cards; they are kept distinct from external prompts that ask for stamina replenishment or purchases.
- A hand needs at least 5 cards that agree with the `n/12` counter above the table, with per-card rank confidence ≥ 0.8 and suit confidence ≥ 0.6. After 8 consecutive confirmation failures the task stops instead of continuing to select or play.
- The strategy's action is validated again before any click: only a legal play or discard is accepted, indices must be unique and in range, and a discard needs at least one discard charge. A malformed action stops the task without a click. The hand is also re-read before selection; a changed card, a newly raised/selected card or insufficient confidence aborts it.

## Behaviour

1. It checks that the task has not stopped and that the game is foreground before and after every capture, click and OCR call. Pause, focus loss, unavailable frames or a non-16:9 capture produce no input. Brief focus loss retries until the game returns; repeated failure passes the limit and stops the task.
2. `src/cardgame/recog.py` reads suits and ranks from a 1080×1920 portrait frame using the 19 card-glyph templates in `assets/cardgame/templates/`. It covers 8-, 9- and 10-card hands, carried-over ten-card hands and raised cards, recording hand positions and raised/selected state; `runner.py` also reads the hand counter and checks recognition confidence. Adapter code cleans OCR text and filters account UIDs from the corner; logs redact UIDs.
3. `strategy.py`, `advise.py`, `score.py` and `market.py` score plays from hand, target score, discards and shop state; `runner.py` advances plays, discards, shop trades and challenge flow by clicking and confirming OCR state. Every play/discard decision is checked for a valid action and indices before selecting, then the hand is confirmed again so a change during deliberation cannot lead to a stale click.
4. Each round re-confirms the screen and target score. The first target read is repeated once; if the readings disagree, the score is below 100, it changes unexpectedly from the previous round or it disagrees with the full-page OCR, three more independent frames are read and the majority decides. A rise of more than 8× the previous target also requires matching full-page OCR text, while a real decrease must survive independent re-reading. Targets are never synthesised. Defeats retry within a limit; a win leads to settlement and the next character or difficulty. Repeated failures or exceptions, long stalls, or repeatedly switching characters without progress stop the task with a reason instead of spinning forever.
5. Progress is saved atomically to `configs/cardgame/state.json` and `configs/cardgame/character.json` (both git-ignored). A later run resumes it; to start over, stop the task and delete both files. Diagnostic screenshots are saved only after a successful character switch/completion, and a failed save does not stop the run.
6. Shop prices use only a tight crop of the digits next to the Buy button, converted to grayscale with autocontrast and enlarged 5× before a single OCR call. Only one integer from 1 to 18 is accepted; there is no looser whole-line fallback. The result is cross-checked with the shop page's displayed price: if both readings exist and disagree, or the price on the confirmation page changes, that item is skipped. After clicking Buy, the task waits for the balance animation and reads it up to 6 times over about 4.5 seconds; a purchase and any upgrade are recorded only when the exact `old balance − price` is read. If the balance stays unreadable or wrong, the task does not infer payment from an offer disappearing and records no purchase.

## Code and assets

- `src/tasks/AutoCardGameTask.py`: ok-script entry point, reward switch and result handling.
- `src/cardgame/adapter.py`: foreground checks, scaling, OCR conversion, input and state-directory adapter.
- `src/cardgame/runner.py`: campaign state machine and flow control, including the hand counter, confidence, action validation, displayed-price cross-checks and settled-balance waiting; `target_guard.py` implements independent target-score confirmation, while `recog.py`, `strategy.py`, `advise.py`, `score.py` and `market.py` provide recognition and decisions.
- `assets/cardgame/templates/`: upstream card-glyph templates; `third_party/silverpalace-auto/LICENSE` preserves the upstream MIT licence.

## Tests and verification

- `tests/TestCardRecog.py` and `tests/TestCardStrategy.py` cover suit/rank recognition for templates and synthetic cards (including 8/9/10-card layouts, carried-over ten-card hands and raised state), and scoring decisions for different strategies and targets.
- `tests/TestCardGameRunner.py` uses fake sessions/frames to cover menu and shop recognition, play/discard, hand-counter/confidence checks, strategy action validation, target-score re-reading, price cross-checks and balance-animation waiting, the reward switch, cancel-only stamina prompts, avoiding Redvine's End, stop conditions for failures/exceptions/stalls, character switching and progress persistence.
- `tests/TestCardTargetGuard.py` covers the normal target re-read, majority recovery from a bad reading, a real decrease, rejection without a majority, and the full-page evidence required for a jump above 8× the previous target.
- `tests/TestCardGameTask.py` covers registration, opt-in rewards off by default, config validation, foreground checks and scaling, OCR cleanup, click delays, UID redaction, exception handling and i18n.

All of this is **offline unit testing**, not a live clear on the current game version. Dynamic screens, every card combination, and character/difficulty progression may still expose UI differences the upstream script did not cover. Watch the first run and keep `Claim Rewards` off while trying it.
