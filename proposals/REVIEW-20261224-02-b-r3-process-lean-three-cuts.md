# REVIEW-20261224-02-b-r3 · 流程减负（B 路 r3 复核）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r3，基线 = 复核时 HEAD `6f970f8`）
- **结论**：**通过**
- **方式**：只读。核过 r3 全文与 §6、`scripts/preflight.py`、`scripts/release.py`、`tests/test_preflight.py`、`tests/test_release_gate.py`、`.github/workflows/tests.yml`、`scripts/pkg_digest.py`、`docs/map/*` 锚面、`git grep` 触发面复算。未跑测试、未改文件。
- **留痕说明**：本文件由主会话按 B 路评审人返回文本落盘，结论与分级未改。

## 处置核对

- **B-M6 → 已处置**。`--require-tests` 为 opt-in：带旗标且 `not selected` ⇒ rc 2；不带旗标保持 rc 0；`--list` 在 `not selected` 之前早返回（`preflight.py:237-241`），故 CI 既有入口（`tests.yml:198-200`，无 `continue-on-error`）不受影响；`release.py` 只在 `run_test_suite` 的 preflight 调用处加一个参数（`:503-507`），rc 2 ⇒ 退全量（`:510`）接住。§2.2(b)/§2.4/§3/§5 与代码事实一致；§4.1 两条用例覆盖「带旗标=2 / 不带=0 / `--list`=0」与 release 传旗标断言。
- **B-M7 → 已处置**。全文「CI 四轨」已改「三轨（POSIX + Windows×2）+ 批末本地 macOS 全量（D238）」，与 `REQUIRED_CI_JOBS` 三条及 tests.yml 三 job 一致；基线改 `6f970f8`。剩余「四轨」字样均指 `platform_collected` 四环境夹具（D238 明确夹具不变），非 CI 轨，正确。
- **r2 备注（Minor）→ 已处置**。§1.2 补 `full or not base`；§2.1 示例注明属 RFC-01 批（`3531889..607a439`），本 RFC r1 基线 `f9ecf59`、批基线 = r1 留痕 `git rev-parse HEAD`、不用 tag。
- **A-r2-M1 → 已处置**（同 B-M6）；§6 r2→r3 表覆盖 A 路 r2 的 1M+4m 与 B 路 2M+备注，无遗漏。
- **连带面复核（无残留）**：`preflight.py` / `release.py` 均在 `NON_ASSEMBLED_SCRIPTS`（`pkg_digest.py:73,77`）；`docs/map` 无二者行数/符号锚与用例数 token；无新测试文件 ⇒ 无分区/夹具 schema/门册行连带，+2 节点由 `sync_artifacts` 重录；§4.3 触发面原始输出可复算（grep 无输出、exit 1，重跑一致）；RFC 全文对后置措辞扫描零命中（r3 实测）。

## 新问题（Critical / Major）

**无。**

非阻断备注（Minor，可落刀时顺手修）：
1. §2.2(a) 拟落的 skill 文案把 `--require-tests` 写在 `release.py --check` 的同一括号里，读者可能误敲 `release.py --check --require-tests`（argparse 会响亮报错）；建议改「release 侧已自动带 `--require-tests`」。
2. §5 末句「对 r2 全文零命中」宜写 r3。
3. §4.1 用例 2 的 monkeypatch 需让 `_last_release_tag` 返回非空 tag，否则 `not base` 先走全量、永不触 preflight（RFC 已给源码断言退路）。

## 简短结论

r2 两条必修（B-M6 / B-M7）均已实质收口：opt-in 旗标是正确的最小修法，CI 三 job 与本地 macOS 全量的分工写清，改动面清单与实际锚面一致，§6 处置表可逐条复核。r3 未引入新 Critical/Major；三条措辞级建议可落刀顺手处理。**通过**。
