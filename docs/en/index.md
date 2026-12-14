# ok-spa

[中文](../index.md)

ok-spa is a desktop automation assistant project for *Silver Palace*, initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and built on [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 with a Qt desktop UI.

The project is at an early stage: the template has been cleaned into a minimal skeleton, and the first runnable task, **Screen Text Scan**, is implemented.

## Status

- Repository initialized from the official template; demo tasks, placeholder assets, and template packaging/release configuration were removed.
- `ScreenReadTask` (Screen Text Scan) is registered as a one-time task: it runs OCR on a relative region of the current frame and reports recognized text, count, coordinates, and confidence, with optional annotated screenshot saving.
- Unit tests cover default config, region validation, and real OCR on `tests/images/main.png` (including "商城").
- Real game flows (login, dailies, dungeons, template matching, etc.) are not implemented yet. Game executable name, window class, and resolution are still unconfirmed. The project name is `ok-spa`, and the app icon is derived from the official *Silver Palace* app artwork.

## Layout

```text
main.py / main_debug.py       entry points (normal / Debug)
web_main*.py                  desktop compatibility aliases for ok-script 3
src/config.py                 app config (target, OCR, task registration)
src/globals.py                global object
src/tasks/MyBaseTask.py       shared task base
src/tasks/ScreenReadTask.py   first task: Screen Text Scan
tests/TestMain.py             unit tests (with tests/images/main.png)
i18n/                         English/Chinese translations (.po + compiled .mo)
docs/                         bilingual docs
mkdocs.yml                    docs site config
icons/                        app icons (derived from the official Silver Palace app artwork)
tools/make_icon.py            script that builds icon.png / icon.ico from the source artwork
```

## Quick start

See [Quick start](getting-started.md), [App configuration](configuration.md), and [Task development](tasks.md).

## Next steps

1. Verify capture (WGC / BitBlt) and OCR on a real game window.
2. Collect template assets and coordinate calibration from real screenshots, then implement concrete daily flows.
3. Fill in the game executable/window class in `src/config.py`.
4. The repository is <https://github.com/yiboTvT/ok-spa>; add packaging and release workflows once the project stabilizes and release channels are settled.

## License

This project is open source under the GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later); see `LICENSE` in the repository root. The app icon is derived from the official *Silver Palace* app icon; the game artwork remains with its respective rights holders and is not covered by the project's AGPL license. See `icons/README.md`.

## Credits

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
