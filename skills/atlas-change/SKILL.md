---
name: atlas-change
description: 需求变更或缺陷实现后自动执行 canonical 落点、diff 回推与 finish 封印；适用于需求变更、bug fix、现场/联调/测试期缺陷及台账查询。
---

# atlas-change

## 自动流程

1. **确认 canonical 落点**
   - 已有任务卡：读取 `task.json.requirement_root`，确认 `requirement.md` 类型为 `需求变更` 或 `缺陷`。
   - 新建落点：`--unit` 传**新节点编号**，父落点由 `--requirement` 推导——缺陷 `atlas bug --unit <BUG-YYYYMMDD-NN> --requirement <base#R-NN> --report <报告.md> --stage prod|integration|test`，需求变更 `atlas change --unit <CHG-YYYYMMDD-NN> …`；回推既有变更/缺陷节点时 `--unit` 传其节点编号或路径。
   - `需求变更` 证据住 `work/变更请求.md` 或落点根 `变更请求.md`；`缺陷` 证据住 `work/缺陷报告.md` 或落点根 `缺陷报告.md`（同类型二选一，并存判歧义）；两者都必须有根级 `record.json`。

2. **实现并暂存**
   - 按任务卡实现，先暂存实现文件。
   - 普通 blob 与删除之外的对象类型会被回推内核拒绝。

3. **verify 自动回推**
   - 直接运行 `atlas workflow verify --unit <task-id>`，不必手动调用 change 命令。
   - verify 在独立评审前自动分析 staged diff、回推文档、运行校验器，并只暂存 exact 产物。
   - 缺报告、缺根因/变更原因或存在未签字冲突时停在评审前；补齐决策文件后用 `atlas change --unit <task-id> --from staged --decision-file <file> --auto-stage --json` 重跑。
   - 多仓/独立嵌套 Git 子仓改动请追加 `--tree . --tree <member>`（与 `atlas workflow verify --tree` 同源；后续复跑会自动继承已有 `review.json` 或 `record.source.trees`，`solution` 方案层回推不传成员 `--tree`）。

4. **finish 自动封印**
   - 运行 `atlas workflow finish --unit <task-id>`。
   - finish 发现记录缺失/过期会自动补跑；若产物变化，必须重跑 verify 生成新鲜审查锚。
   - 完成判据：`review.json.change_backflow` 存在，finish rc0；`--force` 不能绕过回推门。

5. **提交后补链**
   - 运行 `atlas change link <slug> --commit <sha> [--pr <url>]`。
   - 完成判据：`atlas change show <slug>` 能看到 commit/PR 与 append-only 历史。

## 无父级缺陷路由

口头报的历史缺陷若无父级需求条目可挂（没有能传给 `--requirement` 的 `<base#R-NN>`）：

- **不建变更/缺陷落点**：台账必须锚定既有需求，无父级就不建变更/缺陷节点与 `record.json`。
- **自建初始需求落点当父级**：`atlas workflow requirement --slug <slug> --text <缺陷应有行为；报告原文可进正文>` → 置 `**状态**：已确认` → `atlas workflow plan --unit <任务卡ID> --requirement <落点>`；走同一条独立审查 verify/finish 门，审查与收口一分不少。
- `requirement` 落点不落 `record.json` / `缺陷报告.md` / `变更请求.md`（含 `work/` 同名）：报告文件存在时只给 `WARN（缺陷意图）`（不阻断）；`record.json` 仍按类型非法 FAIL。报告原文可进 `requirement.md` 正文或 `work/` 其它文件名。
- 两个 `--unit` 记号不同：`atlas change` / `atlas bug` 的 `--unit` 是**增量节点编号**（新建传 `BUG-YYYYMMDD-NN` / `CHG-YYYYMMDD-NN`，回推传既有节点编号或路径），`atlas workflow plan` 的 `--unit` 是任务卡 ID，不要混用。

## 查询与兼容

- `atlas change show <slug>`：查看单条台账。
- `atlas change list --target <path|AC|clause>`：反查变更/缺陷。
- `atlas bug` 是缺陷兼容别名；已有 `bug_backflow` 审查锚只读兼容，新评审统一写 `change_backflow`。

## 权威边界

- 类型、关联需求与状态以 `requirement.md` 为准；证据以对应报告（`work/` 或落点根）为准；审计元数据以 `record.json` 为准。
- **一份需求一份唯一事实**：所属 `base` 的 `requirement.md`/`items.md` 是该需求的唯一最新事实；`changes/<CHG-id>/` 是本次变更的历史/在途 delta。需求变更收口前须先把变更内容**语义重写**并入 `base/requirement.md`（不追加 `## 变更 <CHG-id>` 节）并在末尾写入来源 marker `<!-- atlas:merged-change:<CHG-id> sha256:<norm-sha256> -->` 后 `git add`；收口门核验 marker/规范化 `sha256`/AC 覆盖并幂等并入 `items.md` 新增条目（`RFC-20261228-01`），缺陷默认只恢复既有行为。零产品事实 delta 的变更：`**affected_domains**：` 键在值空 + `**fact_snapshot**：无`，delta 节体内单独写一行 `无`（或 `不适用（理由…）`；整行写，自由句不算；节内不得留 delta 表）——收口门核验 base 重写后机器收口。存量补并核验：`atlas workflow sync-changes --requirement <base>`（默认只读预览，`--apply` 才写）。
- 语义冲突只报告，不替用户选边；精确改写必须来自签字决策文件。
- 双落点规则与字段契约见 `.atlas/shared/single-source.md`、`.atlas/rings/facts/reference.md`、`.atlas/templates/bug/record.schema.json`。
