"""Launch ok-spa from the base Python runtime using the project's venv packages.

Why this exists: DSH labels files inside the workspace as Low integrity. Running
``.venv\\Scripts\\pythonw.exe`` directly therefore starts a Low-IL process, which
Windows refuses to let capture (WGC) or send real input to a higher-IL game.
The shortcut created by ``tools\\create_shortcut.ps1`` targets the base pythonw.exe
(from ``.venv\\pyvenv.cfg``'s ``home``) and runs this launcher instead, so the app
starts at the same integrity level as its parent (normal or elevated).
"""
import os
import runpy
import site
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_SITE = os.path.join(ROOT, ".venv", "Lib", "site-packages")


def main():
    site.addsitedir(VENV_SITE)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    main_py = os.path.join(ROOT, "main.py")
    sys.argv = [main_py] + sys.argv[1:]
    runpy.run_path(main_py, run_name="__main__")


if __name__ == "__main__":
    main()
