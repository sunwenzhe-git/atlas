# REVIEW-20261204-06 仓库面治理（顶层白名单 + 重复正文 shadow）

> 被审对象：`RFC-20261204-06-repo-surface-governance.md` + `scripts/repo_surface.py` + `docs/governance/repo-surface.json` + `tests/test_repo_surface.py`
> 冻结输入：同一工作树（`git rev-parse HEAD` + 未提交新增/修改清单见 RFC §3）
> 评审方式：并行两份独立评审（同一冻结输入），按 `KICKOFF-requirement-protocol.md` 四分法合流
> 结论：**有条件通过（无 P0）**；条件项已全部处置，见 §2

## 1. 结论摘要

两份评审均判「有条件通过、无 P0」。核心分歧不存在；重复命中集中于：
L3 归一顺序（真 bug）、`duplicate_allow` 只按文件集合豁免、门册未登记新门、§4.5 证据不全。
以上均已在本轮修复并有回归钉。

## 2. Findings 与四分法处置

| # | Finding（来源） | 级别 | 分类 | 处置 |
|---|---|---|---|---|
| 1 | L3 先按空行切段、后剥 fenced code，含空行代码块被当正文误报（A 实测 151/132 字） | P1 | 自证面 | 已修：整篇先剥 fence 再切段；回归钉 `test_fenced_code_with_blank_lines_is_not_prose` |
| 2 | `duplicate_allow` 只按文件集合豁免，同一对文件换正文仍被吞（B 复现） | P1 | 自证面 | 已修：豁免增加正文 `sha256` 指纹；钉 `test_allow_fingerprint_rejects_changed_body` |
| 3 | 新门行与测试未登记 `shared/gates.md` §2.2，「不在本表 = 不存在」（B） | P1 | 自证面 | 已修：补 `仓库面治理` 行（编排门行 10→11），同步 `docs/map` |
| 4 | §4.5 只贴 `git status`，缺 `git diff --name-only` 与 `closeout_derive.py` 原始输出（A/B） | P1 | 自证面 | 已修：RFC §4.5 补两条原始命令输出 |
| 5 | 计数 122 含本批外未跟踪测试，干净提交树为 120（A） | P1 | 判断面 | 采纳：同批提交 2 个并发会话测试文件 + 3 个 `SKILL.md`，使 122 自洽；代价 = 承担 skills 面的 Tier A 义务（见 §3） |
| 6 | 默认阈值 120 无钉（A/B） | P2 | 自证面 | 已修：`test_default_threshold_is_120` |
| 7 | 排除名前缀过宽、根目录 glob 误纳 DESIGN/CONTRIBUTING、目录前缀成死配置（A/B） | P2 | 自证面 | 已修：去掉根 glob；改为 `exclude_names` 文件名精确匹配 |
| 8 | 只捕 `OSError`，非 UTF-8 Markdown 使 shadow 也 exit 1（A） | P2 | 自证面 | 已修：并捕 `UnicodeDecodeError` |
| 9 | `top_level` 条目形态非法时 `AttributeError`（A/B） | P2 | 自证面 | 已修：解析期校验，抛 `RegistryError` |
| 10 | `--root` 不存在仍 exit 0 SKIP（B） | P2 | 自证面 | 已修：根不存在 exit 2；无登记表仍 SKIP |
| 11 | 符号链接文件被读 / 链接目录不递归（B） | P2 | 判断面 | 不修：源仓无 symlink 面，显式跟随后易造成重复计数；写入 RFC §2.3 已知边界 |
| 12 | `atlas_check` 异常一律 WARN，检查器坏掉不 FAIL（B） | P2 | 判断面 | 部分采纳：WARN 文案带异常类型；shadow 期不 FAIL 是设计（升级见 §3） |
| 13 | RFC 数字 21 目录 / 250 md 与实况不符（A） | P2 | 自证面 | 已修：20 目录（不计 `node_modules`）/ 95 md |
| 14 | 关联状态「已拍板」不在枚举内、缺 REVIEW 留痕（A/B） | P2 | 自证面 | 已修：改为 `已定案 (Accepted)` + 本文件 |

## 3. 未闭合项与偏离（必须留痕）

* **Tier A 已闭合**：本提交为计数锚自洽同批带入了 `skills/atlas-{apply,e2e,prd}/SKILL.md` 与两个
  skill 契约测试，按 `proposals/README.md` §2.1 须附 `atlas eval host` Tier A。已在
  `atlas-playground` 实跑（`--strict`，retries=1）：`3136c44` → `808aaaf`（含本提案 `4a57399`），
  `pass2pass=5 / new_red=0 / gate_green 14 → 14`（两侧 rc=0）。证据
  `atlas-playground/.atlas/runs/eval-host/{summary.md,ledger.json}`（2026-12-04T17:34:18+08:00）。
* **盲复述未做**：`KICKOFF-requirement-protocol.md` §4.1 对「全档设计提案」要求独立复述；
  本轮为定向复核（给定文件清单 + 设计摘要），未做盲复述，属方法偏离。
* **全量套件（最终树 `5b089c2`）**：`2885 passed / 1 failed / 10 skipped`。唯一失败
  `test_guarded_continuation::test_gc_bun_fake_host_full_loop`（`AUDIT_FAILED`）仅在三套并发全量时出现，
  单跑 **3/3 通过**（12–14s），判 **flaky**（fake-host 时序敏感），与本提案无因果关系。
  先前旧树上的 `test_ablate_all` 计数失败已由并发提交 `df253e2` 修复。

## 4. 复现命令

```bash
python3 -m pytest tests/test_repo_surface.py -q
python3 scripts/repo_surface.py --root .
python3 scripts/repo_surface.py --root . --strict   # 手动硬模式
python3 scripts/atlas_check.py --fast
```
