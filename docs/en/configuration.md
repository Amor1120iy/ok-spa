# Settings and App Configuration

Most options can be changed on the Settings and Tasks pages and are saved under `configs/` in the app directory. You do not need to edit configuration files for normal use. For defaults and extension points useful to developers, see [Development and Release](development.md).

## Shortcuts and execution control

| Action | Default shortcut |
| --- | --- |
| Start, pause, or resume execution | `F9` |
| Stop execution and clear the one-time task queue | `Ctrl+Alt+F8` |

Background trigger tasks keep their own switches in each task configuration. Turning a trigger off keeps it off as long as the executor is running. Pausing a task releases any keys or mouse buttons it is holding.

## Game Launch and Path

Find these options under **Settings → Game Launch**.

- **Game Path**: if automatic detection fails, enter the game executable, the game root folder, or the launcher folder.
- **Launching the game**: when you explicitly launch the game or start a manual task that needs it, ok-spa uses its built-in quick launch path to skip the official launcher wait.
- If the game process already exists but its window is minimized or in the background, the app tries to restore and foreground that window instead of starting another process.
- **Resume when the game window is ready**: enabled by default. When the app first sees a usable game window, or the game returns from being minimized or moved offscreen, execution resumes if it was paused. This option only resumes execution; it does not launch the game.
- Opening ok-spa itself, or toggling the main switch in the top-right corner, does not launch or foreground the game. A manual task brings the game to the front only when it starts and is ready to run.

## Display and input

### Resolution and aspect ratio

Task templates are calibrated primarily for **16:9**. A common 16:9 resolution such as 1920×1080 is recommended; keep the game client at 1280×720 or higher.

16:10 is kept only for legacy templates and is not fully adapted for every task. Other aspect ratios, windowed mode that changes the ratio, cropped or scaled capture, and unsupported game UI scales can all cause recognition failures. Only Simplified Chinese game UI is supported.

### Foreground recognition and keyboard/mouse input

ok-spa decides task progress from screen recognition and sends real mouse and keyboard input by default.

- Keep the game window visible during a run and avoid taking over the mouse and keyboard.
- Background trigger tasks do not bring a background game to the foreground. They act only when the game is already focused.
- Do not run ok-spa or the game from a low-privilege child process, Windows Sandbox, or a session without an interactive desktop. Screen capture or input may fail there.
- If frames stop updating, check whether the game is minimized, fully covered by another window, or running under an environment with insufficient permission.

Automatic combat features also require the matching assistance options enabled in the game. See [Combat Assistance](tasks.md#combat-assistance).

## Template management and groups

The ok-script Templates page lets you organize screenshots by the UI they represent. ok-spa adds a group bar above the template list:

- **Create a group**: enter a name to create it and switch to it automatically. New screenshots are assigned to the active group.
- **Rename a group**: changes only the display name, not the templates inside.
- **Move templates in or out**: select templates and use the group controls to put them in the current group or return them to ungrouped.
- **Delete a group**: removes only the group assignment, not template images or recognition data.
- Template search can be combined with the active group filter to find a particular sample among multiple captures of the same UI.

Groups are stored in `ok_templates/template_groups.json` without changing COCO annotations or template images. For template requirements during development, see [Templates and Visual Assets](development.md#templates-and-visual-assets).

## Updates

Use **About → App update** to check for and download new versions. Only standalone release packages support in-app updates; running from source or in debug mode never updates itself.

If GitHub Release downloads are slow, set **GitHub Mirror** to:

- a mirror prefix such as `https://gh-proxy.com/`, or
- a full URL template containing the `{url}` placeholder.

Leave it blank to connect directly to GitHub. The setting is stored in `configs/update_mirror.json` and can be overridden with the `OK_SPA_UPDATE_MIRROR` environment variable. The mirror is used only to download update files; checking the version list still visits `api.github.com`. Use only mirrors you trust.

## Local data

| Path | Purpose |
| --- | --- |
| `configs/` | App settings, task switches, Card Game progress, and related state |
| `ok_templates/` | Template images, annotations, and template groups |
| `reports/daily/` | Daily Automation reports, keeping the 30 most recent |
| `screenshots/` | Diagnostic screenshots saved when a task stops or needs judgment |
| `logs/` | Application logs and development diagnostics |

`configs/estate-guard.json` is a safety guard for City Estate claims. The task keeps this file when it cannot confirm a claim result. Check the game balance manually before deleting it; see [Claim Guard](estate.md#claim-guard). `configs/cardgame/` stores Card Game progress. To restart from scratch, follow [Pausing and Restarting](cardgame.md#pausing-and-restarting).
