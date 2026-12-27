---
title: 后端测试 ABI v2.1
description: 后端 AC 对账的稳定契约：manifest / execution NDJSON、声明、门判定与退出码；当前为 P0 冻结态。
---

# 后端测试 ABI v2.1

> 状态：**P0 已冻结**（2026-12-07）。本页是契约正文；`_support/backend_abi_v2.py` 是纯函数参考实现，`shared/schemas/backend-abi-v2.json` 是记录 schema，`tests/test_backend_abi_v2.py` 是坏输入夹具。
> v1 门 `validate_ac_alignment.py` 已于 2026-12-07 退役删除；`adapters/ac/*` 保留为 manifest 提取层，v1 平铺 profile 字段由 `validate_stack_profile` 拒收。

## 1. 为什么有 v2

v1 的归一化记录以「文件 + 行号」为隐含身份，抽取器一换行、一跳号就漂移；waiver、弱证据、跳过又混在同一批布尔字段里，门很难解释「为什么没过」。v2 把三件事拆开：

- **身份**：`test_id`（跨次稳定）是唯一身份，`file` / `line` 只作展示。
- **事实**：manifest 只描述「有哪些测试、挂了哪些 AC」；execution 只描述「这次跑成什么样」。
- **判定**：覆盖、豁免、基线各自独立计算，退出码只表达四类结果。

## 2. manifest NDJSON

一条记录一行，顺序固定：`header` → `test`* → `footer`。

```json
{"kind":"header","schema_version":2,"producer":{"name":"pytest","version":"8.0"},"coverage_complete":true,"parse_errors":[],"warnings":[]}
{"kind":"test","test_id":"backend/tests/test_refund.py::test_rejected","name":"test_rejected","file":"backend/tests/test_refund.py","line":12,"acs":[{"id":"AC-PAYMENT-001","source":"marker","dims":["C01"],"dims_bad":[]}],"weak_reasons":[]}
{"kind":"footer","count":1}
```

### 2.1 header

| 字段 | 类型 | 说明 |
|---|---|---|
| `kind` | `"header"` | 固定值 |
| `schema_version` | `2` | 固定值；v2.1 仍写 2 |
| `producer.name` / `producer.version` | 非空字符串 | 抽取器标识 |
| `coverage_complete` | 布尔 | 抽取器是否完整扫描了声明面；`false` 时不得宣称覆盖 |
| `parse_errors` | `[{file, reason}]` | 解析失败清单；非空即「不完整」 |
| `warnings` | 字符串数组 | 抽取器侧警告，不参与门判定 |

### 2.2 test

| 字段 | 必填 | 说明 |
|---|---|---|
| `kind` | 是 | `"test"` |
| `test_id` | 是 | 跨次稳定的唯一身份；重复 = 契约错误；记录必须按 `test_id` 升序 |
| `name` | 是 | 可读测试名 |
| `file` | 否 | 项目根相对 POSIX 路径；禁止绝对路径、`..`、反斜杠 |
| `line` | 否 | 正整数 |
| `acs` | 是 | AC 挂载数组，见下 |
| `weak_reasons` | 是 | 闭集：`marked_skip` / `marked_xfail` / `conditional` / `scope_unknown` |

`acs` 每项：

```json
{"id":"AC-PAYMENT-001","source":"marker","dims":["C01","C11"],"dims_bad":[]}
```

- `source` 只有 `"marker"` 一种；不再有 `"doc"`，也不再有 `evidence_quality:"partial"`。
- `dims` 只收 `C01`–`C14`。抽取器写错的 token **移入 `dims_bad`**，只报 WARN，不阻断。
- 一个 AC 一项；同一测试挂多个 AC 就写多项。

### 2.3 footer

`{"kind":"footer","count":N}`，`N` 必须等于实际 `test` 记录数。

## 3. execution NDJSON

