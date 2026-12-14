# ok-spa

[English](en/index.md)

ok-spa 是面向《白银之城》桌面的自动化助手项目，基于 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 官方模板初始化，使用 [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 与 Qt 桌面界面。

项目目前处于起步阶段：已经从模板清理出干净骨架，并实现了第一个可运行任务「画面文字扫描」。

## 当前进度

- 仓库由官方模板初始化，演示任务、占位素材、模板打包与发布配置已移除。
- 已注册一次性任务 `ScreenReadTask`（画面文字扫描）：对当前帧指定相对区域做 OCR，输出识别到的文字、数量、坐标与置信度，并可选保存带识别框的截图。
- 单元测试覆盖默认配置、区域参数校验，以及 `tests/images/main.png` 的实际 OCR 识别（含「商城」）。
- 尚未接入真实游戏流程（登录、日常、地牢、模板匹配等）；游戏进程名、窗口类名、分辨率仍待确认。项目名已确定为 `ok-spa`，应用图标已基于《白银之城》官方 App 图标加工。

## 目录结构

```text
main.py / main_debug.py    程序入口（普通 / Debug 模式）
web_main*.py               ok-script 3 的桌面兼容入口
src/config.py              应用配置（运行目标、OCR、任务注册）
src/globals.py             全局对象
src/tasks/MyBaseTask.py    任务公共基类
src/tasks/ScreenReadTask.py 首个任务：画面文字扫描
tests/TestMain.py          单元测试（含 tests/images/main.png 测试图）
i18n/                      中英文任务与配置翻译（.po 源文件 + .mo 编译产物）
docs/                      中英文文档
mkdocs.yml                 文档站点配置
icons/                     应用图标（基于《白银之城》官方 App 图标加工）
tools/make_icon.py         由原始素材生成 icon.png / icon.ico 的脚本
```

## 快速开始

见[快速开始](getting-started.md)；配置项说明见[应用配置](configuration.md)；任务实现与测试见[任务开发](tasks.md)。

## 后续方向

1. 在真实游戏窗口上验证截图（WGC / BitBlt）与文字识别效果。
2. 用真机截图收集模板素材与坐标标定，再逐步实现具体日常流程。
3. 确认进程名和窗口类名后完善 `src/config.py`。
4. 仓库已创建于 <https://github.com/yiboTvT/ok-spa>；等开发稳定且发布渠道确定后，再接入打包与发布流程。

## 许可

本项目以 GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）开源，详见仓库根目录的 `LICENSE`。应用图标基于《白银之城》官方 App 图标加工，游戏美术素材权利归原权利人所有，不适用本项目的 AGPL 许可，详见 `icons/README.md`。

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
