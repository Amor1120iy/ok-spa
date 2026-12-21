# Hilbert Hotel

**Hilbert Hotel** completes one free-flow run automatically: entering the activity from the main menu, choosing the configured difficulty, registering, finding and entering battles room by room, finishing simplified combat and the post-battle card choice, declining the stamina-for-reward offers, and exiting from the settlement summary.

!!! warning "Experimental feature"
    This task currently has offline tests only. Its interaction details were annotated from a real 13-minute recording, but an interactive end-to-end run in the live game has not been verified yet. Watch the first real run through recognition, walking, combat, and settlement before relying on it regularly.

## Scope and where to start

- Targets the **Simplified Chinese** game UI and a 16:9 screen (1920×1080 reference), using the default foreground mouse and keyboard input. Keep the game window in the foreground.
- Starting from the **in-game main menu** with 「城中大事」 visible is recommended. The task can also start from the 「城中大事」 activity list, the hotel registration page, or next to the hotel entrance interaction prompt. It does not guess clicks on other screens.
- Inside a room, the task needs the difficulty it learned on the registration page. With "Lowest" selected, only rooms confirmed at tier `I` are accepted; with another mode, it stops if it cannot verify the highest unlocked tier. In that case, return to the hall or registration page and start again.
- The task handles the free flow only. It **does not buy items or stamina, choose stamina-costing rewards such as 「单倍领取」 or 「双倍领取」, enter the shop, souvenir selection, catalyst reshaping, or random events, or retry after a failed battle**.

## Task settings

| Setting | Default | Description |
| --- | --- | --- |
| Difficulty | Lowest | One of "Lowest", "Highest", or "One Below Highest". The task reads the unlocked tiers on the registration page and chooses the matching option. |
| Tier Offset | 1 | How many tiers below the highest unlocked tier to choose for "One Below Highest", from 1 to 4. Ignored in other modes. |

Difficulty options follow the unlocked tiers shown on the registration page. If the tier text there cannot be read clearly, the task waits for confirmation or stops rather than guessing a difficulty.

## Flow

1. **Enter the hotel.** If the main menu is not open, the task recognizes the main screen and opens it, clicks 「城中大事」, selects 「希尔伯特旅馆」 in the activity list, and chooses 「前往」 (Go). At the hotel entrance it presses `F` after the interaction prompt appears. Starting on the registration page skips straight to registration.
2. **Choose a difficulty and register.** On the registration page it reads the highest unlocked tier, clicks the requested option, then verifies the button and its lit decoration and clicks once after two consecutive matching frames. If the button reads 「配置阵容」, it proceeds only when all four party slots are confirmed to show empty white plus signs and the 「推荐搭档」 tab is visible; it opens that tab and clicks only the topmost enabled 「应用」 entry, never an entry marked as missing a controller. After applying, it waits for the party to become ready and then confirms and clicks 「登记入住」 as above. If characters are already present, the slots cannot be confirmed empty, 「推荐搭档」 is not visible, or the page does not become ready within 4 seconds of clicking the tab or 「应用」, the task stops without changing the existing party. The registration click is the commitment point for this stay, so it is not repeated.
3. **Move through the rooms.** In each room the task reads the `current/total` progress and tier. The total must stay the same and the current room number cannot move backward. In "Lowest" mode every room must display tier `I`. The tier glyph in the room HUD is tiny, so the task reads several crops at different scales (wide HUD, second scale and narrow crop) and votes: a tier is accepted only when the same value has enough agreeing votes, and tier `I` also needs support from a non-HUD crop. A single-frame misread of `III` as `II`, an extra vertical stroke or an unreadable crop only makes it wait. It stops for a tier mismatch only after 3 consecutive frames confirm it. It then looks for doors clearly labelled 「战斗」 or 「精英战斗」. If several are visible, only the one nearest to the centre of the screen that is clearly closer is chosen; ambiguous doors stop the task. When a door is off to one side, the task turns the camera with relative mouse movement to line it up. If no clear door label is visible, it sweeps the mouse across the full width to keep turning right, with no limit on the number of search turns, until a clear label appears or the task is stopped. It holds `W` only when the label centre is within 30 pixels of the screen centre; offsets of 30–55 pixels use a fine turn, 55–300 pixels a small turn, and larger offsets a full turn. If the label drifts more than 30 pixels from centre during a walk, it stops and realigns first. While walking it reads fresh frames: if a special page appears, the room number changes, the door prompt disappears, or a battle prompt appears, `W` is released immediately. The floating door label can disappear just before the interaction prompt appears; that alone does not interrupt an aligned walk, which keeps holding `W` until the room changes, a battle prompt appears, or the walk timeout expires.
4. **Start the battle.** An ordinary battle door requires 「开启战斗」, the `F` key, and the matching interaction prompt to be recognized together; after two consecutive matching frames the task presses `F` once. In the final room, the recording shows 「与目标交互后开启战斗」 without a readable `F` keycap, so the final room uses that hint alone to press `F` once for the boss battle. If the hint is not read for a moment it may still hold `W` briefly to approach the target. The final-room rule is only used when the room is `12/12` and 「选择一扇门」 is absent.
5. **Finish simplified combat.** After `F`, it waits up to 12 seconds for the simplified-combat HUD. Once the HUD is recognized, it locks the target once if no locked marker is visible, then holds the left mouse button to attack. On a settle prompt it releases the left button and right-clicks to settle; on a dodge prompt it releases the left button and presses `Shift` to dodge, then holds left again. Each prompt type has a 0.8-second cooldown. 「战斗胜利」 advances to the post-battle flow; 「战斗失败」 or 「住宿中止」 stops immediately. After the combat HUD disappears it waits at most 5 seconds to confirm victory, and the whole fight stops after 240 seconds. The left mouse button is always released on return or stop.
6. **Choose a post-battle card.** When 「催化剂选择」 or 「礼宾卡选择」 appears, it clicks only the middle card; once the confirm button turns gold and shows `F确认`, it presses `F` once. It stops instead of clicking randomly if the button has not lit within 3 seconds of the card click or the card page has not changed within 6 seconds of pressing `F`. The task does not judge card rarity or effects.
7. **Settle for free and exit.** When the final room shows the 「交互后结算本局」 hint and the 「领取奖励」 interaction text, it presses `F` to settle. On the 「住宿激励」 dialog it clicks only 「放弃」 and never 「单倍领取」 or 「双倍领取」. On the 「已获得」 reward popup it clicks a blank area to close it (at most 3 times). On the 「退房离店」 summary it clicks only 「退出」, never 「重新挑战」. If these pages remain after a click, the same kind of safe button may be clicked once again after 2.5 seconds.
8. **Confirm completion.** After clicking 「退出」, the task reports success only when two consecutive frames show the 「重归白银城」 transition text, the hotel lobby header 「希尔伯特旅馆」, or the main-menu entries 「城中大事」 and 「城中动向」. It does not start another run automatically.

