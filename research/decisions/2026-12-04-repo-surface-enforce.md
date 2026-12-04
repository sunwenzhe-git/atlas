# 决策记录：仓库面治理由 shadow 升为 FAIL（RFC-20261204-07）

> 日期：2026-12-04　状态：已定案（维护者拍板「升」）　性质：门判据收紧
> 影响面：`scripts/atlas_check.py::check_repo_surface` 由 WARN 改 FAIL；不新增必填前置。

## 1. 触发

`RFC-20261204-06` 交付的 `仓库面治理` 在 `atlas_check` 里是 **shadow（只 WARN、退出码 0）**，
其 §2.2 已自认「shadow 不阻断等于没有牙」：往仓库根放一个未登记顶层目录，`--fast` 照样 `OK`，
只有跑全量 `pytest` 时 `test_repo_surface` 才红。发现点被推到最贵的全量套件，违背「廉价门先咬」。

影子期实测（预登记于 RFC-07 §4.5）：注入 `rogue/` 后 `python3 scripts/repo_surface.py` 退出 0、
`atlas_check --fast` 只出 WARN 且整体 `OK`。

## 2. 决策

**升级为 FAIL**：`check_repo_surface` 在**有违规**时写 `FAIL` 行（`atlas_check` 因而退出 1）；
检查器自身执行异常同样判 `FAIL`（fail-closed，否则删/弄坏检查器即假绿）。`scripts/repo_surface.py`
的默认 shadow / `--strict` 语义**保持不变**（供只读排查）。非源仓无登记表 ⇒ 仍 `SKIP`。

明确不做：不新增 `validators/` 必填前置；不改登记表判据与阈值；不动 `repo_surface.py` 的扫描面。

## 3. 机器可读块

```yaml
decision: 立项
consumer: Atlas 维护者与 CI；每次 atlas_check --fast 的执行者
evidence_problem: shadow 期注入 rogue/ 后 repo_surface.py exit 0、atlas_check --fast 仅 WARN 且整体 OK；发现点被推到全量 pytest
evidence_benefit: 质量——未登记顶层条目/重复正文在仓促收尾的 --fast 即阻断，而非等全量套件；速度/token 近零（95 个 md 毫秒级遍历，零 LLM）
sample_n: 3
cost_share_pct: 0
budget_cap: 质量=干净仓 OK、非源仓 SKIP、无假红；速度=--fast 增量 <2s；token=0
falsification: 升级后若干净仓被判 FAIL 出现 >=2 次假红，或注入未登记条目仍 exit 0，则本门无效，回滚 shadow
deadline: 2027-03-31
stop_loss: 连续两代出现假红或漏报即回滚为 WARN 并重开评审
insurance_exemption: 否
rollback: 将 check_repo_surface 的 FAIL 分支改回 WARN（单点），删 RFC-07 新增 M 钉
min_generations: 2
reopen_condition: N/A
owner: maintainer
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | shadow 无牙：注入未登记目录不阻断 | RFC-07 §4.5 pre-fix 原始输出（exit 0 / WARN） |
| 2 | 全量测试已有硬门，说明判据本身可信 | `tests/test_repo_surface.py` 14 条，含绿基线 |
| 3 | 真实漂移曾发生，不是假想风险 | RFC-06 §1.2 取证 A（`fcaf1f4` 动词词表双实现）、取证 B（同名函数第二实现 / 悬空契约文件） |
| 4 | 无消费者风险：仅源仓生效，采纳仓 SKIP | RFC-06 §2.3 兼容性段 |

## 5. 非目标

不扩扫描面、不改 `min_block_chars`/`duplicate_allow` 判据、不动采纳仓装配、不引入 LLM。
