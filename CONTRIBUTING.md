# 参与 Atlas 贡献

Atlas 欢迎问题反馈、文档修正、适配器扩展和工程治理改进。提交前请先确认改动范围，并保留与问题相关的取证。

## 普通问题与文档修正

- 提 Issue 时请附上最小复现、环境信息、实际结果和期望结果。
- 文档修正可以直接提交 PR；如果涉及行为、契约或门禁口径，请先走下面的 RFC 流程。
- 修改公开文档后，运行 `npm run docs:build` 检查站点构建。

## 流水线、契约与门禁改动

> 凡改流水线，必留取证、必记决策、必带测试。

```text
1. 发现问题并保留最小复现
2. 从 proposals/TEMPLATE.md 创建 RFC，写清取证、方案和取舍
3. 修改代码并补齐测试或变异钉
4. 发起 PR，附上验证结果
```

提案命名：

```text
proposals/RFC-YYYYMMDD-序号-<短横线英文主题>.md
```

详细规范见 [proposals/README.md](proposals/README.md) 与 [proposals/TEMPLATE.md](proposals/TEMPLATE.md)。

## 验证

根据改动范围运行：

```bash
pytest tests/
python3 scripts/atlas_check.py --fast
npm run docs:build
```

涉及门禁、校验器或契约判据时，除正常测试外，还需要能证明“注入脏数据后门会报红”的反向测试或「用坏数据试门」。系统性修复按仓库现有规则补留出验证。

## 跨平台测试与远程 CI 回路

[GitHub Actions](.github/workflows/tests.yml) 覆盖三种环境：`ubuntu-posix`、`windows-git-bash` 和 `windows-native`（隔离 Git Bash）。macOS 在本地跑全量。四种环境都保留测试收集基线；修改测试后，在 macOS 上用 `ATLAS_TEST_ENV=macos python3 -m pytest tests/ -q` 同时校验实时收集结果与基线。

- **平台中立与 skip 治理**：测试代码统一使用 `tests/_platform.py` 的 `env_label()` / `platform_skip(...)` / 跨平台夹具 helper，禁止在 `tests/test_*.py` 裸写 `os.name` / `sys.platform` / `platform.system`，禁止在 helper 函数内隐藏 `pytest.skip`。全部跳过声明须登记在 `tests/platform_skips.json` 并指向 `research/` triage 锚点，由 `tests/test_platform_skips.py`（静态 AST + 四环境 collected 基面）与 `.github/scripts/pytest_dispatch.py`（运行时 `skip-audit.json`）双层校验。
- **本机无 Windows 时的远程验证**：把分支推到 GitHub 远端后，通过 `.github/workflows/tests.yml` 的 `workflow_dispatch` 触发：

```bash
gh workflow run tests.yml --ref <远端分支> \
  -f windows_track=native \
  -f windows_pytest="tests/test_cross_platform_smoke.py -q"
```

- 参数白名单只允许 `tests/test_*.py[::nodeid]` 相对路径与安全旗标（`-q`/`-k`/`-m`/`-x`/`--tb`/`--maxfail`/`--durations`）；全量回归传 `-f full_suite=true -f windows_track=both`；`baseline_mode=raw` 仅保留给维护者采集原树基线。
