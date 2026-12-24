# REVIEW-20261224-02-b-r2 · 流程减负（B 路 r2 复核）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r2，声明基线 `a64792a`；复核时 HEAD 已到 `6f970f8`）
- **结论**：**修后通过**（剩余必修：B-M6、B-M7；均范围/口径级，不动结构）
- **方式**：只读复核（fresh context）。核过 r2 全文与 §6、RFC-03 与 `sync_artifacts.py`、`preflight.py:237-241`、`release.py:92-96`、`tests.yml:198-200`、`shared/gates.md:144`、`tests/test_preflight.py`、`git show f9ecf59/943de80` 的 `test_map_anchors.py` 差异、`bugs.md` 与后置扫描；未跑测试、未改文件。
- **留痕说明**：本文件由主会话按 B 路评审人返回文本落盘，结论与分级未改。

## r1 findings 处置核对

| 编号 | 结论 | 证据 |
|---|---|---|
| B-C1 | 已处置 | §2.3 撤回刀 3 并归属 `943de80`；§3 表无 `refresh_test_anchors.py`/新测试/分区/`pkg_digest` 行；§4.1 只剩 `test_preflight.py` +1 |
| B-C2 | 已处置 | §1.2 已改正：`f9ecf59` 的 `__main__` 只有 `fix_drifts`；`fix_linecounts` 由 `943de80` 新增（`:327`，`__main__:607`） |
| B-M1 | 已处置 | 随刀 3 撤回；`preflight.py` 本就在 `NON_ASSEMBLED_SCRIPTS`（`pkg_digest.py:73`） |
| B-M2 | 已处置 | 无新门册行；`preflight` 在 gates 仅 `:144` 作文件名出现 |
| B-M3 | 部分处置 | §4.3 已补触发面（grep 0 命中已复算）；但未贴原始输出（落刀回填须补） |
| B-M4 | 已处置 | 随刀 3 撤回；`sync_artifacts.py:109-110` 已把 `DESIGN.md` 列入占位目标 |
| B-M5 | 已处置 | 随刀 3 撤回 |
| B-m1 | 已处置 | §2.3 明示既有键保留以工具实现为准；`sync_artifacts.py:79-85` 读改写 `nodes` |
| B-m2 / b3 / b6 | 已处置 | 均归 RFC-03 工具面（`count_collected`/`_norm_rel`；`--check`；分区随 RFC-03） |
| B-m4 | 已处置 | §2.2(c) 保留 docstring 应急示例 + §5 登记 |
| B-m5 | 已处置 | §2.1 批基线改 r1 留痕 `git rev-parse HEAD`、不用 tag |

## 新问题（Critical / Major）

**B-M6（Major）｜§2.2(b) `preflight.py` 的 `return 0 → 2` 会打红 CI 必检 job（纯 docs/proposals 批次）**
- 位置：RFC §2.2(b)/§3/§5；`preflight.py:237-241`；`tests.yml:56,198-200`；`release.py:92-96`。
- 问题：CI 的 POSIX job 以同一入口跑 `preflight.py`，无 `continue-on-error`，且是 `REQUIRED_CI_JOBS` 之一；零映射测试批次（如 `821fd8d` 纯 proposals）今天 rc=0 绿，收紧后 rc=2 ⇒ 必检 job 红、PR 被拦。§5 只考虑 release 消费者，漏了 CI。
- 修法（择一）：① 撤掉 §2.2(b)，只留文案并把假绿缺口写「明确不做」；② 收紧做成 opt-in（`preflight.py --require-tests`），仅 `release.py:505` 加旗标（须同步改 §2.4「不改 release.py」）；③ 保留全局 rc 2 且 CI 容忍 rc 2——不建议（混同输入/环境错误）。

**B-M7（Major）｜「CI 四轨」已过时（HEAD `6f970f8`/D238 去 macOS 轨），落地文案会写成假事实**
- 位置：RFC §1.3、§2.2(a)、§2.2(c)、§2.4、§2.5；`tests.yml` 现三 job 名；`release.py:92-96`；`DESIGN.md` D238。
- 问题：基线声明 `a64792a`，复核时 HEAD `6f970f8`（D238 删 macOS CI 轨）；§2.2(a) 文案「CI 四轨 full-suite」与事实不符；D238 后 macOS 全量只剩批末本地 `ATLAS_TEST_ENV=macos` 全量，去掉发版 `--full-tests` 等于取消发版时点的 macOS 全量，必须写明。
- 修法：统一改「发版闸 CI 三轨（POSIX + Windows×2）」+「macOS 全量由批末本地 `ATLAS_TEST_ENV=macos` 承担（D238/`6f970f8`）」；§2.4/§2.5 同步；基线改 `6f970f8` 或注明并行提交。

## 核验通过

- 刀 3 撤回干净（无 `refresh_test_anchors`、无新测试/分区/`pkg_digest`/门册行）；
- §1.2 的 `--fix` 能力已按基线改正（`git show f9ecf59`/`943de80` 复核）；
- §4.3 触发面 (a) 否、(b) grep 0 命中复算为真（原始输出留落刀属可接受残差）；
- §6 处置表覆盖 r1 两路全部 findings，无遗漏；
- 「无新 M 钉」与门册现状一致；+1 用例不影响分区/计数锚；
- 三层联动表述正确；红可先红；RFC 无未登记后置措辞。
- 备注（Minor）：§1.2「仅在 preflight rc==2 退全量」漏了 `full or not base` 也退全量；§2.1 示例 `3531889..607a439` 属 RFC-01 批，本 RFC r1 基线 `f9ecf59`，宜注明。

## 结论理由

r1 各 findings 处置到位；剩两条 Major 均为口径/范围级（opt-in 旗标堵 CI 第二消费者；D238 后把「四轨」改为「三轨 + 本地 macOS 全量」）。按此修订本路可转通过。
