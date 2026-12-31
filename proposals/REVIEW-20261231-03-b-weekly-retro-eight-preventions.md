# REVIEW-20261231-03-b · 最小性、契约与验证覆盖

独立 Reviewer B，只读；以下为主笔整理的分级意见摘要。RFC-20261231-03 r1（sha256 `931e4f48dbe40af7339a3c7efe7b08ea0b580cd5395b58051dbc31bb4fd31521`）及决议记录，原 `5a5687b`，核验时已至 `3dc3a05c`。**r1 不通过：3 Critical / 8 Major / 8 Minor。** 处理见 RFC §6。

## Critical

- BC1 F：`tests.yml:180–200,453–480`，POSIX 已跑 preflight；Windows 没有共享 base，native 没有 grep。选集移到 Python，独立目录、事件条件、真实微型 Git 夹具与接线验证；分片不等于减少节点。
- BC2 G：`test_installer_golden.py` 不执行八场景，harness 的 `runs` 行为差异绝不能按文件名重录；临时树提交不推进 main。两次欠账不代表每笔快照都是损失，建议取消自动提交，优先只读提醒；`release.py::run_cmd` 缺省 cwd 已绑定，测试必须隔离真仓。
- BC3 H：`workflow_plan.py:511–514` 拆卡没有确认稿头，单卡存量窗口断言也会失败。建议声明优先，缺省保留启发式；无 CLI 交互、旧例非独立留出。

## Major

- BM1 A：`tests/test_duty_bug_families.py:53–82,449` 冻结键新增 `(0, "", "案数不足")`，账本逐行 append，目录同步。
- BM2 A：给新段加路径关键词、与自感知段分界和可执行检索验证，不用计数代替效果。留出指针不写案号。
- BM3 B：#163 含离线头，模板不是已证实的投递路径。`duty-review/README.md:76` 新缺陷进账本；精确标题选择、先对照；建议评估新增凭据来源。该建议不构成授权。
- BM4 E：`shared/closeout.md:95` 七检查点锁定，不得增加第八项或给采纳仓加义务；先复验再提交、只读、有残留重跑。按 `shared/independent-review.md` §10.4 附真实样本@commit 和应判不中的反例。
- BM5 E：建议复用 auto 而非新增来源；反对用两个条件同时成立才算失败的指标。
- BM6 D：同变量、作用域、接收者、行序、别名、位置参数和解包都要定义；M457 可复用活测试。
- BM7：D156 须给触发路径原文、独立性、失败/通过、反例、耗时与复核，不预签三态。
- BM8：门类归属不一，超预算对应两种动作；先测成本，止损唯一。

## Minor

Bm1 更新排序与在飞基线、仅载荷变更需重录。Bm2 不用关键词直接判重报，写具体命令和窗口。Bm3 无元数据跳过章节标题和空行；按原生格式拟题。Bm4 复核分轮不覆盖。Bm5 说明分隔、空、未知 AC 与旧词表的定位。Bm6 补原错和替代方案取舍。Bm7 避免 DESIGN 行锚漂移、门册六格约束。Bm8 归纳不可提前宣称实现已改。

## 其他审查要点

- `sync_artifacts.py` 同步四轨、基线、数字与地图；分区、章节锚、冻结字典和门行正文手工维护。Skill、report 和共享契约有装配影响。M457–465 未与 M450–456 冲突。
- 建议留出形态：局部 `raw = text.encode()` 再算摘要、`self.body` 属性写盘再算摘要；`**opts` 提供 LF 仅是反例。形态属于宽版规则，不能拿来证明窄版实现；须独立验证。
- 人工路径补充：共享契约、协议、冻结键、已有卡覆盖保护、撤销说明、公开写逐项复核及部分失败恢复。

## r2 设计复核：通过，阻断 0

Reviewer B 复核 RFC `e64d744aa3d0a3f5`：三类 3/8/8 项已处置。认可 native 单轨、G 保留只读阻断、H 保护旧稿和现有卡；不扩凭据、不合并 reverify 与 auto 的理由成立。建议将 A/E 约束移入正文，复查事实契约锚；主笔按正文检索确认为 541。复核只涉及设计，无实施与新增测试可签。

```text
$ git diff --name-only f7db5236
（无输出）
$ python3 scripts/closeout_derive.py --diff-base f7db5236
本清单不含语义触发行，正文自查
本轮改动 4 个文件（atlas 自有对账面 0 个；业务面 4 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 1）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
$ python3 scripts/decision_record_check.py --path research/decisions/2026-12-31-test-hygiene-lint-and-windows-changed-tests.md
[PASS] research/decisions/2026-12-31-test-hygiene-lint-and-windows-changed-tests.md
1 份记录，0 份有违规
```

## r3 增量复核：设计通过，无阻断

B 核对 RFC `b35f7baea7f51415`。G 只归一完整单行且等于独立复算值的摘要，异常值及结构变化连录制一起拒绝；未放宽安装行为或载荷对账。人工迁移、成对撤销、双版实跑与变异前置齐备，A/E 文字项已闭合。基线、派生和决议校验结果同 r2。非阻断建议：把 G 误拦合法版本和错放错误摘要写入 YAML 证伪项，与正文对齐。
