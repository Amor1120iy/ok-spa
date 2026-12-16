# Task Development

The repo currently contains ten business tasks: the one-time `AutoEstateTask` (City Estate income), `AutoCoffeeTask` (Coffee Workshop) and `AutoCardGameTask` (Redvine Card Game), plus seven trigger tasks, `AutoLoginTask` (Auto Login), `AutoSkipStoryTask` (Auto Skip Story), `AutoCollectCluesTask` (Auto Collect Clues), `AutoBattleTask` (Auto Battle), `AutoResolveTask` (Auto Resolve), `AutoDodgeTask` (Auto Dodge) and `AudioWarningTask` (Audio Warning).

## City Estate income (`AutoEstateTask`)

A one-time task: from the main screen it goes through **City Trends → Estate** into City Estate, reads ordinary income once, defaults to a read-only preview, claims only after read-only is explicitly disabled, verifies the receipt and returns to the main screen with Esc. Recognition and clicks are calibrated on a 1920×1080 16:9 reference (scaled proportionally); non-16:9 capture or a non-Simplified-Chinese UI stops before input. Before claiming it writes the `configs/estate-guard.json` guard; without a confirmed receipt the next run refuses all input until the file is deleted after a manual balance check. Full settings, outcomes, and safety notes: [City Estate Income](estate.md).

Tests: `tests/TestEstate.py` (state machine and receipt checks), `tests/TestEstateGuard.py` (guard persistence and fail-closed), `tests/TestEstateReader.py` (aspect, number uniqueness, rearranging milestone frame), `tests/TestAutoEstateTask.py` (task-level protection and validation).

## Coffee Workshop (`AutoCoffeeTask`)

A one-time foreground task ported from upstream [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto), including screen recognition, the shift state machine and mini-game control. After entering the workshop in-game, it serves customers, prepares drinks, settles and claims rewards. `Mode` supports `Daily` (unstarred Daily shifts one by one), `Fast` (exit and settle after 5 cups, looping until stamina runs out) and `Peak` (loop full Peak shifts). It supports only the Simplified Chinese UI and 16:9 and stops input on focus loss, pause or capture failure. In every mode it never buys or restores stamina: such a prompt is cancelled only and the task stops. Held Space is released in `finally`. Settings, behaviour, code layout and offline tests: [Coffee Workshop](coffee.md).

Tests: `tests/TestCoffeeFeature.py` (recognition, state machine, the three modes, timeouts and key release) and `tests/TestCoffeeTask.py` (registration, settings, adapter guards, logging and text).

## Redvine Card Game (`AutoCardGameTask`)

A one-time foreground task ported from upstream card recognition, scoring strategy, shop decisions and campaign state machine. It reads its own suits and ranks from a 1080×1920 portrait frame, chooses plays, discards and in-run trades for the target score, retries defeats and advances characters and difficulties. `Claim Rewards` defaults to `False` (skip rewards); when enabled, each claim spends 5 stamina. An insufficient-stamina or replenishment prompt is cancelled only and the task stops; it never selects Redvine's End. Progress is written atomically to `configs/cardgame/state.json` and `character.json`; delete both files to start over. Settings, behaviour, code layout and offline tests: [Redvine Card Game](cardgame.md).

Tests: `tests/TestCardRecog.py` and `tests/TestCardStrategy.py` (recognition and decisions), `tests/TestCardGameRunner.py` (campaign state machine and safety boundaries), and `tests/TestCardGameTask.py` (registration, settings, adapter, OCR cleanup, redaction and text).

## Auto Login (AutoLoginTask, trigger task)

`src/tasks/AutoLoginTask.py` subclasses `TriggerTask`; after game launch it polls the frame continuously, uses template matching to detect the login screen title, and clicks the "CLICK TO START" prompt at the bottom of the screen to enter the game when the game window is foreground and the cooldown has elapsed. The template is annotated and exported from the real login screenshot in `ok_templates/` to `assets/templates/login_title_1920x1080_735_428.png` (1920×1080 reference, box `735,428,422,137`) and loaded through `template_matching.template_folder = assets/templates` in `src/config.py`. It sets no `trigger_branch`, so it appears at the top level of the Triggers list.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled (on by default) |
| `Match Threshold` | `0.8` | Minimum template-matching confidence (0-1) to accept the login screen |
| `Click Cooldown (s)` | `10` | Minimum seconds between two automatic login clicks, 0-60 |

