# 文档、国际化与仓库卫生（审查口径）

适用于 `docs/**`、`i18n/**`、`README*.md`、`CONTRIBUTING*.md`、`AGENTS.md`、`.github/**`、`mkdocs.yml`。

## 文档同步

- 改功能要同时更新 `README.md`、`README_en.md`、`docs/*.md` 与 `docs/en/*.md`；新增页面时同步
  `docs/mkdocs.yml` 导航与中英文两份；站点构建必须 `python -m mkdocs build --strict` 通过。
- 中英文文档要保持同一含义；发现一种语言写了行为变化而另一种没写、或描述与代码不一致时指出。
- 文档里的版本号、命令、路径、配置键必须与仓库实际一致，不要伪造版本号或发布 tag。
- 用户可见的界面变化若 PR 说已附截图，确认截图来源与是否脱敏；不要要求上传未脱敏的整帧截图。

## 国际化

- 用户可见文案（任务名称、配置项名称与取值、`config_description`、OCR 提示词列表、面板/对话框
  文本、按钮与状态文案）走 gettext：同时改 `i18n/zh_CN/LC_MESSAGES/ok.po` 与
  `i18n/en_US/LC_MESSAGES/ok.po`，再用 polib 重新生成对应 `ok.mo`。
- 只改 `.po` 不改 `.mo`（或反过来只手改 `.mo`）都会让界面停在旧文案；作为阻塞问题指出。
- 改了翻译后用
  `.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n`
  校验。
- 新增配置项要有默认值（任务类 `default_config`）和中文帮助（`config_description`）；
  跨语言 OCR 提示只增删文本，不要把逻辑写成依赖某一种语言。

## 隐私与提交卫生

- 不提交 `.venv/`、`cache/`、`logs/`、`screenshots/`、`site/`、`configs/`、个人配置、本地环境文件
  或密钥。
- Issue、PR、日志与截图中不得出现 MCP token、账号凭据、Webhook URL、UID、角色名、聊天内容、
  个人路径等未脱敏信息；局部遮罩不能保证完整脱敏时应当说明。
- 引入第三方代码、模板、模型或素材必须在 PR 注明来源与许可证，并确认与
  `AGPL-3.0-or-later` 兼容；不得复制未经许可的代码、模板或资产。
