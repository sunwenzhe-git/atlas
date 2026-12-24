# REVIEW-20261224-02-a-r2 · 流程减负（A 路 r2 复核）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r2，HEAD `a64792a`）
- **结论**：**修后通过**（0 Critical；必修 1 条 Major：A-r2-M1；4 Minor 非阻断）
- **方式**：严格只读（fresh context）。实跑：读 RFC / `skills/atlas-issue-fix/SKILL.md` / `~/.agents/skills/project-release/SKILL.md` / `scripts/preflight.py` / `scripts/release.py` / `tests/test_map_anchors.py` / `scripts/sync_artifacts.py` / `tests/test_preflight.py` / 两路 r1 REVIEW / RFC-03；`git log/show`、`git grep preflight duty-review/bugs.md`（0 命中）、`atlas_defer.py report --unregistered`（0 命中）、python3 只读核 `platform_skips.json` 分区与 entries。
- **留痕说明**：本文件由主会话按 A 路评审人返回文本落盘，结论与分级未改。

## r1 findings 处置核对

| 编号 | 结论 | 证据 |
|---|---|---|
| A-M1 | 已处置 | 刀 3 撤回、§2.3 归属 `943de80` 的 `sync_artifacts.py`；r2 全文无 `refresh_test_anchors`；§3 只余 skill×2 / 用户级 skill / `preflight.py` / `test_preflight.py`；`pkg_digest.py:80` 确有 `sync_artifacts.py` |
| A-M2 | 已处置（撤回） | 护栏条文已不存在 |
| A-M3 | 已处置（撤回+如实登记） | §2.3/§5 明写 `accepted_skips` 不重算；实测 `sync_artifacts.py` 无该逻辑（措辞见 A-r2-m3） |
| A-M4 | 已处置 | §1.2 改述；HEAD 实测 `tests/test_map_anchors.py:327`、`__main__:605-607` 双调 |
| A-M5 | 已处置 | §2.1 批基线 = r1 留痕记录 `git rev-parse HEAD`、不用 tag；示例 `3531889..607a439` 与 RFC-01 r1 一致 |
| A-M6 | 已处置（撤回） | — |
| A-m1 | 已处置（实质） | §2.2(b) `return 0→2` + §4.1 用例 1 + 对价修正；但引入新问题 A-r2-M1 |
| A-m2–A-m6 | 已处置（撤回） | 均属 `sync_artifacts` 面，r2 无残留 |
| A-m7 | 已处置 | §2.1「无对应处置的新增 hunk 单列复核」 |
| A-m8 | 已处置 | §2.1「跑本批相关测试 + 新增纯函数最小 `/tmp` 探针」 |
| A-m9 | 已处置 | §2.1「以五项为界…不扩全仓复读」+ §2.2 派工句 |
| B-M3 | **部分** | §4.3 补了 (a)/(b) 结论与命令名，但模板要求粘贴原始输出，只写「0 命中」 |
| B-m4 | 已处置 | §5 登记 docstring 差异，选「登记不改代码」 |
| B-m5 | 已处置 | 同 A-M5 |

## 新问题（Critical / Major）

**A-r2-M1｜Major｜刀 2(b) 的 `preflight` rc 0→2 有未申报的第二个消费者：CI POSIX 轨硬步骤**
- 位置：RFC §2.2(b)、§5、§3；`.github/workflows/tests.yml:198-200`（"Batch preflight (same entry as local)" 普通 `run:` 步骤，push/PR 恒真，非零即红）；`preflight.py:239-241`。
- 证据：纯 `proposals/`、纯 docs 的 push 命中 `not selected` ⇒ 改后 rc 2 ⇒ 「POSIX batch preflight」job 红（今天 `821fd8d` 在 rc 0 下绿，改后必红）；该 job 是发版闸 `REQUIRED_CI_JOBS` 之一，main 纯文档提交会留红底并可能拦 PR——不是「安全方向」。
- 修法（二选一）：(i) `preflight.py` 增 opt-in 旗标（如 `--require-tests`），仅 `release.py` 传（放开 §2.4 不改 `release.py` 一行）；(ii) CI 该步容忍 rc 2（须放开 §3 不触 CI workflow，不推荐）。推荐 (i)。§5「安全方向」同步改述。

## 其余（Minor，不阻断）

- **A-r2-m1｜双评计数失真**：RFC 写 B 路「0C+1C+5M+6m」，实际 B r1 为 **2 条 Critical**（B-C1、B-C2）→ 改「2C+5M+6m」。
- **A-r2-m2｜preflight 退出码自述将过期**：`scripts/preflight.py:22` 模块 docstring「退出码：0 …；2 输入/环境错误」须同批改。
- **A-r2-m3｜「登记以期另批」未落三态**：§2.3/§5 的「不在本 RFC 修，登记以期另批」宜改「本 RFC 明确不做（归 RFC-03 工具面）」或走 `atlas_defer.py add`。
- **A-r2-m4｜§4.3 原始输出**（同 B-M3）：模板 §4.5 要求粘贴原始命令输出块，落刀前补。

## 核验通过

1. 刀 3 撤回彻底，对 `sync_artifacts.py` 的能力陈述与 HEAD 实测逐条相符。
2. 刀 1 五项输入 + 无处置 hunk + 验证动作 + 「以五项为界」齐全；N1 位于实现 diff 内。
3. 刀 2 release 侧事实准确；用户级 skill 只 atlas 节。
4. 三层联动面核验成立：`test_preflight.py` 在 `non_product_modules`、无该模块 skip entries ⇒ +1 用例只推 `nodes`/`baselines.collected`；`docs/map` 无 `test_preflight` 锚。
5. §4.3 触发面结论可复算（grep 0 命中）；后置措辞门 0 命中。
6. 与 RFC-03 关系表述正确。

## 结论理由

r1 两路 15 条 findings 在 r2 全部有实质处置；唯一阻塞项是 A-m1 修法自身漏算 CI 第二消费者（A-r2-M1）——不推翻刀 2，但须在 RFC 内选一条（推荐 opt-in 旗标）并改 §5 表述；其余为计数/措辞/原始输出级。判修后通过，必修 = A-r2-M1。
