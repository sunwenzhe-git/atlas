# 多仓接入玩法（solution，Phase 1）

> 读者：第一次把多个独立 Git 仓接成一个产品的团队与 agent。读完应能不问人走通
> 「接入 → 第一条跨仓需求 → 日常循环」三程。契约正文在 `.atlas/shared/solution.md`，
> 本页只讲**怎么用**。

## 一、这层在解决什么

产品拆成多个仓（前端一个、后端一个、移动端一个）时，每个仓各自跑 Atlas 很顺，
但**跨仓的事没人管**：这条需求动了哪几个仓？验收标准写在哪？锁哪一版？
`solution` 层只做三件事：

1. **只读整合**：把各成员仓的状态聚到父仓看（`status` / `diff` / `check`）；
2. **钉基线**：锁文件记录每个成员的 commit，CI 按锁还原、版本对不上直接红；
3. **窄写派工**：父级完整需求 + 成员 `跨仓子需求` 落点（`solution requirement create`）→ 各成员任务卡（`task create`）；只窄写成员 `.atlas/tasks` 与 `requirements/<task_slug>/`，不写成员产品事实/业务代码。

## 二、职责矩阵

| 事项 | 父仓（solution 根） | 成员仓 |
|---|---|---|
| `atlas.solution.yaml` / 锁 | 持有 | — |
| 跨仓需求确认稿（定义源） | 持有 | — |
| 全局产品事实（产品级） | 持有 | — |
| 成员自己的域级产品事实| — | 持有 |
| 结构事实 / E2E 用例 | 只持跨仓 E2E | 持有本地 E2E |
| 跑 `atlas check` | 父仓门禁 | 各仓门禁 |
| 跑 `solution check` | 只读聚合 | — |
| 父完整需求落点 | `<assets_root>/requirements/<REQ-id>/`（初始需求，人工确认） | — |
| 成员需求落点 | 窄写成员 `requirements/<task_slug>/`（`跨仓子需求`，唯一正文源） | 持有并确认 |
| 需求任务卡 | 窄写成员 `.atlas/tasks` | 领取并实现 |

**一句话**：父仓只做跨仓整合与派工，成员仓各管各的资产与代码。

## 三、接入（三步）

1. **先接入成员仓。** 分别在 `web/` 和 `api/` 中执行 `atlas init`，再在各自的 Agent 会话里用 `/atlas-apply adopt` 接入已有代码。已完成接入的成员跳过此步。
2. **在父仓识别成员。** 父目录应是独立的 Git 仓库，成员目录保持未跟踪且不被忽略。回到父仓根目录执行：

   ```bash
   atlas solution adopt --name demo
   ```

3. **确认父仓的首次提交。** 检查 `git status`，只暂存并提交父仓的清单、配置、锁、接线与父级资产，避免把成员目录一起加入。父仓有了 `HEAD` 后再检查：

   ```bash
   atlas solution diff
   atlas solution check
   ```

**成员目录必须保持 untracked**：在父仓执行 `git clean -ffdx` 会连成员工作区一起删掉。

### 成员「就绪」有两种提醒，都不是错误

| 提醒 | 含义 | 怎么办 |
|---|---|---|
| `未装线束` | 该成员仓还没 `atlas init` | 在该成员仓跑 `atlas init` |
| `已装线束·未开户` | 装了线束，但还没产出产品事实与结构事实 | 在成员仓对 Agent 说「接入 Atlas 工作流」 |

`atlas init` **不等于**开户——开户的标志是成员**自己的资产根**下有 `facts/facts.md` 与
`.atlas/spec/structure/_meta.json`。只跑 `init` 会让第一条提醒消失，但成员里还是模板。

## 四、定义源首次填写（最容易踩的地方）

父仓的 `product/facts/solution-facts.md` 是**定义源**，开户时工具会写一份带 `[必填]` 的骨架。

**填写顺序**：

1. 保留 `domain: solution`、`domain_code: SOLUTION`、`prd_version: 1` 不动；
2. 写真实内容（功能清单 / 规则 / AC），**并把 §五-b 字段契约 AC 表补上**；
3. 同步全局 `facts.md` 的 §五 域清单与 `facts/README.md` 追溯总表；
4. `git add` 提交产品事实；
5. `atlas solution lock --update`（首次填写**不需要** `--anchor-review`）；
6. 提交锁文件。