Validation: `Match Threshold` is a 0-1 number and `Click Cooldown (s)` is a 0-60 number; booleans and strings are rejected.

### Behavior

1. The framework schedules `run()` every `trigger_interval = 1.0` seconds.
2. Returns `False` while fewer than `Click Cooldown (s)` seconds have passed since the last click, or when the game window is not foreground.
3. Calls `self.find_one("login_title", threshold=...)` against `assets/templates`; returns `False` when nothing matches.
4. After a hit it confirms the foreground again (losing focus during matching discards the result without starting the cooldown), calls `self.click_relative(0.5, 0.705, after_sleep=0.1)` on the bottom "CLICK TO START" prompt (`LOGIN_CLICK_POINT`, taken from the centre of the login screenshot OCR box `742,744,1172,778`), records `Last Match`, logs a notification (`notify=True`) and returns `True`.
5. If the login screen stays visible past the cooldown it clicks again; consecutive clicks are always at least the cooldown apart.

The template is currently exported from the 1920×1080 login screenshot only; matching under a simple 16:9 to 16:10 stretch has not been verified, so recalibrate and re-export the template from a real login screen after changing resolution.

### Tests

`tests/TestAutoLoginTask.py` (plain `unittest`, no real game needed) checks:

- registration as a default-enabled top-level `TriggerTask`, with the `template_matching` config present;
- the Chinese `ok.mo` translates the task name, description, and setting help texts;
- default config and validation;
- a template hit clicks once and enters the cooldown; no match or non-foreground does not click; losing focus during matching does not click;
- a real `FeatureSet` loads `assets/templates` and matches `login_title` in `tests/images/login_screen.png` (a copy of `ok_templates/0.png`) with 0.99+ confidence.

## Auto Skip Story (AutoSkipStoryTask, trigger task)

`src/tasks/AutoSkipStoryTask.py` subclasses `GameTriggerTask` and is a default-enabled top-level trigger task (it sets no `trigger_branch`). It polls the frame continuously, uses template matching to detect the story's top-right Skip button, and clicks the button centre to skip the story when the game window is foreground and the cooldown has elapsed. Templates are banked by aspect ratio: 16:9 uses `skip_button_16x9_2304x1296_2164_64.png`, exported from the real 2304×1296 `ok_templates/11.png` annotation at `2164,64,87,61`; the historical 16:10 `skip_button` (`2158,56,102,84` from `ok_templates/5.png`, 2304×1440) remains available. Both load through `template_matching.template_folder = assets/templates`; the matching bank for the current aspect ratio is preferred, with the other bank checked as a compatibility fallback. Each carries its annotated location, so the framework searches only a small area around it rather than the whole frame unconstrained.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled (on by default) |
| `Match Threshold` | `0.8` | Minimum template-matching confidence (0-1) to accept the story Skip button |
| `Click Cooldown (s)` | `1.0` | Minimum seconds between two automatic story Skip clicks, 0-60 |