```json
{"kind":"execution","schema_version":2,"test_id":"backend/tests/test_refund.py::test_rejected","outcome":"passed","duration_ms":12}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `kind` | 是 | `"execution"` |
| `schema_version` | 是 | `2` |
| `test_id` | 是 | 必须对应 manifest；不在 manifest 里只报 WARN |
| `outcome` | 是 | `passed` / `failed` / `skipped` / `error` |
| `skip_reason` | 否 | 跳过理由；含 `waiver:` 视为豁免债务 |
| `duration_ms` | 否 | 非负整数 |

**没有 `attempt` / `retry`**。重跑由执行器自行决定，结果只保留最终一条；同一 `test_id` 出现多条 execution = 契约错误。

## 4. 覆盖与豁免

一个 AC 记为**已覆盖**，必须同时满足：

1. manifest 中存在挂载该 AC 的测试；
2. 该测试有 execution 且 `outcome == "passed"`；
3. 该测试 `weak_reasons` 为空；
4. header `coverage_complete == true`。

`skipped` / `failed` / `error` 都不计覆盖。`skip_reason` 含 `waiver:` 只产生 **`waived_debt`（欠账）**，不等于通过：该 AC 仍是未覆盖，只是允许在债务策略下不阻断。

## 5. 门判定

输入：manifest、execution、产品事实声明的 AC 集合（`owned_acs`）、模式、可选基线、`debt_policy`（当前接线校验器固定以 `debt_policy=true` 调用）。

| 场景 | advisory | enforce |
|---|---|---|
| 测试执行 `failed` / `error` | `FAIL` | `FAIL` |
| 无主 AC（测试挂了产品事实没有的 AC） | WARN | `FAIL` |
| 孤儿 AC（产品事实有、无任何测试挂载） | WARN | `FAIL` |
| AC 挂了但未通过（含 skipped） | WARN | `FAIL` |
| `coverage_complete=false` 或 `parse_errors` 非空 | WARN | `FAIL` |
| execution 引用了未知 `test_id` | WARN | WARN |
| `waiver` 债务，`debt_policy=false` | WARN | `FAIL` |
| `waiver` 债务，`debt_policy=true` | WARN | WARN（放行） |
| 基线净减 | `FAIL` | `FAIL` |

- **advisory** 只降级「覆盖类」缺口；测试失败与基线退化仍是硬失败。
- 基线按 `AC -> {covered: bool, dims: []}` 比对：原先 `covered=true` 现在不是，或已覆盖维度减少，即净减。
- 基线文件：`.atlas/runs/backend-abi-v2-baseline.json`（`scripts/backend_abi_v2_baseline.py --write` 生成）。缺失 ⇒ advisory WARN（基线未落盘，不阻断）、enforce ⇒ 退出码 `3`（先跑基线脚本）；损坏 ⇒ 退出码 `2`；净减 ⇒ `1`。
- 维度不单独设缺口门：非法 token 只移入 `dims_bad` 并报 WARN，维度减少按基线净减判 `FAIL`。

## 6. 退出码

| 码 | 含义 |
|---|---|
| `0` | 通过（含 `debt_policy` 下的 waiver 债务） |
| `1` | 真实缺口 / 测试失败 / 基线净减 |
| `2` | 契约或配置错误（非法 JSON、重复 `test_id`、非法路径、枚举越界、targets 重名等） |
| `3` | 未就绪（缺 extractor / result / 报告 / 报告过期；enforce 下缺基线） |

优先级：`2` > `3` > `1` > `0`。

## 7. 声明：`backend_test.targets[]`

```yaml
backend_test:
  mode: enforce              # advisory（缺省）| enforce
  targets:
    - name: backend
      command: pytest -q
      test_dir: backend/tests
      extractor: pytest      # 与 extractor_command 互斥
      result: .adapter-out/pytest.json   # 与 result_command 互斥
      report_path: .adapter-out/report.json
