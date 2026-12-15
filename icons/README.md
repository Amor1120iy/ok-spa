# ok-spa 图标 / App icon

当前图标来自项目维护者提供的方形成品图。生成器保留原有构图，不叠加旧版徽标。游戏美术权利归原权利人所有，不适用本项目的 AGPL 许可。

The maintainer supplied the finished square artwork. The generator preserves the composition without adding the legacy badge. Game artwork remains with its respective rights holders and is outside the project's AGPL license.

```powershell
.\.venv\Scripts\python.exe tools\make_icon.py artwork.png
.\tools\create_shortcut.ps1
```

从仓库根目录运行，生成 512×512 RGBA PNG 和 16/24/32/48/64/128/256 像素 ICO，再刷新桌面和开始菜单快捷方式。若任务栏仍缓存旧的固定项，从开始菜单重新固定 ok-spa。

Run from the repository root to generate a 512×512 RGBA PNG and a seven-size ICO, then refresh the Desktop and Start menu shortcuts. Re-pin ok-spa from Start if a pinned item still displays the previous icon.