Validation: `Match Threshold` is a 0-1 number and `Click Cooldown (s)` is a 0-60 number; booleans and strings are rejected.

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.5` seconds.
2. Returns `False` while fewer than `Click Cooldown (s)` seconds have passed since the last click, or when the game window is not foreground.
3. Searches each template in the bank selected for the current frame aspect ratio and keeps the higher-confidence hit; if that bank misses, it checks the compatibility bank. It returns `False` when neither bank matches.
4. After a hit it confirms the foreground again (losing focus during matching discards the result without starting the cooldown), calls `self.click_box(box, after_sleep=0.1)` to click the button centre, records `Last Match` and the click cooldown, logs a notification and returns `True`.
5. If the Skip button stays visible past the cooldown it clicks again; consecutive clicks are always at least the cooldown apart.

The real 16:9 capture has smaller, more compact keycap icons in the prompt band. Native 1920×1080 and 1280×720 offline tests both hit the new bank; these are not stretched 16:10 samples. The historical 16:10 template and its tests remain for compatibility with old frames only.

### Tests

`tests/TestAutoSkipStoryTask.py` (plain `unittest`, no real game needed) checks:

- registration as a default-enabled top-level `TriggerTask`, with the `template_matching` config present;
- the Chinese `ok.mo` translates the task name, description and setting help texts;
- default config and threshold/cooldown validation;
- a template hit clicks the button once and enters the cooldown; no match or non-foreground does not click; losing focus during matching neither clicks nor starts the cooldown;
- a real `FeatureSet` loads `assets/templates`: the native 16:9 capture hits `skip_button_16x9` at both 1080p and 720p, the old `ok_templates/5.png` still hits the historical `skip_button`, and the task chooses the higher-confidence result without treating the wrong-aspect bank as a hit.

## Auto Collect Clues (AutoCollectCluesTask, trigger task)

`src/tasks/AutoCollectCluesTask.py` subclasses `ForegroundGuard, GameTriggerTask` and is a default-enabled top-level trigger task (it sets no `trigger_branch`). It works only inside the clue-collection screen: every poll first matches a separate interface marker, and only after that marker hits does it search the whole same frame for every visible clue. `线索`, `线索1` and `线索2` are three appearance samples of the same kind of clue icon, not a fixed set of exactly three: a screen may show 1, 3, 5 or another number, and the task imposes no cap on visible clues. The three samples and the interface marker come from the manual annotations in `ok_templates/6.png`. The official `generate_templates` exported them from `ok_templates/coco_annotations.json` to a temporary directory, and only the four required PNGs were installed into `assets/templates/`:

| Purpose | Feature name | Source annotation box (2304×1440) | Exported file |
| --- | --- | --- | --- |
| Identify the screen | `线索收集界面` | `1742,172,218,66` | `assets/templates/线索收集界面_2304x1440_1742_172.png` |
| Clue appearance sample 1 | `线索` | `668,1012,108,94` | `assets/templates/线索_2304x1440_668_1012.png` |
| Clue appearance sample 2 | `线索1` | `1068,1138,134,98` | `assets/templates/线索1_2304x1440_1068_1138.png` |
| Clue appearance sample 3 | `线索2` | `1188,390,116,80` | `assets/templates/线索2_2304x1440_1188_390.png` |

All four are untouched crops of the annotated screenshot; the existing `login_title` and `skip_button` templates in `assets/templates/` are left unchanged. Templates are loaded through `template_matching.template_folder = assets/templates`, and the interface marker and clue icons share the same threshold.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled (on by default) |
| `Match Threshold` | `0.8` | Minimum template-matching confidence (0-1) to accept the clue-collection screen and clue markers |
| `Click Cooldown (s)` | `1.0` | Minimum seconds between two automatic clue clicks, 0-60 |

Validation: `Match Threshold` is a 0-1 number and `Click Cooldown (s)` is a 0-60 number; booleans and strings are rejected.

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.5` seconds. The task returns `False` without recognition while fewer than `Click Cooldown (s)` seconds have passed since the last successful click, when the task is disabled, or when the game window is not foreground.
2. It takes one frame from the executor and first searches the whole frame for the `线索收集界面` marker (`find_one(..., x=0, y=0, to_x=1, to_y=1)`). Without a hit the current screen is not the clue-collection screen (or its marker is obscured), so it clears the click memory and returns `False` immediately, never searching for or clicking clues. A clue icon appearing on any other screen does not count.
3. Only after the interface marker hits does it search the whole frame for **all** matches of each sample `线索`, `线索1` and `线索2` (`find_feature(..., x=0, y=0, to_x=1, to_y=1, limit=0)`), with no per-frame count limit. Different samples may hit the same real icon, so candidates are sorted by confidence and duplicates with highly overlapping boxes (IoU ≥ 0.3) or a normalized centre distance ≤ 0.025 are merged. Clues at different positions are kept separately even when they came from the same sample. With no visible clue it returns `False`, clicks nothing and clears the memory of the previous batch.
4. After each click it records the clue's normalized centre and time in `_recent_clicks`. Later polls skip positions clicked recently, so even an icon that is still fading out does not stop the task from choosing other unhandled visible clues. Entries live for 5 seconds; if an icon never disappears it may be retried after that timeout, so one ineffective click cannot block it forever. Leaving the screen, or finding no clues while it is open, clears the memory so a new clue at the same position can be clicked on the next visit.
5. From the clickable unique clues it chooses the first in sort order (higher confidence, then higher on screen, then further left), then confirms the game is still foreground. If focus was lost during matching it discards the result: no click, no cooldown and no click record.
6. It calls `self.click_box(box, after_sleep=0.1)` to click that icon's centre, records `Last Match` as the confidence, logs a notification (`notify=True`) and returns `True`. Consecutive successful clicks are at least `Click Cooldown (s)` apart; no detection or repeated clicking occurs inside the cooldown.