**首次填写不享受豁免的四种改动**：路径变更、`prd_version` 变化、日期倒退、结构降档——
这四种要走 `--anchor-review <REVIEW-ID>`。

### 骨架期与填写后各是什么状态

| 阶段 | `atlas check` 的产品事实门 |
|---|---|
| 刚 adopt，什么都没填 | WARN「仍是开户骨架」，不红 |
| 成员仓还没提交（没有首锁） | WARN，不红 |
| 填了定义源，全局产品事实还是骨架 | WARN「全局 facts.md（旧仓 prd.md）仍是开户骨架」，不红 |
| 全局产品事实也写了内容但缺章节 | **FAIL**（按完整形态校验） |

## 五、第一条跨仓需求 walkthrough

一条「web 提交编号 → api 返回记录名」的需求，从零走到成员任务卡落盘。
**五样东西要手工备齐**，adopt 不生成也不提示：

### ① 成员各自的域级产品事实与 AC

```bash
# web/product/facts/web-facts.md 里要有 AC-WEB-001；api 同理要有 AC-API-001
```

### ② 父仓的 crosswalk（方案 AC → 成员 AC 的映射）

```bash
cp .atlas/templates/facts/ac-crosswalk.md product/facts/ac-crosswalk.md
```

```markdown
| 方案AC | 成员 | 成员产品事实| 成员域 | 成员AC | 依据 |
|---|---|---|---|---|---|
| `AC-SOLUTION-001` | `web` | `product/facts/web-facts.md` | `WEB` | `AC-WEB-001` | 契约 AC-CONTRACT-001 |
| `AC-SOLUTION-001` | `api` | `product/facts/api-facts.md` | `API` | `AC-API-001` | 契约 AC-CONTRACT-001 |
```

### ③ 定义源的 §五-b 字段契约 AC 表

`prd_schema: 2` 且该域被引用时，缺这张表直接 FAIL。照 `.atlas/templates/facts/domain.md`
的「§五-b 字段契约 AC」小节补齐六列。

### ④ 跨仓 E2E 用例

```bash
atlas solution e2e init      # 生成父仓 E2E 索引骨架
```

索引行**「状态」列必填**；分片 `atlas-case` 块要带 `precondition` 与 `testid`（纯接口用例的 `testid:` 行可留空：每条 `expected` 为 `api` 主动接口断言、每条 `step` 不触达页面元素即可，见 E2E 环契约 §5.5）。

### ⑤ `requirements[]`（写在 `atlas.solution.yaml`）

```yaml
requirements:
  - id: REQ-001
    acs: AC-SOLUTION-001
    member: web
    task_slug: req-001-web
    requirement_root: product/requirements/req-001-web
    case_ids: E2E-SOLUTION-001     # 只写在这一行
    assignee: dev
  - id: REQ-001
    acs: AC-SOLUTION-001
    member: api
    task_slug: req-001-api
    requirement_root: product/requirements/req-001-api
    # case_ids 不重复写：同一需求只在其中一行写（多写会报「选择器歧义」）
    assignee: dev
```

> `scope` 已废弃；清单 `requirements[].requirement_root` 必填（成员项目根相对路径，末段 == `task_slug`）。
> 成员 `requirements/<task_slug>/` 由父仓 `solution requirement create` 写入，类型 `跨仓子需求`，
> `**跨仓来源**：<solution>#<REQ-id>`；成员卡 `acs` 用成员自己的 AC（`AC-WEB-001` 等），父 AC 只服务父跨仓 E2E/crosswalk。

> 多成员需求**必须**有 `case_ids`；单成员需求可用 `cross_repo_e2e: none` 代替。

### 然后建落点、回填清单、建卡

```bash
# 父完整需求 + 成员切片 → 父/成员落点 + 清单行级回填（默认 dry-run；--apply 才写）
atlas solution requirement create --id REQ-001 \
  --text "父完整需求正文" \
  --member web=@slices/web.md --member "api=api 侧查询接口" --apply
# 各成员提交落点 → 父提交完整需求/清单 → check（非 strict）→ lock --update → check --strict
atlas solution check
atlas solution lock --update
atlas solution check --strict

# 人工确认：父/成员落点 **状态** 置 已确认（或 已拆）；成员需求正文/条目点名成员 AC
atlas solution task create --requirement REQ-001 --apply
# → [create] web: <成员仓>/.atlas/tasks/<slug>
# → [create] api: <成员仓>/.atlas/tasks/<slug>
# → 无封条的旧跨仓卡原地 action=migrate。已有封条时不支持自动迁移，重锚不会解除限制。
```

