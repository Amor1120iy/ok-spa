# Quick Start

This page helps you install ok-spa on Windows and run your first task with a clear understanding of what it does.

## Download and install

1. Open [ok-spa Releases](https://github.com/yiboTvT/ok-spa/releases/latest) and download the latest Windows package.
2. Choose either the installer (`setup`) or the full archive (`full`). Release packages already include the Python runtime and dependencies needed to run the app.
3. With the installer, follow the setup wizard. With the full archive, extract it completely to a folder where you have write permission; do not run it from inside the archive preview.

## First run

1. **Launch the game and log in.** Enter the main screen first so you can check that screen recognition and input work correctly.
2. **Open ok-spa.** The app only shows its own window. It does not start, restore, or bring the game to the foreground when it opens.
3. **Check basic settings.** If the game is not installed in a default location, set `Game Path` in [Game Launch settings](configuration.md#game-launch-and-path). Keep the game UI in Simplified Chinese, at a client resolution of at least 1280×720, with a 16:9 aspect ratio.
4. **Review task switches.** Background trigger tasks are enabled by default on the Tasks page. For your first run, turn off anything you do not need right now and leave only what you are ready to watch.
5. **Run a task.** For background assistance, enable the relevant trigger task and keep the game in the foreground. To run Daily, Estate, Coffee, or Card Game, select the one-time task from the task list and start it.

## Pause, resume, and stop

| Action | Effect |
| --- | --- |
| `F9` | Start, pause, or resume task execution |
| `Ctrl+Alt+F8` | Stop the current run and clear the queue of pending one-time tasks |
| Stop button on the task page | Stop the task that is currently running |

Pausing releases any keyboard key or mouse button held by a task. Use Stop when you want to end a run completely; switching or minimizing the game window is not a substitute.

## Keeping runs stable

- Run both the game and ok-spa in a normal desktop session. A restricted sandbox, low-integrity process, or session without an interactive desktop may not be able to capture the game or send input.
- Keep the game in the foreground while automation is active. Some features work only when the game window is visible, and background trigger tasks do not operate the game while another window is focused.
- Do not take over the mouse and keyboard during a run. Run one one-time task at a time, and enter Coffee Workshop or Redvine Card Game manually before starting its task.
- For a first run, start with a **read-only preview** or a feature that is off by default. City Estate Income previews without claiming, and Redvine Card Game skips reward claims by default.

## Run from source

Running from source is intended for development and debugging. A source checkout does not update itself like a release package, and MCP debugging is enabled only for development.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

To edit templates, run tests, or debug through MCP, continue with [Development and Release](development.md). Once you know how the tasks behave, choose one from [Tasks at a Glance](tasks.md).