The templates are exported at 2304×1440. In offline validation all four features self-matched the annotated original at confidence 1.0; all four still hit the same frame downscaled to 1280×800 (about 0.93–0.98), while the six non-clue-collection screenshots `ok_templates/0.png` through `5.png` produced no hit for any of the four templates at threshold 0.8. Full-frame search on the original at the default threshold 0.8 produced 5 raw hits across the three samples (3 self-matches plus 2 cross-sample hits), which deduplicate to 3 unique clues; threshold 0.65 produced 9 raw hits that still deduplicate to 3. At 1280×800 there were 6 raw hits at threshold 0.8 or 10 at threshold 0.65, again deduplicating to 3. Real icon crops were also pasted onto a negative background to build offline frames with 1 and 5 visible clues; the real `FeatureSet` plus deduplication returned 1 and 5 respectively. This is offline validation on the annotated screenshot and synthetic frames, not a live in-game click test; if the game updates its UI, icons or resolution, re-annotate and re-export the templates.

### Tests

`tests/TestAutoCollectCluesTask.py` (plain `unittest`, no real game needed) checks:

- registration as a default-enabled top-level `TriggerTask`, with the `template_matching` config present;
- the Chinese `ok.mo` translates the task name, description and setting help texts;
- default config and threshold/cooldown validation;
- no interface marker means no clue search and no click; an interface marker with no visible clue does not click; with only 1 clue it is clicked once, the cooldown prevents re-detection, a lingering icon is skipped while recent, and it becomes clickable again only after the retry timeout;
- with 5 visible clues on one frame all five are clicked one by one exactly once, even if none of the icons disappears and the first one is never clicked repeatedly; leaving the screen clears the memory, so a new clue at the same position can be clicked again on return;
- 9 duplicate hits from the three samples for 3 icons merge into 3 unique clues; no detection without foreground or frame; losing focus during matching neither clicks nor starts the cooldown nor records a click;
- a real `FeatureSet` loads `assets/templates`, matches all four templates in `ok_templates/6.png` with 0.99+ confidence, still matches all four after downscaling to 1280×800, and yields 3 unique clues after full-frame deduplication at both resolutions and thresholds 0.8 and 0.65; synthetic frames with 1 and 5 real icon samples produce the correct counts, and all four templates are rejected on `ok_templates/0.png` through `5.png`.

## Auto Resolve (AutoResolveTask, trigger task)

`src/tasks/AutoResolveTask.py` subclasses `TriggerTask`. It is enabled by default under Combat Assist and right-clicks when the right-button + "化解" icon prompt appears in the lower-middle part of the screen. The keycap icon itself is recognised by shape; OCR text matching is no longer used. The default search band covers only positions where combat prompts occur, excluding upper menus and the emblem on the exit-training confirmation dialog. Real 16:9 prompt keycaps are smaller, so the task selects the template bank for the frame's aspect ratio while retaining the historical 16:10 bank.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled |
| `Left` / `Top` | `0.42` / `0.62` | Relative top-left corner of the prompt-icon search region |
| `Right` / `Bottom` | `0.58` / `0.76` | Relative bottom-right corner of the prompt-icon search region |
| `Match Threshold` | `0.60` | Minimum icon match score (0.30-0.99) |
| `Click Cooldown (s)` | `0.8` | Minimum seconds between automatic right-clicks, 0-10 |