成员仓接卡后：`atlas workflow dispatch` 领取 → 实现 → `verify` → `finish`。

## 六、需求路由：这条需求该从哪发起

| 需求形状 | 从哪发起 | 产物 |
|---|---|---|
| 只动一个成员仓的日常需求 | 该成员仓本地 | 成员自己的任务卡 |
| 跨多个成员仓 | 父仓 `requirements[]` + `solution task create` | 每个成员一张卡 |
| 需要统一跨仓验收 | 父仓，且必须给 `case_ids` | 成员卡 + 父仓跨仓 E2E |

**判断口诀**：需要几个仓一起改 ⇒ 父仓；只有一个仓 ⇒ 成员本地。

## 七、跨仓域怎么建模

- 父仓的定义源**只有一份**（`solution-facts.md`，域 `solution`，AC 前缀 `AC-SOLUTION-`）。
- 单仓业务能力 ⇒ 建在成员仓的域里，不进父仓。
- 跨成员共享的能力 ⇒ 进父仓定义源；它的 AC 通过 crosswalk 映射到各成员的 AC。
- **命名空间**：成员各自用自己的 `domain_code` 前缀（`WEB-` / `API-`），父仓统一 `SOLUTION-`，
  天然不撞号。同一业务概念横跨多成员时，在 crosswalk 的「依据」列写清对应关系。

## 八、日常循环

```
成员仓提交 → 父仓 solution diff 看漂移 → solution lock --update → 提交锁
```

- 谁：父仓维护者（或 CI 里的人工步骤）。
- 何时：每次成员仓有需要纳入基线的提交之后；发版前必刷。
- `solution diff` 是只读对账，随时可跑；`lock --update` 会写文件，要提交。

**CI 还原**：按锁逐成员 clone + checkout 再跑 `atlas solution check --strict`，
样例见 `.atlas/shared/solution.md` §5.1。

## 九、父仓统持资产（过渡态）

现状是**成员各自持有资产**（federated）。有的团队暂时把资产全放父仓、成员只留代码：

- 这是**合法过渡态**，不是错误：`solution check` 会为每个成员常驻
  `未装线束` 提醒，属预期；
- 这种布局不等于启用 `unified`。当前支持的 `federated` 模式仍按成员仓分别检查本地资产；
- 迁移方向：成员逐仓 `atlas init` + 开户 → 域资产下沉 → 父仓只留跨仓产品事实/ E2E / 清单 / 锁。
  **在第一条真实跨仓需求出现之前迁移成本最低**（此时成员资产量最小）。

## 十、常见报错与起点

| 报错 | 从哪起步 |
|---|---|
| `未检测到带 Atlas 资产的成员仓` | 先在各成员仓 `atlas init`，再回父仓 adopt；或用 `--member name=path` |
| `多成员需求必须声明 case_ids` | `solution e2e init` → 写跨仓用例 → 在 `requirements[]` 填 `case_ids` |
| `有多行携带 case_ids（选择器歧义）` | 同一需求只在一行写 `case_ids` |
| `crosswalk_unresolvable` | 按 `.atlas/templates/facts/ac-crosswalk.md` 在 `product/facts/` 下创建 |
| `contract_ac_table_missing` | 照 `.atlas/templates/facts/domain.md` 的「§五-b」小节补六列表 |
| `prd_date_missing` | 定义源 front matter 补 `date: "YYYY-MM-DD"` |
| `definition_source_missing` | 定义源文件被删了：`git checkout HEAD -- <路径>` 恢复 |
| `ModuleNotFoundError: No module named '_support'` | 装配副本过期：`atlas update` 刷新后重试 |

## 十一、不要做的事

- 不要在父仓直接 `atlas init`（那是单仓装配，会污染父仓角色）。
- 不要在 solution 根执行 `git clean -ffdx`（会删掉整个成员工作区）。
- 不要把成员目录加进 `.gitignore`（必须 untracked 且不被任何 ignore 规则命中）。
- 不要手工编辑锁文件（走 `lock --update`）。
