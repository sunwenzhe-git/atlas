---
title: 后端测试与 AC 提取
description: 后端/全栈 AC 对账的 extractor 配置与各测试框架的标记示例；契约正文见 docs/guide/backend-abi-v2.md。
---

# 后端测试与 AC 提取

> 本页只放**示例**；字段契约与状态语义以 `.atlas/shared/stack-profile.md` §2、`docs/guide/backend-abi-v2.md` 与 `.atlas/shared/gates.md` 的 AC 行为准。示例里的框架名只用于说明，不代表 Atlas 核心依赖它们。

## 1. 配置

```yaml
backend_test:                     # 可选段；缺失 = 合法降级
  mode: advisory                  # advisory（缺省）| enforce
  targets:                        # ABI v2.1：必填；每项一个后端测试面
    - name: backend
      test_dir: backend/tests     # 提取器扫描根（缺省 backend/tests）
      extractor: pytest           # 提取器注册表名
      command: <test command>     # 可选：跑测试
      result: .adapter-out/junit.xml   # 执行结果（JUnit / JSON / NDJSON）
      # result_command: <producer>     # 或由外部生产者输出 execution JSON
```

- `extractor` 由 `adapters/ac/` 的注册表解析；当前内置 `pytest` / `vitest` / `jest` / `junit5`（缺省 `pytest`）。
- 未知/不可用的 extractor、`test_dir` 不存在、enforce 缺 extractor 或 `result` / `result_command`、结果文件或报告缺失/过期 ⇒ 门记未就绪（`3`），`atlas_check` 记 `SKIP`，不会伪装 PASS。
- `result` / `result_command` 二选一（同时声明 ⇒ 配置错误 `2`；enforce 下必须声明其一）；JUnit XML 的 `<testcase>` 必须带 `<property name="atlas.test_id" value="..."/>`。
- flat 字段（`command` / `extractor` / `test_dir` 直接写在 `backend_test` 下）不再被读取；只写 flat 字段而没有 `targets[]` ⇒ 门记未就绪（`3`）。

## 2. pytest

```python
import pytest

@pytest.mark.ac("AC-PAYMENT-001", dims=["C01", "C11"])
def test_refund_rejected_when_balance_insufficient():
    ...

@pytest.mark.ac("AC-PAYMENT-002")
@pytest.mark.skip(reason="waiver: 依赖外部支付沙箱，季度回归覆盖")
def test_refund_timeout_retry():
    ...
```

- AC 挂在 `@pytest.mark.ac(...)`；`dims` 只作用于单 AC marker（一测多 AC 带 dims 时丢弃维度并出 WARN）。
- 挂 AC 的 skip/xfail 不计覆盖；执行结果 `skip_reason` 含 `waiver:` 才记 `waived_debt`（当前接线 `debt_policy=true` 下只 WARN、不阻断），否则 enforce 下按覆盖缺口 FAIL（advisory WARN）。
- 模块/类级 `pytestmark` 挂 AC 不支持继承（测试记 `scope_unknown` 弱证据，不冒充已覆盖）。
- 测试 docstring 里的 AC 会并入 marker 并出 WARN（v2 无 `doc` source）。

## 3. Vitest / Jest（已内置，Batch C1）

```ts
/** @atlas-dims C01,C11 */
it('[AC-PAYMENT-001] 余额不足时拒绝退款', async () => {
  ...
});

it.skip('[AC-PAYMENT-002] 退款网关超时重试 waiver: 沙箱依赖，季度回归覆盖', async () => {
  ...
});
```

- AC 放测试标题的 `[AC-...]`（也可用紧邻 JSDoc `@atlas-ac AC-...`）；dims 放 `@atlas-dims`。
- `.skip` / `.todo` / `xit` / `xdescribe` / `describe.skip` ⇒ skipped + weak；`.fails` / `.skipIf` ⇒ weak；`.only` / `fit` ⇒ 扫描面 WARN。
- 挂 AC 的 skip 不计覆盖；`waiver:`（标题或 `@atlas-waiver`）由 extractor 记为豁免理由，覆盖判定仍只看 execution 的 `outcome=passed`，execution `skip_reason` 含 `waiver:` 才记 `waived_debt`。
- 文件面：`*.test.*` / `*.spec.*` / `__tests__/**`；排除 `node_modules`、构建产物与 `product/e2e/`（防 Playwright 用例串入后端通道）。
- 动态标题按静态可读部分计入并标 weak；`test.each` / `skipIf` 表格不静态展开，扫描面 WARN。

## 4. JUnit 5（已内置，Batch C2）

```java
@Test
@DisplayName("[AC-PAYMENT-001] 余额不足时拒绝退款")
@Tag("atlas-dims-C01")
@Tag("atlas-dims-C11")
void refundRejectedWhenBalanceInsufficient() { ... }

@Test
@DisplayName("[AC-PAYMENT-002] 退款网关超时重试")
@Disabled("waiver: 依赖外部支付沙箱，季度回归覆盖")
void refundTimeoutRetry() { ... }
```