Validation: the region must be 0-1 numbers with `Left < Right` and `Top < Bottom`; `Match Threshold` is 0.3-0.99; `Click Cooldown (s)` is 0-10; booleans are rejected for numeric settings.

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.12` seconds.
2. Returns `False` while cooling down or when the game window is not foreground.
3. Calls `find_resolve_prompt(frame, threshold=..., region=...)`. It clips the prompt band, scales it to the chosen bank's reference size, converts to grayscale and applies a Gaussian high-pass for local contrast before running `TM_CCOEFF_NORMED` against the right-button + "化解" template; scores map back to the original frame. Each aspect ratio tests only its own bank. The real 16:9 bank has smaller keycaps and its own feature-band width/high-pass radius; the historical 16:10 bank keeps the old parameters. No match returns `False`; the constant HUD legend is excluded.
4. On a match it rechecks focus and enters `combat_input.prompt_response()`: if Auto Battle is holding left, the button is released first; then `right_click(x, y, after_sleep=0.05)` is sent at the icon centre in normalised coordinates. The cooldown, `Last Prompt` and notification log are recorded, and `run()` returns `True`. Whether the action succeeds or raises, the coordinator resumes the held left attack afterwards.

The 16:9 templates are annotated real captures `ok_templates/7/10/11/12.png`, saved as `assets/battle/resolve_*_2304x1296.png`; the historical 16:10 template remains `assets/battle/resolve_prompt_2304x1440.png`. Both ship with the app, and `Pynput`/`PyDirect` remain real foreground input.

### Tests

- Registered as an enabled `TriggerTask` with `trigger_interval > 0`, expected defaults and full region/threshold/cooldown validation, including rejecting booleans;
- Native 16:9 `ok_templates/7.png` matches the right-button icon and returns coordinates scaled to the source, including at 720p; its prompt keycap is much smaller than the old 16:10 shape. `11/12.png` hit both the locked reticle and resolve, while `13/14.png` and the main screen produce neither a lock nor a prompt; resolve and dodge samples do not cross-trigger;
- Locked/pending, login/main and old OCR frames produce no match; downscaling to 1280×800, JPEG quality 70 and darkening to 0.65 still match;
- A hit right-clicks once; non-foreground and cooldown suppress input; with Auto Battle the events are ordered "release left → right-click counter → hold left again", and the hold is restored even if the action raises.

## Auto Dodge (AutoDodgeTask, trigger task)

`src/tasks/AutoDodgeTask.py` subclasses `TriggerTask`. It is enabled by default under Combat Assist and presses the dodge key when the Shift keycap + "闪避" icon prompt appears in the lower-middle part of the screen. Like Auto Resolve it recognises only the icon shape and selects the real-capture template bank for the frame's aspect ratio; its default search band excludes upper menus and the exit-training confirmation dialog.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled |
| `Dodge Key` | `"shift"` | Key pressed on a hit; a single character or a supported key name |
| `Key Hold (s)` | `0.05` | Key hold duration in seconds (0-1) |
| `Left` / `Top` | `0.42` / `0.62` | Relative top-left corner of the prompt-icon search region |
| `Right` / `Bottom` | `0.58` / `0.76` | Relative bottom-right corner of the prompt-icon search region |
| `Match Threshold` | `0.60` | Minimum icon match score (0.30-0.99) |
| `Press Cooldown (s)` | `0.8` | Minimum seconds between automatic key presses, 0-10 |

Validation: the same region, threshold, cooldown and key-hold ranges apply; `Dodge Key` must be a non-empty single character or a supported ok-script named key; booleans are rejected for numeric settings.

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.12` seconds; cooldown or non-foreground returns `False`.
2. `find_dodge_prompt(frame, threshold=..., region=...)` selects features from the real 16:9 small-keycap bank or the historical 16:10 bank for the frame's aspect ratio, then runs high-pass template matching to recognise the Shift keycap + "闪避" icon; no match returns `False`.
3. On a match it rechecks focus and, inside `combat_input.prompt_response()`, calls `send_key(Dodge Key, down_time=Key Hold, after_sleep=0.05)`. The cooldown, `Last Prompt` and notification log are recorded and `run()` returns `True`. A held Auto Battle left attack is released first and resumed after the action, including when it raises.

### Tests

- Registered as an enabled `TriggerTask` sharing `Combat Assist` with Auto Resolve and Auto Battle; defaults and all validations covered;
- Native 16:9 `ok_templates/8/9.png` hit the dodge icon and return correct coordinates, including at 720p, without cross-triggering the right-button icon. Negative frames such as `13/14.png` produce neither a lock nor a skill prompt, and the historical 16:10 tests still pass;
- A hit sends `send_key("shift", down_time=0.05, after_sleep=0.05)` once; non-foreground/cooldown skip input; with Auto Battle the events are "release left → dodge key → hold left again".

