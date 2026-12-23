# 测试、验证证据与评审口径

## 测试必须离线

- 单元测试必须离线运行：用 `TaskTestCase` + `tests/images/` 下的真实截图，并用 mock 替换输入与
  帧源；不要在 unittest 中向真实游戏发送键鼠输入。在依赖入口做显式 mock，不要往模拟对象补真实
  环境字段来迁就调用。
- 真机观察、试跑与状态查询由维护者在普通用户上下文通过项目内置 MCP 执行（开发文档
  `docs/development.md`）；`Low IL` 的 DSH 子进程不能用于 WGC 抓屏或 Pynput/PyDirect 前台验证。
- 确认测试真的断言了改动行为：核心逻辑、关键状态、异常路径、已经出现过的故障，以及配置/契约
  改变的回归守卫。不要按测试数量评价质量；也不要接受只断言「函数存在」的测试。

## 必须如实说明证据边界

PR 描述或审查意见里要区分：代码已实现、合成/离线单测、真实截图回放、离屏界面测试、实机观察、
到账证据。按键意图、图标变暗、过场或模拟回执都不能证明实机成功；没有经过真机验证的必须直接
说明「未实机验证」，不要把合成结果说成实机结论。发现 PR 描述与改动范围不符时指出。

## 仓库检查命令

提交前必须按改动范围运行，对应 `tools/check.py`：

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

- 功能改动要同时更新 `README.md`、`README_en.md`、`docs/*.md`、`docs/en/*.md`，必要时
  根目录的 `mkdocs.yml`；站点构建必须 `--strict` 通过。
- 改了用户可见文案、任务名称、配置项或任务配置帮助时，同步 `i18n/zh_CN/LC_MESSAGES/ok.po` 与
  `i18n/en_US/LC_MESSAGES/ok.po`，用 polib 重新生成 `ok.mo`，不能只手改 `.mo`。
- 新增任务在 `src/config.py` 的 `onetime_tasks` 注册；触发任务在 `trigger_tasks` 注册，
  触发列表内折叠分支用 `trigger_branch`（当前「辅助战斗」含自动战斗、自动化解、自动闪避），
  `group_name` 会生成顶层标签，不用于该分支。
- 不提交 `.venv/`、`cache/`、`logs/`、`screenshots/`、`site/`、`configs/` 等运行产物。

## 评审口径

- 自动审查只给建议，不合并 PR；阻塞问题要给出具体文件与行号、触发条件与后果，能用最少文字
  说明的不要展开长篇。
- 只报告本次改动引入或扩大的问题；未改动的既有代码同类问题记为后续项，不当作本 PR 阻塞。
- 区分「确定性缺陷」（阻塞）与「风格/可选改进」（建议）；没有验证证据的怀疑标为需作者确认。
- 高风险、架构级或未验证的改动必须由维护者人工确认，不依赖自动批准。
