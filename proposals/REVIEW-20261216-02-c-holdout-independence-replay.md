# REVIEW-20261216-02-c：留出独立性独立重放（RFC-20261216-02 §4.5）

> 对象：`proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md` §4 / §4.5、留出集 `tests/test_e2e_external_holdout.py`（3 例）
> 口径：`shared/gates.md` §2.5（第 143 行）· `DESIGN.md` D156（第 621 行）
> 方式：fresh-context 只读独立重放；原仓零写入，全部变异 / 回退在 `/tmp` 副本执行
> 裁决：**闭族**（独立性 ① 过 · ② 过 · ③ 过）

## 基线

```bash
export PATH=/tmp/atlas101.vEtlQb/env/bin:$PATH
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest tests/test_e2e_external_holdout.py -q -p no:cacheprovider
# 3 passed in 17.40s

PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  tests/test_validators.py tests/test_gen_e2e_scripts.py tests/test_atlas_check.py \
  tests/test_atlas_verify.py tests/test_e2e_console.py tests/test_shared_kernel.py \
  tests/test_atlas_check_e2e_skip.py \
  -k "external_runner_and_targets_contract or e2e_index_and_testids_external_hybrid_contract or external_and_hybrid_generation_and_cleanup or external_anti_false_green or skip_and_backfills or console_external_run_and_per_target or freshness_dirty or e2e_external_profile_parsing or e2e_readiness_external_and_hybrid" \
  -q -p no:cacheprovider
# 9 passed, 553 deselected in 2.81s
```

## ① 判据输出翻转：过

副本内回退两处关键修复，留出集均由绿转红且**判定输出真实翻转**（非 WARN / 日志变化）：

1. **短 SHA 守卫回退**（`_support/e2e_external.py` 的 `SHA_HEX_RE` 由 `{7,40}` 改回 `{1,40}`）：

   ```
   FAILED tests/test_e2e_external_holdout.py::test_holdout_3_hybrid_and_four_anti_false_green_negatives
   1 failed, 2 passed in 12.20s
   > assert c_neg.returncode == 1
   E assert 0 == 1
   ```

   `atlas_check.py` 对 1 字符短 SHA 报告由 FAIL(rc=1) 翻成 ok(rc=0)。

2. **`atlas_verify` 的 `SKIP` / `FAIL` 拦截回退**（`blocked_e2e = []`，退回只看 `atlas_check` 退出码）：

   ```
   FAILED tests/test_e2e_external_holdout.py::test_holdout_1_service_tcp_skip_anti_shortcircuit_and_finish
   1 failed, 2 passed in 12.67s
   > assert v_skip.returncode == 1
   E assert 0 == 1
   # 输出报告含 "archive": "product/e2e/reviews/2026-12-16-verify"
   ```

   `atlas_verify.py` 由 FAIL(rc=1、不留档) 翻成 ok(rc=0、写伪 PASS 留档)。

**「修之前功能不存在」的口径**：external runner 整体是新增能力，若整功能回退，留出集只会因配置被拒而红——那是「功能缺失红」，不能单独充当 ① 的 pre-fix 红证。但本批同时包含真实修复：既有 `atlas_verify` 在 `E2E 真跑 = SKIP` 时的回填 / 短路缺陷，以及评审期发现的反假绿漏洞（短 SHA 等）。回退这些修复时留出集出现真实 verdict 翻转，故 ① 证据充分。

## ② 变异增量杀伤：过

副本注入两个退化变异，**既有 9 枚定向钉全绿而留出集红**：

1. **TCP 探针恒判不可达**（破坏正向就绪路径）：

   ```
   === EXISTING PINS ===
   9 passed, 553 deselected in 8.49s
   === HOLDOUT ===
   FAILED ...::test_holdout_1_service_tcp_skip_anti_shortcircuit_and_finish
   FAILED ...::test_holdout_2_multi_target_isolation
   2 failed, 1 passed in 10.93s
   ```

2. **多靶场聚合只看最后一个靶场**（前序 FAIL 被后序通过掩盖）：

   ```
   === EXISTING PINS ===
   9 passed, 553 deselected in 2.85s
   === HOLDOUT ===
   FAILED ...::test_holdout_2_multi_target_isolation
   > assert c2.returncode == 1
   E assert 0 == 1
   1 failed, 2 passed in 13.17s
   ```

即既有钉未能拦住、留出集独立拦住，增量杀伤成立。未采信上一轮 `/tmp/atlas-mproof.cT85aS` 的结论（其 README「已知落点偏差」已过期：当前 `tests/test_atlas_check.py` 已含短 SHA / 跨靶场负例），以上均为本轮自行重跑。

## ③ 结构不可达：过

**留出集结构**（`tests/test_e2e_external_holdout.py`）：第 30 行 `bash install.sh --target ... --force` 真装配 `.atlas/`；第 37 行 `git init`；第 88 行 `_start_tcp_echo_server()` 真起本地 TCP 服务；第 447 行真起 `ThreadingHTTPServer`；第 220/226/236/265/267 行以子进程跑装配后的 `gen_e2e_scripts.py` / `atlas_check.py` / `atlas_verify.py`；第 272 行调 `workflow_finish.check_e2e_precondition`。

**既有钉夹具结构对比**：

- `tests/test_atlas_check.py:1741-2185`：手写 `.atlas-external-manifest.json`，进程内调 `ck.check_e2e(root, rows, None)`；无 `install.sh`、无 PRD/cases/index/review、只用已关闭端口、不跑 `atlas_verify` / `workflow_finish`。
- `tests/test_atlas_verify.py:542-608`：写入假的 `.atlas/scripts/atlas_check.py` 脚本，不跑真实校验器 / 生成器 / 网络。
- `tests/test_validators.py:5830/5899`、`tests/test_gen_e2e_scripts.py:4711`：手建根目录、进程内直调校验器 / 生成器，无装配、无网络、无 verify。
- `tests/test_shared_kernel.py:473`：单元级调 `_git_head_and_dirty` / `probe_target`。
- `tests/test_e2e_console.py:1632`：只起控制台 HTTP 服务，不装配、不跑外部 TCP 探针与全链。
- `tests/test_atlas_verify_playground.py`：虽用 `install.sh` + HTTP 服务，但为 `node-playwright` 静态资产夹具，且在缺 Playwright 模块 / 浏览器时整体 skip，不含 external target / TCP / 多靶场 / hybrid。

这些夹具不能靠只改日期串、换通道或增删几行变成留出集三例（后者需要真实装配、真 socket/HTTP 服务、多靶场 / 混合模式与完整子进程链路）。

## 结论

按 `shared/gates.md` §2.5 / `DESIGN.md` D156 的留出独立性三条，本轮独立评审当场重放结果为 **① 过、② 过、③ 过**，该 RFC 的留出集判定为 **「闭族」**。RFC §4.5 自述的「未闭族（待评审独立重放）」依本评审结论改为「闭族」，重放证据即本文。
