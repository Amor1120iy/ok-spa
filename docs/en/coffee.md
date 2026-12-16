# Coffee Workshop (AutoCoffeeTask)

`AutoCoffeeTask` is a one-time task that runs the Coffee Workshop shift in *Silver Palace*: it recognises the current screen, serves customers, prepares drinks, handles the mini-games and claims rewards. The task logic is ported from the MIT-licensed [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto); its recognition assets come from that project's `coffee/ui.npz`. The upstream licence is preserved in [`third_party/silverpalace-auto/LICENSE`](https://github.com/Gloaming02/silverpalace-auto/blob/main/LICENSE).

## Scope

- Supports only the **Simplified Chinese UI**, a **16:9 game client area**, and a game window in the foreground. Recognition and clicks use a 1920×1080 reference with proportional scaling for other 16:9 resolutions; 1924×1134 frames with a title bar are also accepted.
- Uses `Pynput` / `PyDirect` foreground input and occupies the real mouse and keyboard while running. Stop the task before using the computer for anything else.
- It does not launch the game, enter the workshop or handle the tutorial. Unlock Coffee Workshop in-game first.
- Coffee Workshop and Redvine Card Game are separate on-demand foreground tasks; do not start them at the same time.

## Settings

The UI label is translated as Coffee Workshop's **模式 / Mode**; the canonical key in the config file is `Mode`.

| `Mode` | UI label | Behaviour |
| --- | --- | --- |
| `Daily` | Daily | Completes each Daily shift that has not reached full stars; ends normally when none remain |
| `Fast` | Fast | Loops the Daily fast-clear flow: after 5 cups, exits operation, settles and claims rewards, until stamina runs out |
| `Peak` | Peak | Loops a complete Peak shift, handling the score screen and rewards, until stamina runs out |

`validate_config` rejects any other value before the task starts. In every mode the task **never buys or restores stamina**: when it detects an insufficient-stamina or replenishment prompt such as "空闲行程补充", it clicks Cancel, records the reason and stops. That result is reported as failure rather than silently continuing.

## Behaviour

1. Before every frame capture, click and key press it checks that the task has not stopped, the game is foreground and the executor is not paused. Losing focus, pausing, stopping or failing to capture aborts input.
2. The vision module uses bundled templates to recognise menus, the start button, customer orders, rewards and stamina prompts; colour thresholds track progress during the shift.
3. The engine advances orders, serving, settlement and the loop according to the recognised screen. When Space must be held for heat or foam control, a `finally` block releases it even if capture, a stop check or an input call raises.
4. A normal finish reports completion and returns success. Insufficient stamina, a screen unchanged for roughly 28 seconds, reaching the safety limit for operations, losing focus and similar stop conditions return failure, writing `Task Result` / `Coffee Reason` and the log. UIDs are redacted in logs.
5. On exit, a diagnostic screenshot of an unexpected screen is saved to `screenshots/` when possible; a failed save does not change the result.

## Code and assets

- `src/tasks/AutoCoffeeTask.py`: ok-script entry point, settings validation and result handling.
- `src/coffee/adapter.py`: foreground checks, capture scaling, input, timing and logging adapter.
- `src/coffee/engine.py`, `src/coffee/vision.py`: the upstream shift state machine and vision code ported for ok-script.
- `assets/coffee/ui.npz`: screen-location assets; `third_party/silverpalace-auto/LICENSE` preserves the upstream MIT licence.

## Tests and verification

- `tests/TestCoffeeFeature.py` covers menu recognition, Daily completion, the Fast loop, Peak, cancel-only insufficient stamina, timeouts, Space release and other engine paths with synthetic frames and a fake clock.
- `tests/TestCoffeeTask.py` covers registration, mode validation and translations, capture aspect handling, foreground checks, key/click arguments, UID redaction, exception results and i18n.

All of this is **offline unit testing**. The recognition assets come from upstream and are used in that project, but this repository has not yet run the task end-to-end on the live current game version or verified every resolution and dynamic screen. Keep the game foreground on first use and watch the log; stop the task if something looks wrong, then recalibrate templates or coordinates from a fresh capture.