## Auto Battle (AutoBattleTask, trigger task)

`src/tasks/AutoBattleTask.py` relies on the in-game **simplified combat** to chain combos. It performs **no path-following and presses no movement keys**. The locked-target state controls whether the left button is held: with **Auto Lock** off by default, the task only holds left and fights after you lock an enemy manually (the locked reticle appears). With Auto Lock on, it first recognises a lockable target and presses the lock button, then holds left and fights once the locked reticle is confirmed. **Holding and automatic locking also require the simplified-combat HUD to be visible**: the fixed right-hand legend is mandatory (16:9 additionally requires the static left part of the bottom player status strip), so reticle-like bright objects in exploration, story, login or menu screens cannot trigger an attack. It is enabled by default under Combat Assist with `trigger_interval = 0.12` seconds. In the real 16:9 captures the locked reticle is no longer a solid white prompt but isolated short white bars on either side, and the target dot is smaller too. The task chooses a real-capture template bank by aspect ratio while retaining the old 16:10 forms for compatibility.

### Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Enable Auto Battle |
| `Auto Lock` | `False` | Auto-lock switch. Off: hold left and attack only after you lock a target manually; on: press the lock button once for a detected lockable target, then attack only after the lock is confirmed |
| `Lock Button` | `middle` | Mouse button clicked once when the pending-target dot appears (`left`/`middle`/`right`) |
| `Lock Threshold` | `0.72` | Bright white-bar shape score for the confirmed locked reticle (0.30-0.99); it must also pass grayscale high-pass contour confirmation and the combat-HUD gate before holding left |
| `Pending Threshold` | `0.60` | Shape score for the small neutral bright dot on an enemy (0.30-0.99); checked only with Auto Lock on |
| `Lock Cooldown (s)` | `2.0` | Minimum seconds between lock-key presses while the pending dot stays visible (0-60) |
| `Lock Loss Grace (s)` | `1.5` | Seconds to keep an existing left-button hold when the reticle briefly drops out while the combat HUD remains visible (0-10); refreshed when the reticle returns or after a prompt re-hold. Losing the HUD releases immediately without grace |

The old `Move Up/Down/Left/Right Key` and `Aim Dead Zone` settings were removed; no WASD input and no steering toward the reticle is performed.

### Behavior

