# 独立评审留痕（B 路）：RFC-20261230-02（#163–#167）

- **评审角色**：fresh-context 独立评审者（B 路：最小性 / 契约一致性 / 可落地 / 测试与门覆盖，只读）
- **核验基线**：`d19e317`（`v0.7.0-beta.11`）
- **评审日期**：2026-12-30

## r1 评审结论

**修后通过** — 1 Critical / 5 Major / 6 Minor。

## r1 Findings 与 r2 处置对照表

| 编号 | 级别 | 子案 | 摘要（实证锚） | r2 处置 |
|---|---|---|---|---|
| B-C1 | Critical | B/#164 | 取消 `record["source"]` 排除 `decision_paths` 打红 M394；§2.2 内部 `allow_obsolete` 自相矛盾 | **已修**：RFC §2.2 明确双职责分离（签字校验基线 vs 落盘 `record["source"]`），全文统一保守 `allow_obsolete=not args.decision_file` |
| B-M1 | Major | E/#167 | 动态 `不(?:verb)` 剥离打红 `tests/test_atlas_workflow.py:1340` | **已修**：RFC §2.5/§5.4 提供 E-1（推荐：仅括号内剥离，守 `L1340`）与 E-2（全局并改断言）供维护者拍板 |
| B-M2 | Major | C/D/E | 漏列 `shared/independent-review.md:214` §10.2、`rings/facts/reference.md:541`、`shared/closeout.md:159`、`shared/gates.md:59,69` | **已修**：全部补入 RFC §2.4/§2.5/§3 |
| B-M3 | Major | D/#166 | 打红既有测试 `tests/test_atlas_review.py:467`（`test_round2_changed_unreviewed_staged_file_still_stale`） | **已修**：RFC §1.4/§2.4.3/§4 显式登记契约迁移并补充旧派工缺 `required_files` 回落 `scope_stale` 用例 |
| B-M4 | Major | C/D | 漏列 `atlas_review.py:1597` 调用点；避免 `round >= 2` 双算 `_incremental_breakdown` | **已修**：补入 RFC §2.3/§2.4.1/§3 |
| B-M5 | Major | D/#166 | 头部「决议记录：不适用」判定偏松，子案 D 收紧了转换前 exit 2 阻断 | **已修**：头部改为「待拍板确认」，并入 RFC §5.5 交维护者确认免建或补轻版决议记录 |
| B-m1 | Minor | 通用 | 多处行号偏移（`bug_backflow.py` L1029/L1026/L1346-1348/L1361-1367/L1385-1408、`atlas_bug.py:165`、`workflow_plan.py` L596/L622-623/L585、`cli_review_convert.py:405`） | **已修**：全数按 `d19e317` 订正 |
| B-m2 | Minor | E/#167 | 仓内无 `test_workflow_plan.py`，用例在 `tests/test_atlas_workflow.py` | **已修**：RFC §3/§4 订正 |
| B-m3 | Minor | A/#163 | `old="1"` 词边界单测应独立构造以免被弱 token 过滤掩盖；tag 过滤禁写框架/语言名 | **已修**：写入 RFC §2.1.2/§4.1 |
| B-m4 | Minor | B/#164 | 不必新增 `decision_replace_paths` 分叉概念 | **已修**：RFC §2.2 直接复用既有 `decision_paths` |
| B-m5 | Minor | 收口 | 预分配 `M439–M443` / `D245`；installer golden 必重录；`CHANGELOG.md` 与 `sync_artifacts.py` | **已修**：写入 RFC §3/§4 |
| B-m6 | Minor | 正向确认 | 后置登记门 0 阻断、无占位符、C+D 与 `test_verify_session_binding_survives_backflow_restage` 兼容、零循环导入 | **已保留** |

## r2 复评

**最终结论**：**通过**（r1 全部 `B-C1`、`B-M1~B-M5`、`B-m1~B-m5` 均已闭环，未引入新的 Critical/Major；`deferred._gate_hit` 复扫 0 命中）。

- **落刀期非阻断提示**：
  1. `scripts/atlas_review.py` 兜底 `_staged_paths` 实际位于 `L1578-1579`（偏差 1 行）。
  2. `load_dispatch` 的 `required_files` 校验允许空列表 `[]`（round ≥ 2 全可继承态）。
