# Hilbert Hotel

The first phase of **Hilbert Hotel** automates the hotel's free-flow section: entering the activity from the main menu, choosing the configured difficulty, registering, finding the battle door to the next room, and walking up to the battle entrance. It **does not fight battles**: it stops when the "Start Battle" interaction prompt appears and leaves the fight to you.

!!! warning "Experimental feature"
    This task currently has offline tests only and has not yet been verified end to end in the live game. Watch the first real run through recognition, difficulty selection, registration, and walking to the entrance before relying on it regularly.

## Scope and where to start

- Targets the **Simplified Chinese** game UI and a 16:9 screen (1920×1080 reference), using the default foreground mouse and keyboard input. Keep the game window in the foreground.
- Starting from the **in-game main menu** with 「城中大事」 visible is recommended. The task can also start from the 「城中大事」 activity list, the hotel registration page, or next to the hotel entrance interaction prompt. It does not guess clicks on other screens.
- Inside a room, the task needs the difficulty it learned on the registration page. With "Lowest" selected, only rooms confirmed at tier `I` are accepted; with another mode, it stops if it cannot verify the highest unlocked tier. In that case, return to the hall or registration page and start again.
- This phase only covers free movement. It **does not send the battle-start interaction, fight, claim rewards, buy items, or buy or refill stamina**.

## Task settings

| Setting | Default | Description |
| --- | --- | --- |
| Difficulty | Lowest | One of "Lowest", "Highest", or "One Below Highest". The task reads the unlocked tiers on the registration page and chooses the matching option. |
| Tier Offset | 1 | How many tiers below the highest unlocked tier to choose for "One Below Highest", from 1 to 4. Ignored in other modes. |

Difficulty options follow the unlocked tiers shown on the registration page. If the tier text there cannot be read clearly, the task waits for confirmation or stops rather than guessing a difficulty.

## Flow

1. **Enter the hotel.** If the main menu is not open, the task recognizes the main screen and opens it, clicks 「城中大事」, selects 「希尔伯特旅馆」 in the activity list, and chooses 「前往」 (Go). At the hotel entrance it presses `F` after the interaction prompt appears. Starting on the registration page skips straight to registration.
2. **Choose a difficulty and register.** On the registration page it reads the highest unlocked tier, clicks the requested option, then verifies both the 「登记入住」 button and its lit decoration. It clicks once after two consecutive matching frames. That registration click is the commitment point for this stay, so it is not repeated.
3. **Move through the rooms.** In each room the task reads the `current/total` progress and tier. The total must stay the same and the current room number cannot move backward. In "Lowest" mode every room must display tier `I`. It then looks for doors clearly labelled 「战斗」 or 「精英战斗」. If several are visible, only the one nearest to the centre of the screen that is clearly closer is chosen; ambiguous doors stop the task.
4. **Aim and approach.** When a door is off to one side, the task turns the camera with relative mouse movement to line it up. If no clear door label is visible, it turns right in small steps and stops after 8 attempts. Once the label is near the centre, it holds `W` to walk forward while reading fresh frames. If a special page appears, the room number changes, the door prompt disappears, or the battle prompt appears, `W` is released immediately.
5. **Stop at the battle entrance.** When 「开启战斗」, the `F` key, and the matching interaction prompt are recognized, the task stops and saves a screenshot. Press `F` yourself to start the fight and finish the room. This phase does not fight, does not settle the stay, and does not retry automatically.

## Stop conditions and safeguards

The task stops without sending speculative input in the following cases. Whenever a current frame is available, it saves a screenshot so you can see where it stopped:

- A page this phase must not touch appears: **住宿激励, 客房寻珍, 战斗失败, 住宿中止, 商店 (purchase), 催化剂选择, 礼宾卡选择, or 纪念品选择**;
- The target difficulty is unclear, the actual tier differs from the target, or the room number/total conflicts with confirmed progress;
- No executable hotel action is recognized, or the same action cannot be confirmed on consecutive frames. It also stops and reports why after 8 failed door searches, 240 actions, 40 frames with no recognized action, 20 frames without a stable action, or 15 frames without a door prompt in the final room;
- The game loses focus, the task is paused or stopped, the frame is not 16:9, or the input safety check fails. Any held key is released on stop.

Reaching the battle entrance, seeing a special page, or a failed battle is reported as an incomplete free-flow run, never as success. Use the task result and saved screenshot to handle the current room manually, then decide whether to run the task again.

## Current limitations

- Supports only the Simplified Chinese UI and 16:9 screens; other languages and aspect ratios are not adapted yet.
- This phase does not cover combat, stay settlement, reward claiming, shop trading, special-event choices, or retrying after a failure.
- Live end-to-end verification has not been done. If recognition or walking does not match the current client, stop the task and save a screenshot instead of repeatedly running blind.
