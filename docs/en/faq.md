# FAQ

## Where should I start?

Read the [Quick Start](getting-started.md). In short: download the latest installer or full archive from Releases; launch the game and log in to the main screen; open ok-spa and check the game path and display settings; turn off any resident tasks you do not need; then start the task you want manually. For your first run, begin with read-only previews or settings that do not claim rewards, and confirm the recognition matches the game screen before enabling claims.

## Which systems, resolutions and game languages are supported?

ok-spa is a Windows desktop app for Windows 10 / 11. Templates are calibrated mainly for 16:9, with a game client resolution of at least 1280×720; 16:10 is kept only for legacy templates and not every task is adapted to it. The game interface is supported in Simplified Chinese only. Keep the game window visible and in the foreground while tasks run.

## Which tasks claim rewards or spend resources?

City estate income enables Read Only by default, so it only previews and does not claim. Daily automation is also read-only by default. Redvine Card Game skips rewards by default; enabling Claim Rewards costs 5 travel passes per claim. The Coffee Workshop actually runs, settles and claims rewards once started, but never buys or refills stamina. Auto Advance Story only advances dialogue by default; skipping requires enabling Skip Story in the task settings. Check every task switch and default before starting.

## The mouse and keyboard are busy while a task runs. How do I pause or stop?

Tasks send real mouse and keyboard input, so do not operate the game manually at the same time. Press F9 to start, pause or resume execution; press Ctrl+Alt+F8 to stop the current task and clear the pending one-time task queue; you can also use the stop button on the task page. Resident trigger tasks only act while the game is in the foreground and will not keep operating after you switch to another window.

## Why doesn't combat assistance move my character or cast skills?

ok-spa is not a complete combat AI: it does not move your character, find paths, turn the camera, select targets or cast active skills. Bring your character to the fight yourself and enable Simplified Combat and Offensive Assist in the game. Auto Battle, Auto Resolve and Auto Dodge are three resident tasks you can switch on or off independently; they are on by default, so turn them off when you do not need them.

## How do updates work? Will I lose my settings?

Standalone release packages support in-app updates: check for and download new versions in About → App update. When the release page provides a matching incremental patch, the app downloads the patch first, replaces only changed files, and leaves your configuration and logs untouched; without a usable patch it falls back to on-demand reading or a full update. Running from source never self-updates. Settings and templates live in the `configs/` and `ok_templates/` folders of the app directory, so you can back them up before upgrading or moving.

## Can ok-spa get my account banned? Is my data uploaded?

Automation tools may violate the game's terms of service and lead to account penalties; assess the risk yourself before use. ok-spa runs locally: settings, task progress and diagnostic screenshots stay in the local app directory and are not uploaded. The project is still being adapted and tested, so begin with read-only previews or disabled-by-default features and check that the recognition matches the actual screen.

## How do I report a problem?

Open an issue on [GitHub Issues](https://github.com/yiboTvT/ok-spa/issues) or join QQ group 230128311. Include the ok-spa version, Windows version, game resolution, task name and reproduction steps, and attach the relevant logs from the `logs/` folder. Mask your UID, character name and personal paths in screenshots.
