# 决策记录：RFC-20261228-01 `merge_change_into_base` 改为显式语义重写核验

## 1. 触发

GitHub issue `sunwenzhe-git/atlas#150`（`design-conflict`）：`_support/fact_writeback.py:951-1050` 在需求变更收口时把变更确认稿降级标题后以 `## 变更 <CHG-id>` 追加到 `base/requirement.md` 末尾，导致多轮变更后 `base` 退化为初始正文叠加多段变更流水节，违背 `rings/facts/reference.md:607,622,625`「`base` 是需求的唯一最新事实」。

## 2. 决策

立项（待双评复核与维护者拍板）：移除自动追加 `## 变更 <CHG-id>` 写盘路径，改为写域前预检 + 写域后纵深核验重写后的 `base/requirement.md`（剥围栏、单源 marker 正则、规范化 `sha256` 排除机器原地改写的 `**状态**`/`**fact_snapshot**` 块、复用 `AC_ID_RE` 与 `parse_domain_deltas` 核验 AC 覆盖、`_merge_items_text` 核验条目、索引 blob 同步核验 `sha256`）；存量裸 marker 与仅限存量 `已收口` 回填路径的历史手工变更节保持向后兼容，不内嵌 LLM、不设中间建议合并稿文件。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 维护者与宿主 agent（base 需求事实保持单份通顺最新应然，减少人工清理变更流水账与误判漂移的摩擦）
evidence_problem: merge_change_into_base:951-1050 机械追加 ## 变更 <CHG-id> 节，多轮变更后 base 退化为叠加增量历史，与 rings/facts/reference.md §12.8/§12.10 冲突且无来源哈希绑定
evidence_benefit: base/requirement.md 恢复为单一最新事实文档，同时通过规范化来源 sha256 与 AC/items 覆盖核验防止变更稿改后漏同步，且不因收口门改写状态/快照而自死锁
sample_n: 1
budget_cap: 仅增一次规范化文件 sha256、strip_fences 与正则 AC 提取（<5ms），无新增外部依赖
falsification: 若无 marker 新变更仍被自动追加 ## 变更 <CHG-id> 或推进已收口、或状态/快照推进后误报 stale、或哈希失配/缺 AC/双 marker 仍放行、或存量裸 marker 翻红，则判本方案失败
deadline: 2027-03-31
stop_loss: 若双评或真实试点证明重写摩擦高于收益且出现大量手工绕过，回退该核验并在 RFC 复评
insurance_exemption: 否
rollback: 按提交 revert _support/fact_writeback.py、validators/validate_increment_lineage.py 与对应契约/脚本/测试
min_generations: 1
reopen_condition: N/A
owner: @sunwenzhe
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | 现有实现机械追加 `## 变更 <CHG-id>` | `_support/fact_writeback.py:951-1050` |
| 2 | 契约规定 `base` 为唯一最新事实 | `rings/facts/reference.md:607,622,625` |
| 3 | issue #150 上报现场 | `https://github.com/sunwenzhe-git/atlas/issues/150` |

## 5. 非目标

- 不在确定性 Python 门内调用 LLM 自动重写散文。
- 不删除或迁移存量仓里已存在的 `## 变更 <CHG-id>` 历史节或裸 marker。
- 不新增第二份中间「建议合并稿」持久化文件。
