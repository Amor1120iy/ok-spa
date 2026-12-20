# Contributing

[简体中文](CONTRIBUTING.md)

Thank you for helping improve ok-spa. Whether you report a problem, improve the documentation, fix a task, or submit code, please read these guidelines first. This project is licensed under [AGPL-3.0-or-later](LICENSE).

## Discuss first, avoid duplicates

- Check the [documentation and FAQ](https://yibotvt.github.io/en/docs/faq/) for usage questions. Use the matching Issue form for bug reports and feature requests.
- Search existing Issues and PRs before opening a new one. For a substantial change, consider opening an Issue or Draft PR to explain the goal and approach before implementation.
- Keep each PR focused on one topic. Report or submit unrelated changes separately rather than mixing in broad formatting or refactoring.
- Branch from the latest `main` and use a descriptive branch name such as `fix/cardgame-...`, `feat/ui-...`, or `docs/...`. Keep commits understandable.

## Issues and PRs

- For bugs, include the version, affected task or area, reproduction steps, and actual/expected behavior. For recognition or connection issues, also include relevant environment details such as the Windows version, game resolution and aspect ratio, and capture method. Upload logs or screenshots through the Issue form only after manually masking private information.
- For feature requests, explain the use case and pain point first; interaction ideas, configuration options, or alternatives are welcome as optional details. Check the documented scope and risks before submitting.
- PR titles may use conventional prefixes such as `fix(cardgame): ...`, `feat(ui): ...`, and `docs: ...`; these are recommendations, not enforced checks. Complete the PR template and describe the reason for the change, what was verified, and what remains uncovered.

## Development and testing

See the [README](README_en.md#run-from-source) and [development documentation](docs/en/development.md) for environment setup and launch steps. With the project `.venv` activated, run the existing checks together with:

```powershell
.\.venv\Scripts\python.exe tools\check.py
```

Before submitting, run the checks relevant to your change and report the results accurately:

- **Automated tests**: unit tests must run offline, using real screenshots from `tests/images/` with mocks. Do not send real keyboard or mouse input to the game from unittest.
- **Live game verification**: use the project's built-in MCP for real-game observation, test runs, and status queries as described in the [development documentation](docs/en/development.md). Offline mocks are not a substitute for real-game results.
- **Internationalization and docs**: when changing user-visible text, task configuration, or behavior, update both `i18n/zh_CN` and `i18n/en_US` (regenerate `.mo` files) and the relevant Chinese and English documentation.
- **PR description**: list the commands actually run, their results, and the verification environment. Explicitly disclose missing live-game validation or remaining coverage gaps. Include actual screenshots for user-visible interface changes.

`tools/check.py` runs unit tests, the i18n check (when the helper script is present), and `mkdocs build --strict` in sequence, stopping at the first failure. If you only changed content that does not need those checks, state which checks you actually ran in the PR.

## Privacy and repository hygiene

- Do not commit `.venv/`, `cache/`, `logs/`, `configs/`, `screenshots/`, `site/`, personal configuration, local environment files, or secrets.
- Never include MCP tokens, account credentials, Webhook URLs, or other secrets in Issues, PRs, logs, or screenshots. Manually review and mask UID, character names, chat contents, personal paths, and other private information before uploading. Existing partial masking does not guarantee complete redaction.
- Contribute only code and assets you have the right to submit. When including third-party material, state its source and license and ensure it is compatible with AGPL-3.0-or-later.

For day-to-day discussion, join the QQ group: 230128311. By contributing, you agree to license your contribution under [AGPL-3.0-or-later](LICENSE).