1. Every tick first checks foreground and whether a response is active. On focus loss, pause or during a dodge/resolve action it releases the left button and returns `False`. With no analysable frame it also releases any stale hold and enters `Waiting for Lock`; it never presses left blindly.
2. With a frame, `find_combat_hud` first checks the simplified-combat HUD. The frame is normalised to 2304 pixels wide, converted to grayscale and high-pass filtered with a Gaussian (σ=2.0); normalised correlation is evaluated in a ±12-pixel window at each fixed anchor, and every anchor score must reach 0.65. On 16:9 both `legend` (the right-hand combat legend) and `status` (the static left part of the bottom player status strip) are mandatory; legacy 16:10 only requires its three-row right-hand legend. If the HUD is absent, the task immediately releases any hold, reports `Waiting for Combat HUD` and returns `False`: reticle/pending detection and the automatic lock key are skipped, and the grace window cannot override this decision. Only with the HUD present does `find_locked_marker` analyse the locked white reticle. It first finds candidates by bright-white pixel precision/recall F1 (16:9 threshold 0.72), then confirms the contour with a grayscale high-pass template (σ=2.0, normalised correlation threshold 0.60) within ±8 pixels of that candidate, so a bright object during walking or story playback cannot trigger on white-bar shape alone. A confirmed lock — whether Auto Lock is on or the player locked manually — updates `_last_reticle_at`, ensures `mouse_down(key="left")` is held and keeps it held on later ticks, records the target centre and reports `Attacking`, without pressing the lock button again. No path-following or click on the lock icon is performed afterwards.
3. Without a confirmed locked reticle, if left is already held and less than `Lock Loss Grace (s)` (1.5 seconds by default) has elapsed since the last reticle confirmation or prompt re-hold, the task returns `True`, keeps the existing hold, stays in `Attacking`, does not send another `mouse_down` and does not inspect the pending dot; seeing the reticle again refreshes the window. Only after the grace expires or when left was not held does it release and handle the lost lock: with Auto Lock off it returns `False` and reports `Waiting for Lock` without checking the pending dot or pressing the lock key; the player must lock an enemy in-game first. With Auto Lock on, `find_pending_marker` looks for a lockable target using the bright-dot templates from the selected bank (frames 10 and 7 represent the real 16:9 target, with pixel templates around 13×13), high-pass normalised correlation, and per-candidate checks for central playfield position, peak brightness, near-neutral grayscale colour, bright area, maximum extent and fill ratio. This rejects orange HUD icons, text and scenery highlights. If no dot is present it waits; if present it records the target and reports `Locking Target`, then when the cooldown has elapsed in the foreground it sends `self.click(key=Lock Button, down_time=0.03)` once (middle by default) and returns `True` to report that the lock action ran. It does not hold left before the lock is confirmed; while the dot persists, the cooldown suppresses repeats. The held attack starts only on a later tick once the locked reticle is confirmed.
4. Losing focus, pausing, disabling or destroying the task immediately and idempotently calls `mouse_up(key="left")` without waiting for the grace. `on_create` registers the task as the current held-attack owner with the `CombatInputCoordinator` in `src/combat_input.py`; `on_destroy` unregisters it.
5. Auto Resolve and Auto Dodge serialise their responses through the same coordinator's `prompt_response()`: if a locked target is sustaining a held attack, a recognised prompt releases left, performs the right-click counter or Shift dodge, and afterwards `resume_attack_after_prompt()` rechecks foreground, response state, the current frame and the combat HUD. Only when the HUD is visible does it immediately hold left again and reset `_last_reticle_at` to the current time. That fresh grace window prevents a briefly hidden reticle after the action from turning the resumed hold into a single click. With no frame or no HUD it releases and returns `False` instead of resuming blindly. Auto Battle's own `run()` will not press left back early during that action. When no attack is being held, no extra left click is sent.

### Tests

`tests/TestBattleVision.py` keeps the historical 16:10 real-frame tests and adds real 16:9 screenshots `ok_templates/7..14.png`: 11 and 12 hit the isolated white-bar reticle, 7 and 10 hit the enemy-body dot, 8/9/10/11/12 classify the resolve or dodge icon, and 13/14 plus the main screen produce no lock or skill prompt. The real `FeatureSet` is exercised with the original 2304×1296 frames and 1280×720 downscales, checking returned boxes, confidence and subclass. New `find_combat_hud` tests cover six real 16:9 combat captures, two exploration/story negatives, 720p downscales, five legacy 16:10 positives and a 1280×800 downscale. Three recorded walking false positives that scored about 0.72–0.77 under the old bright-bar detector are now rejected by the grayscale high-pass confirmation and by the HUD gate. `tests/TestMain.py` covers registration/defaults (`Auto Lock=False`, `Lock Loss Grace (s)=1.5`)/validation: with it off, a pending dot without a manual lock causes no click or attack and the task waits; a manual lock holds left; with it on, one middle click occurs without cooldown repeats, left is not held before confirmation, and the hold starts only after confirmation. It covers holding through a brief reticle dropout without a duplicate press, refreshing the grace when the reticle returns, release only after the grace expires or on missing frame/focus loss/pause/destroy; and additionally that a matching reticle cannot start a hold or press the lock key without the HUD, that losing the HUD releases immediately and takes priority over the grace window, and that prompt resumption must re-confirm the HUD. It also covers prompt re-holds starting a fresh window, the full release → action → re-hold event order and exception recovery for Resolve and Dodge. Verification uses real static frames with mocked input and still needs live combat observation; templates live in `assets/battle/` and can be updated for the live UI.

## Audio Warning (AudioWarningTask, trigger task)

`src/tasks/AudioWarningTask.py` is a shadow-mode listener in the Combat Assist branch. It is **disabled by default** and only writes logs/status; it never sends a key or click. Listening starts only after the switch is turned on.

| Setting | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `False` | Whether listening is on (independent Combat Assist switch) |
| `Match Threshold` | `0.8` | Minimum audio match score (0-1) |
| `Cooldown (s)` | `0.6` | Minimum audio-stream seconds between logged warnings, 0-10 |
| `Process Name` | `SilverPalaceClient-Win64-Shipping.exe` | Capture audio only from this game process and its children |