## Stop conditions and safeguards

The task stops without sending speculative input in the following cases. Whenever a current frame is available, it saves a screenshot so you can see where it stopped:

- A page this task must not touch appears: **客房寻珍, 战斗失败, 住宿中止, 商店 (purchase), 纪念品选择, or 催化剂重塑**. A post-battle card page also stops the task if the lit confirm button cannot be confirmed or the page does not change after confirmation;
- On the registration page the button reads 「配置阵容」 but the four party slots cannot all be confirmed empty or the 「推荐搭档」 tab is not visible; or the page is still not ready 4 seconds after clicking the tab or 「应用」. It never repeats those clicks while the list stays open; when no enabled 「应用」 is available it waits and eventually stops as an unrecognized action;
- The target difficulty stays unclear, 3 consecutive frames confirm that the actual tier differs from the target, or the room number/total conflicts with confirmed progress (a one-frame misread or unreadable HUD does not stop the task immediately);
- No executable hotel action is recognized, or the same action cannot be confirmed on consecutive frames. It also stops and reports why after 240 non-turn actions, 40 frames with no recognized action, or 20 frames without a stable action; door-search turns are not capped and do not count toward that 240-action budget;
- The simplified-combat HUD is not confirmed within 12 seconds of starting a battle, a fight exceeds 240 seconds, or victory is not confirmed after the HUD disappears;
- The game loses focus, the task is paused or stopped, the frame is not 16:9, or the input safety check fails. Any held key and the left mouse button are released on stop.

Any of these stops before a confirmed exit is reported as incomplete. Use the task result and saved screenshot to handle the current screen manually, then decide whether to run the task again.

## Current limitations

- Supports only the Simplified Chinese UI and 16:9 screens; other languages and aspect ratios are not adapted yet.
- It always chooses the fixed middle card and does not cover shop trading, souvenir selection, catalyst reshaping, random-event choices, manual healing, or retrying a failed battle.
- It applies the topmost enabled entry from the recommended-party list only when all four party slots are empty. It does not edit an existing party, change characters manually, or choose entries marked as missing a controller; it stops when the four empty slots cannot be confirmed.
- The combat policy mirrors the general combat-assist policy, but this task is an independent one-shot task and does not require the trigger tasks to be enabled; it shares the combat-input mutex with combat assists.
- Interactive end-to-end verification in the live game has not been done. If recognition, walking, or combat does not match the current client, stop the task and save a screenshot instead of repeatedly running blind.