- JUnit 5 的 `@Tag` 不允许逗号，dims 用多个 `atlas-dims-<维度>` tag（或项目自定义注解）。
- AC 建议放 `@DisplayName` 的 `[AC-...]`；`@Disabled` 的理由里写 `waiver:`（extractor 记为豁免理由，覆盖判定以 execution 的 `skip_reason` 为准）。
- `@ParameterizedTest` / `@TestFactory` / 带占位符的 `@DisplayName` 标 weak 并进扫描面，不假装已覆盖。
- 多模块 Maven/Gradle：单 app + `test_dir: .` 时 extractor 递归盘点 `test_dir` 下非 `src/main` 的 Java 文件（含各模块 `src/test/java`）。
- 多 backend app：同样用统一 `test_dir`（建议 `.`）做全局 AC 对账；app 级归属由 structure 事实/agent 表达，AC 门不按 app 拆分。

## 5. 外部 extractor（Batch C2，已支持）

内置 extractor 之外，项目可声明 `extractor_command`（argv 字符串，`shlex.split`、禁止 shell）：

```yaml
backend_test:
  mode: advisory
  targets:
    - name: java
      extractor_command: java -jar tools/atlas-ac-extract.jar
      test_dir: src/test/java
      result: .adapter-out/junit.xml
```

Atlas 会追加 `--root <项目根> --test-dir <扫描根> --json`，命令向 stdout 输出：

```json
{
  "schema_version": 1,
  "input_state": "present",
  "tests": [
    {
      "name": "com.x.RefundTest.refundRejected",
      "file": "src/test/java/com/x/RefundTest.java",
      "line": 12,
      "acs": ["AC-PAYMENT-001"],
      "marker_acs": ["AC-PAYMENT-001"],
      "doc_acs": [],
      "dims": ["C01"],
      "dims_bad": [],
      "dims_shape_ok": true,
      "dims_present": true,
      "skipped": false,
      "waiver": "",
      "weak": false,
      "marker_scope_unsupported": false
    }
  ],
  "parse_errors": [],
  "scan_face": []
}
```

- 超时 120s、stdout 上限 10MB、`shell=False`；非 0 退出 / 超时 / 非法 JSON / schema 不合法 ⇒ 门失败（不静默降级，`atlas_check` 记 `FAIL`）。
- `extractor_command` 与 `extractor` 互斥；JavaParser 只作为项目侧参考实现，不随 Atlas 分发 JVM 依赖。

### Go

结构清单由 `tests` 适配器负责（`*_test.go` + `go.mod` → `go test ./...`）；AC 对账未内置 Go extractor，请用上面的 `extractor_command` 提供归一化 JSON（标记语法由项目自定义）。

## 6. 状态速查

| 场景 | advisory | enforce |
|---|---|---|
| 未声明 `backend_test` 段 | `N/A`（退出码 0） | `N/A`（退出码 0） |
| `backend_test` 缺 `targets[]`（含仅 flat 字段） | 未就绪 `3`（`atlas_check` 记 `SKIP`） | 未就绪 `3`（`atlas_check` 记 `SKIP`） |
| 未注册 extractor / `test_dir` 不存在 / 缺 `result` 或 `result_command` / 结果或报告缺失过期 | 未就绪 `3`（`atlas_check` 记 `SKIP`） | 未就绪 `3`（`atlas_check` 记 `SKIP`） |
| 缺基线 | WARN（`基线未落盘`，不阻断） | 未就绪 `3`（`atlas_check` 记 `SKIP`） |
| 外部 extractor 非 0 / 超时 / 非法 JSON / schema 不合法 | 门失败（不静默降级） | 门失败（不静默降级） |
| manifest / execution 非法 JSON / 重复 `test_id` / 非法路径 / v1 记录 / targets 重名 / 互斥字段同声明 | `FAIL`（退出码 `2`） | `FAIL`（退出码 `2`） |
| `coverage_complete=false` 或 `parse_errors` 非空 | `[INCOMPLETE]` / `[PARSE]` WARN | `[INCOMPLETE]` / `[PARSE]` FAIL |
| 无主 AC / 孤儿 AC / AC 未覆盖（含 skipped） | `[DANGLING]` / `[ORPHAN]` / `[GAP]` WARN | `[DANGLING]` / `[ORPHAN]` / `[GAP]` FAIL |
| 测试 execution 为 `failed` / `error` | `[TEST]` FAIL | `[TEST]` FAIL |
| execution 引用未知 `test_id` | `[EXEC]` WARN | `[EXEC]` WARN |
| waiver 债务（execution `skip_reason` 含 `waiver:`，当前 `debt_policy=true`） | `[DEBT]` WARN（仍不计覆盖） | `[DEBT]` WARN（仍不计覆盖） |
| 基线覆盖或维度净减 | `[BASELINE]` FAIL | `[BASELINE]` FAIL |
| 扫描面 / 提取器 warning / 非法维度 token（移入 `dims_bad`） | WARN（不阻断） | WARN（不阻断） |

完整判据见 `.atlas/shared/gates.md` 的 AC 行与 `docs/guide/backend-abi-v2.md`。
