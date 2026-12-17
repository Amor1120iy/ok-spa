# ok-spa Documentation

**Desktop automation for *Silver Palace* on Windows**

Built on ok-script 3, ok-spa turns repetitive in-game interactions into tasks you can control and pause at any time. The application runs locally, recognizes the current screen, and performs actions with mouse and keyboard input.

## Find what you need

### First time here?

- [Quick Start](getting-started.md): download and launch ok-spa, then run your first task.
- [Settings and App Configuration](configuration.md): shortcuts, game path, aspect ratio, template groups, and updates.

### Using automation tasks

- [Tasks at a Glance](tasks.md): every one-time and background trigger task, and what it does.
- [Daily Automation](daily.md): preview or claim ordinary city estate income from the main screen.
- [City Estate Income](estate.md): read-only preview by default; claim only after checking the numbers.
- [Coffee Workshop](coffee.md): Daily, Fast, and Peak service modes.
- [Redvine Card Game](cardgame.md): automatic card plays, discards, and in-game shop transactions.

### Contributing or building

- [Development and Release](development.md): running from source, offline tests, template calibration, documentation builds, and releases.

## At a glance

| Item | Details |
| --- | --- |
| Operating system | Windows 10 / 11 |
| Game UI language | Simplified Chinese |
| Aspect ratio | Primarily 16:9; client resolution at least 1280×720. 16:10 is legacy and only partly compatible |
| Input | Recognizes a foreground window and uses real mouse and keyboard input |
| Data | Settings, task progress, and diagnostic screenshots stay in local folders under the app directory |

## Before you start

!!! warning "Your account and in-game settings"
    Automation tools may violate the game's terms of service and put your account at risk. Decide for yourself whether to use ok-spa. Some tasks can claim rewards or spend in-game currency and travel passes, so check task switches and defaults before starting.

- Keep the game visible in the foreground and avoid using the mouse and keyboard while a task is running.
- Background trigger tasks are enabled by default. Turn off any feature you do not need on the task page.
- The project is still under active development. Tasks are primarily verified with offline screenshots and simulated input, not yet with complete real-game sessions for every feature. Understand what a task does and start with read-only or low-risk settings.
