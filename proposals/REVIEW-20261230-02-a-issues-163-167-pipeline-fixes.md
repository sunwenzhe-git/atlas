# 独立评审留痕（A 路）：RFC-20261230-02（#163–#167）

- **评审角色**：fresh-context 独立评审者（A 路：正确性 / 不变式 / 边界 / 安全性，只读）
- **核验基线**：`d19e317`（`v0.7.0-beta.11`）
- **评审日期**：2026-12-30

## r1 评审结论

**不通过（修后复评通过）** — 3 Critical / 4 Major / 4 Minor。

## r1 Findings 与 r2 处置对照表

| 编号 | 级别 | 子案 | 摘要（实证锚） | r2 处置 |
|---|---|---|---|---|
| A-C1 | Critical | B/#164 | 去掉 `final_artifacts` 中的 `decision_paths` 会打红 M394（`validate_backflow` `L1335-1348`） | **已修**：RFC §2.2 显式拆开 `analysis_source`/`decision_baseline`（不含 `decision_paths`）与落盘 `record["source"]`（含 `decision_paths`） |
| A-C2 | Critical | E/#167 | 动态多字 `不(?:...)` 剥离打红 `tests/test_atlas_workflow.py:1340`（`仅作参考，不新增任何处理逻辑` → `[]`） | **已修**：RFC §2.5/§5.4 显式给出 E-1（推荐：仅括号限定语内剥离，守 `L1340`）与 E-2（全局剥离并改 `L1340` 断言）交维护者拍板 |
| A-C3 | Critical | D/#166 | `max(len(selected), len(required_files))` 绕过 `selected[]` 必填校验，打红 `tests/test_atlas_review.py:333-345` | **已修**：RFC §2.4.2 明确在 `max(...)` 之前保留 `if not selected and args.expected_files is None` 拒绝分支 |
| A-M1 | Major | A/#163 | `_apply_transaction` 把词边界混用到自由 Markdown 锚 `decision["old"]`，且 `L1071` `conflict["new"]` 不对称 | **已修**：RFC §2.1.1 仅对 `conflict["old"]` 非空与 `conflict["new"]` 非空用 `_token_pattern`；自由锚保留逐字匹配 |
| A-M2 | Major | B/#164 | RFC 误称 `no_text` 决策「不改目标文档」（实测 `L1038-1053` 仍执行 `_bump_version_and_change`，M394 `L882-883` 有断言） | **已修**：RFC §1.2/§2.2 订正事实，落盘 `record["source"]` 排除集含全部 `decision_paths` |
| A-M3 | Major | E/#167 | `re.finditer` 过滤空白分句会丢弃 `group(2)` 句界分隔符 | **已修**：RFC §2.5.1 规定空白分句的 `group(2)` 并入上一条保留分句的 `trailing_sep` |
| A-M4 | Major | A/#163 | removed 弱 token 产 `no_text` 与 `adapter-proof` 关系歧义；整行 struct tag 过滤会误伤同行字段；`` `{k:"v"}` `` 漏过过滤 | **已修**：RFC §2.1.2-§2.1.3 改 `finditer` span 级纯语法 tag 过滤、同引号 `field_value`、过滤 `{`/`[` 起头片段；`not executable_files` 时按文档聚合成 1 条 `no_text`，有 `executable_files` 时并入 `adapter-proof` evidence |
| A-m1 | Minor | C/#165 | `_inherit_prior_scope` `L1597` 遗漏透传 `active_task` | **已修**：补入 RFC §1.3/§2.3/§3 |
| A-m2 | Minor | C/#165 | `declared_artifacts` 未校验 `validate_record` 的边界需说明 | **已修**：记入 RFC §2.3 边界说明（`finish` 独立 fail-closed） |
| A-m3 | Minor | D/#166 | `load_dispatch` 须校验 `required_files` 类型；`round >= 2` 单次算 `_incremental_breakdown`；同步 §10.2；澄清空集与 `selected=[]` 关系 | **已修**：全数写入 RFC §2.4/§3 |
| A-m4 | Minor | E/#167 | `strip_re` 须 `trigger_pat` 优先于 `neg_verb_pat`；`bug_backflow.py:1027` 实为 `L1029` | **已修**：全数写入 RFC §1.1/§2.5.2 |

## r2 复评

**最终结论**：**通过**（r1 全部 3C / 4M / 4m 均已闭环，未引入新的阻断问题）。

- **落刀期非阻断提示**：
  1. §2.1.2 `field_value` 实现直接用三分支无跨引号匹配（`(?:"([^"]*)"|'([^']*)'|`([^`]*)`)`）。
  2. `scripts/atlas_bug.py:167` 子串预检在 `L1071` 改 `_token_pattern` 后属 fail-closed，不影响正确性，按需最小 diff。
  3. 预分配编号 `M439–M443` / `D245` 紧接 HEAD（`M438` / `D244`），无冲突。
