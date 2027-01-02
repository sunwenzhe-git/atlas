# 2027-01-02 · 必需写回末卡归档前检查旧稿（RFC-20270102-01）

## 1. 触发

#191 的旧稿无域键，实跑末卡归档后 `change_package_incomplete` 被报告为 manual、exit 0；修订实审文件又无法从归档卡运行 verify。

## 2. 决策

仅对必须写回的末卡复用形态预检，覆盖缺域键；已归档的同类跳过由交付摘要明确报错。建卡旧稿仍提醒。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 更少摩擦返工——在任务卡仍可复验时补齐写回字段
evidence_problem: issue #191 与 1be2ce2e 临时 Git 仓复现，缺域键首次归档返回 0 但需求未收口
evidence_benefit: 已声明域的形态错误已有归档前拦截及修复后恢复的 M476 对照
sample_n: 1
cost_share_pct: 0
budget_cap: 旧稿末卡一次同源只读预演，缺键在逐域校验前返回；已声明域无增量
falsification: 任一缺域键且须机器写回的已确认末卡仍静默成功，或条件写回及合法等待被误拦
deadline: 2027-02-01
stop_loss: 发现误拦既有合法人工旁路即回退拦截并保留归档复审提示
insurance_exemption: 否
rollback: 还原末卡域键条件与交付判定，不迁移已有卡
min_generations: 2
reopen_condition: N/A（立项）
owner: @sunwenzhe-git
```

## 4. 依据

`_support/fact_writeback.py:2195-2197` 与 `_support/workflow_finish.py:1813-1821`；验收见同号 RFC §4。

## 5. 非目标

不改 plan 的旧稿兼容，不扩大独立审查范围。
