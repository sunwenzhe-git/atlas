# REVIEW-20261224-02-a-r3 · 流程减负（A 路 r3 复核）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r3，HEAD `6f970f8`）
- **结论**：**通过**
- **方式**：严格只读（fresh context）。实跑：RFC r3 全文、r1/r2 两路 REVIEW、`scripts/preflight.py`、`scripts/release.py`、`.github/workflows/tests.yml`、`REQUIRED_CI_JOBS`、`DESIGN.md` D238、`bugs.md` grep、`atlas_defer.py report --unregistered`、`tests/platform_skips.json` 分区/entries、`require-tests` 全仓占用。未跑测试、未写文件。
- **留痕说明**：本文件由主会话按 A 路评审人返回文本落盘，结论与分级未改。

## 处置核对

| 编号 | 结论 | 证据 |
|---|---|---|
| A-r2-M1 | 已处置 | §2.2(b) 改 opt-in `--require-tests`（带旗标且 `not selected` ⇒ rc 2；不带=CI push/PR 原语义 rc 0）；`release.py` 只加一处参数写进 §3 并放开 §2.4；§5 明写「CI 入口语义不变」。事实核对：`preflight.py:237-241` 现仍 rc 0（未落刀，一致）；`tests.yml:198-200` CI 步骤确无旗标；`release.py:505` 现参仅 `["--base", base]`；`require-tests` 全仓零占用 |
| A-r2-m1 | 已处置 | RFC 均改「2C+5M+6m」；B r1 留痕确有 B-C1/B-C2 两条 Critical |
| A-r2-m2 | 已处置 | §3 明写「模块 docstring 退出码句同步补」；`preflight.py:22` 现文确为旧口径 |
| A-r2-m3 | 已处置 | §2.3 / §5 改「本 RFC 明确不做（归属 RFC-03 工具面）」；`atlas_defer.py report --unregistered` 对 r3 全文零命中 |
| A-r2-m4 | 已处置 | §4.3 贴原始输出块（`git grep …` 无输出/exit 1）+ 落刀重贴 diff 清单；两条 grep 独立复算为空、exit 1 |
| B-M6 | 已处置 | 同 A-r2-M1；CI 第二消费者已堵 |
| B-M7 | 已处置 | 基线改 `6f970f8`；§1.2/§1.3/§2.2(a)/§2.5/§5 全部「CI 三轨（POSIX + Windows×2）+ 批末本地 macOS 全量」；实测 `REQUIRED_CI_JOBS` 三条、tests.yml 三 job、D238 在 `DESIGN.md:706`；「四轨」仅剩夹具（D238 明确夹具不变） |
| B 备注（`full or not base`/示例归属） | 已处置 | §1.2 补 `full or not base`；§2.1 示例注明「RFC-01 批」并另写本 RFC 基线 `f9ecf59` |

## 新问题（Critical / Major）

**无。** r3 新增面（opt-in 旗标、`release.py` 一处参数、D238 三轨、§4.1 两条用例、§6 r2→r3 表）经核对无新阻塞：
- `--require-tests` 语义自洽：`--list` 分支在 `not selected` 之前，§4.1 用例 1 三态（带旗标 2 / 不带 0 / `--list` 0）可直落；`release.py` 对 rc==2 的既有「退全量」处理不用改，方向安全。
- §4.1 用例 2 有实现退路（monkeypatch 过重则源码断言）；`test_release_gate.py` +1 用例不动 `accepted_skips`，与 §3「+2 节点由 `sync_artifacts.py` 重录」一致；两测试文件均无 `〔数:用例数…〕` token 与 `docs/map` 锚。
- §6 r2→r3 表逐行与两路 r2 REVIEW 对应，无失真；与 RFC-03 归属/改号表述一致。

非阻断备注（不影响通过，落刀随手修）：
1. 基线行「工作树仅…两份 r1 REVIEW 未跟踪」应改为 5 个未跟踪件（含 r2 REVIEW 两份等）——小失真，不改判据。
2. 引用行「posix + windows 两 job、三轨名」措辞拗口。
3. §5「对 r2 全文零命中」为 r2 时点标签；r3 全文复跑同样零命中。

## 简短结论

A-r2-M1 与 A-r2-m1..m4、B-M6/B-M7 全部实质处置：opt-in 旗标把「无可运行测试 ⇒ rc 2」限定在 `release.py` 单消费者，CI push/PR 语义零变化；三轨口径与 D238 逐条对齐；原始输出已贴。r3 新增内容无新 Critical/Major。**通过**，可进入维护者拍板与落刀。