```

| 字段 | 说明 |
|---|---|
| `name` | 非空且唯一；重名 = `2` |
| `command` | 测试执行命令 |
| `test_dir` | 项目根相对 POSIX 路径 |
| `extractor` / `extractor_command` | 二选一；同时声明 = `2` |
| `result` / `result_command` | 二选一；同时声明 = `2` |
| `report_path` | 必须位于 `.adapter-out/`；非法 ⇒ 未就绪 `3` |

- `targets[]` 必填；v2 **不再兼容顶层平铺字段**，只写平铺字段而没有 `targets` ⇒ 接线校验器记未就绪（退出码 `3`，`atlas_check` 记 `SKIP`；`validate_declaration` 纯函数层对缺 `targets` 报配置错误 `2`）。
- `mode: enforce` 缺 `extractor`/`extractor_command` 或缺 `result`/`result_command` ⇒ 退出码 `3`。
- `targets` 不是数组、项不是对象、`mode` 越界 ⇒ 退出码 `2`。

### 7.1 execution 生产者

`_support/backend_exec_v2.py` 把执行结果转成 ABI v2 的 execution 记录，不含具体框架知识。

- `result_command`：Atlas 运行该命令（argv、禁 shell、120s、stdout ≤ 10MB），stdout 接受：
  - NDJSON（一行一条）；
  - JSON 数组；
  - `{"executions":[...]}` / `{"records":[...]}` / `{"results":[...]}`；
  - 单条 execution 对象。
- `result`：读取结果文件：
  - `.ndjson` / `.jsonl` / `.json`：同上；
  - `.xml`：JUnit XML，`<testcase>` 必须带 `<property name="atlas.test_id" value="..."/>`，否则退出码 `2`（不静默猜测 test_id）。
- `command` 仅在 `result` 模式且 `run_command=true` 时执行。启动前先移开旧 `result`，本轮必须生成非空结果。仅更新时间或只写 `report_path` 会恢复旧结果并返回未就绪（`3`）。若命令因断言失败退出非零，使用本轮新结果判分。未执行命令时仍可读取离线结果。
- `report_path`：跑前删除，跑后按 §8 判新鲜度。

退出码：已产出 `0`（测试 outcome 由门判定）；输出非法 / schema 不合法 / 重复 `test_id` / `result` 越界 = `2`；命令缺失/超时/非 0（`result_command`）、结果文件或报告缺失/过期 = `3`。

## 8. 报告新鲜度

`report_path` 必须：

1. 位于项目根 `.adapter-out/`；
2. 文件存在；
3. `mtime` ≥ 本次启动时间。

不满足任一条 ⇒ 未就绪，退出码 `3`。「跑前删除、跑后检查」由执行器负责；本契约只判结果。

## 9. 参考实现与测试

- 纯函数：`_support/backend_abi_v2.py`
  - `parse_manifest` / `parse_execution`
  - `validate_declaration`
  - `check_report_freshness`
  - `compare_baseline` / `BASELINE_PATH` / `load_baseline` / `normalize_coverage`
  - `evaluate_gate`
- 坏输入夹具：`tests/test_backend_abi_v2.py`（正控、空控、非法 JSON、重复 id、非法路径、未知维度、覆盖不完整、未知 execution、失败结果、skipped、缺 result、报告过期、waiver 债务、基线净减、targets 重名）。
- execution 生产者：`_support/backend_exec_v2.py`；夹具 `tests/test_backend_exec_v2.py`（NDJSON/JSON/JUnit XML、缺 `atlas.test_id`、重复 id、报告缺失/过期、命令失败）。
- 基线落盘：`scripts/backend_abi_v2_baseline.py`（默认 dry-run，`--write` 落盘，净减拒绝，`--force` 重置）。
- 记录 schema：`shared/schemas/backend-abi-v2.json`。
- parity 对照骨架 `tests/test_backend_abi_parity.py` 未建立（原定 P0 默认 `skip`、阶段 B 启用）。原定比较口径为「是否阻断 + 无主 AC」，白名单外的差异即 parity 失败。

## 10. v1 退役记录

v1 校验器 `validators/validate_ac_alignment.py` 已于 2026-12-07 随 ABI v2.1 接线退役（提交 `8a2bade`），由 `validators/validate_backend_abi_v2.py` 接替。门册把这次退役记为「v1 parity 对照已跑绿后退役」，仓内没有对应的对照测试文件或留档。原定的三条退役条件留存如下：第 1 条所指的对照骨架未建立，第 2 条在仓内没有双跑记录，第 3 条所指的 `KNOWN_DIFFERENCES` 在仓内代码中不存在：

1. `tests/test_backend_abi_parity.py` 全绿；
2. 至少一个真实后端项目 v1/v2 双跑结果一致；
3. `KNOWN_DIFFERENCES` 中没有未解释、未定删除条件的条目。

## 11. 非目标（P0）

- **不接受 v1 记录**：`schema_version: 1` 的 manifest / execution 按契约错误处理（退出码 `2`），不设双 schema。
- v1 的 `validate_ac_alignment.py` 已退役删除；`adapters/ac/*` 保留，作为 manifest 提取层。
- 不接入任何后端项目，不生成真实报告。
- 不新增 `attempt` / `retry`，不恢复 `source:"doc"`，不使用 `evidence_quality:"partial"`。