How it works:

1. `src/audio_capture/` adapts a second channel from ok-nte (GPL-3.0): Windows WASAPI process loopback. `ProcessLoopbackSource(process_name, include_process_tree=True)` reads the target process's audio at 48 kHz on a background thread, so other applications' sound is not mixed in.
2. `src/audio_warning.py` applies a zero-phase 4th-order 1 kHz high-pass, removes the mean and normalizes each window, then computes FFT normalized cross-correlation against the 25 yellow-attack-warning templates in `assets/audio/yellow_warning_templates.npz` (0.2 s each). Every 25 ms it scores the latest 0.225 s buffer and searches all shifts inside it, so matching does not depend on a fixed phase grid, input keys or the frame.
3. When the score reaches the threshold and the cooldown has elapsed, a `WarningEvent` is queued. `run()` drains it every 0.1 s and, while the game window is foreground, writes `Last Warning`, `Detections` and a log entry, then returns `True`. If the listener thread exits with an error, the task logs it and retries after 5 seconds.
4. `tools/build_audio_warning_templates.py` generates the templates offline from the 25 warning points confirmed in the four recordings; other sounds in those files are not used as templates.

Validation limits: offline replay of the four recordings finds all 25 template events at thresholds 0.45-0.80, while the two red-warning successful-dodge clips peak at 0.271 on non-warning windows with no false positives. These are the same clips used to build the templates, so this is in-sample validation; live listening and unseen moves remain in the shadow-observation stage.

Tests in `tests/TestAudioWarningTask.py` cover shift-tolerant matching and silence rejection, cooldown measured in audio-stream time, registration as a disabled-by-default trigger, config validation, log/status-only hits with no input calls, dropping hits out of focus, backoff restart after a dead listener, and stopping the listener on disable.

## Adding a Task

1. Create a module under `src/tasks/` subclassing `src.tasks.MyBaseTask.MyBaseTask`.
2. In `__init__`, set `self.name`, `self.description`, `self.default_config`, `self.config_description`; override `validate_config` / `config_type` when needed. For a resident task subclass `src.tasks.GameTriggerTask.GameTriggerTask` (a subclass of `ok.TriggerTask`) and set `trigger_interval` plus `_enabled` in the default config. This base keeps trigger polling and enable/disable behaviour, but enabling a trigger switch does not call the foreground interaction hook, so it does not bring the game window forward. To put several trigger tasks in the same branch within the Triggers list, give them the same `self.trigger_branch` (for example `"Combat Assist"`).
3. Implement `run()` using framework APIs: `self.ocr()`, `self.find_one()`, `self.find_feature()`, `self.info_set()`, `self.log_info(..., notify=True)`, `self.sleep()`, `self.click()`.
4. Register it in `src/config.py` under `onetime_tasks` (one-time) or `trigger_tasks` (trigger).
5. Add tests under `tests/` and update translations. Keep all task tests in one `TaskTestCase` class so `init_ok` is not repeated (a second init leaves `capture_method` unset).

## Translations (i18n)

- Source catalogs: `i18n/zh_CN/LC_MESSAGES/ok.po` and `i18n/en_US/LC_MESSAGES/ok.po`; compiled `.mo` files are loaded by gettext at runtime.
- Append msgid/msgstr pairs to both `.po` files for new task names, descriptions, and setting help text.
- Recompile `.mo` (requires `polib` in the dev environment):

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ polib
.\.venv\Scripts\python.exe -c "from ok.core.translation import convert_to_mo_files; convert_to_mo_files()"
```

- For English entries whose msgid contains spaces, the framework also emits space-stripped alias entries.

## Caveats

- The defaults are `capture_method=['WGC', ...]` and `interaction=['Pynput', 'PyDirect']`. WGC is verified on the real game; when WGC is unavailable the framework falls back to BitBlt, which may return stale frames while the game is covered. This game ignores `PostMessage` window-message clicks (hover only), so clicking tasks use foreground real input via `Pynput`/`PyDirect`; the game must be in the foreground and the real mouse is occupied while operating. The calling process must not run at a lower integrity level than the game (see [App configuration](configuration.md)). Do not guess process names or assets in tasks; confirmed game facts live in `src/config.py`.
