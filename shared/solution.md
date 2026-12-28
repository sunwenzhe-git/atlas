# atlas 共享契约 — 多仓方案层（solution，Phase 1）

> **状态**：Phase 1（2026-11-04）+ solution task 增量（2026-11-05）+ 可复现锁 / `check --strict` 增量（2026-11-07，`[Unreleased]`）。父级只做只读整合与**窄写成员任务卡**（`.atlas/tasks`）与成员 `requirements/<task_slug>/`（不写成员产品事实/代码）；`unified` 与成员代码提交属 Phase 2，`import`/`export` 属 Phase 3，多 host / `targets[]`、跨仓影响面与图谱、成员拆分导出属 Phase 4 可选增强，见源包提案 RFC-20261104-02 / RFC-20261105-02（装配态无 proposals）。
>
> 本层不复制成员产品事实/ 域事实 / 成员 E2E；父仓持有跨仓 E2E，成员保留本地 E2E。父仓跨仓 E2E 的清单选择器是 `requirements[].case_ids`：**多成员需求必须有 `case_ids`（禁止 `cross_repo_e2e: none`）**；单成员需求 `case_ids` 或 `cross_repo_e2e: none` 二选一，两者都无 ⇒ `solution check` FAIL。资产归属的单源是 `atlas.solution.yaml` 的 `members[].assets`。

## 1. 落点

```text
<solution 根>/
├── atlas.config.yaml            # 布局（assets_root），由 _support/layout.py 解析
├── atlas.solution.yaml          # 本契约：members / mode / assets / contracts
├── atlas.solution.lock.json     # 成员 url/branch/commit + 契约指纹；被父仓 Git 跟踪，作为可复现基线
├── .atlas/                      # solution 层 Atlas 装配（Phase 1 只读检查所需）
├── <assets_root>/               # 父级产品事实/ E2E / solution stack-profile / 完整需求落点
│   ├── stack-profile.yaml
│   ├── requirements/<REQ-id>/       # 父完整需求（初始需求；requirement.md + items.md，人工确认）
│   ├── facts/facts.md               # 产品级需求源
│   ├── facts/solution-facts.md      # 跨仓域级产品事实（完整域形态）
│   └── facts/README.md            # 追溯总表（含 solution 行）
└── <member>/                    # 成员仓：untracked、不 ignore、保留自己的 .git
```

- solution 根是独立 git 仓，只跟踪 Atlas 资产、清单、锁、父级产品事实；成员目录 **untracked 且不被任何 ignore 规则覆盖**。
- 锁文件必须被父仓 Git 跟踪且与父仓 `HEAD` 一致；否则 `check --strict` 判 `FAIL`（CI 无法还原锁定版本）。
- 禁止在 solution 根 `.gitignore` / `.ignore` / `.rgignore` / `.git/info/exclude` 命中成员；子目录下的同名 ignore 文件沿成员路径逐级检测。
- 禁止设置 `status.showUntrackedFiles=no`；所有消费者用 `--untracked-files=all` 并逐成员根过滤。

## 2. 清单字段（Phase 1）

| 字段 | 必需 | 语义 |
|---|---|---|
| `version` | 是 | `1`（存量）或 `2`（定义源契约）；`definition` / `acceptance_cutover` / `min_atlas` 仅 v2 |
| `definition.domain` | v2 | 定义源产品事实的域；与产品事实 front matter `domain` 同源 |
| `definition.path` | v2 | 定义源产品事实相对路径，必须指向一份 `*-facts.md` |
| `acceptance_cutover` | 否 | v2 的验收切点 `YYYY-MM-DD`；`init` 写默认 `2027-03-31`，人可改（本批无 `--cutover` CLI，手改后重跑 `lock --update`） |
| `min_atlas` | 否 | v2 的最低 Atlas 版本；`init` / `migrate` 写 `0.4.0` |
| `solution` | 是 | 方案名 |
| `mode` | 是 | Phase 1 仅 `federated`；`unified` 显式拒绝 |
| `members[].name` | 是 | 成员标识，solution 内唯一 |
| `members[].path` | 是 | 相对 solution 根；拒绝绝对路径 / `..` / Atlas/执行层 内部目录；若已被父仓跟踪（含 mode 160000）则 init/adopt 直接拒绝 |
| `members[].url` | 否 | 远端地址；仅 `http/https/ssh/git/file` 或 `user@host:path`；禁止内嵌 userinfo / token，检测到即拒绝写入清单与锁 |
| `members[].assets` | 是 | Phase 1 仅 `member` |
| `members[].kind` | 否 | `frontend` / `backend` / `fullstack` / `mobile`；供 solution stack-profile |
| `contracts[].id` | 否 | 唯一 |
| `contracts[].producer` / `consumer` | 否 | 必须是 members 名称 |
| `contracts[].producer_path` / `consumer_path` | 否 | 相对各自成员仓的文件路径 |
| `requirements[].id` | 是 | 父级需求 ID（需求 slug 语法 `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`）；与 `member` 组合唯一；对应父完整需求落点 `<solution assets>/requirements/<REQ-id>/` |
| `requirements[].acs` | 是 | 父级 AC ID（`AC-SOLUTION-*` / `AC-CONTRACT-*`；服务父跨仓 E2E / crosswalk，**不写入成员卡 acs**）；必须是定义源产品事实的 AC 定义行 |
| `requirements[].member` | 是 | 必须是 members 名称 |
| `requirements[].task_slug` | 是 | 任务 slug；`[A-Za-z0-9][A-Za-z0-9._-]{0,57}`（**最长 58**，`MM-DD-` + 58 ≤ `UNIT_RE` 64）；不含 `MM-DD-` 前缀；`(member, task_slug)` 全局唯一；创建后冻结 |
| `requirements[].requirement_root` | 是 | 成员项目根相对路径（如 `product/requirements/<task_slug>`）；引用成员仓 `跨仓子需求` 落点（须在 `<member assets_root>/requirements/` 下且末段 == `task_slug`）；**旧 `scope` 已废弃**（残留含空值行 ⇒ `solution check` FAIL code `scope_deprecated`；行级回填由 `atlas solution requirement create --apply` 完成） |
| `requirements[].assignee` | 否 | 可选；缺省 = 成员 `.atlas/.developer` |
| `requirements[].case_ids` | 否 | 父仓跨仓 E2E 的**需求级选择器**，逗号/顿号分隔；用例 ID 文法见 `rings/e2e/reference.md` §5.3。同一 `requirement.id` 最多一行携带；不得与 `cross_repo_e2e` 同时出现 |
| `requirements[].cross_repo_e2e` | 否 | 唯一合法值 `none`；只允许**单成员需求**用它声明「没有跨仓 E2E」。同一 `requirement.id` 最多一行携带 |

**父仓跨仓 E2E 选择器口径**（RFC-20261108-02 一期）：

- **多成员需求**（同一 `requirement.id` 出现 ≥2 个 `member` 行）**必须**给 `case_ids`；写 `cross_repo_e2e: none` 或两者皆无 ⇒ `solution check` FAIL。
- **单成员需求** `case_ids` 或 `cross_repo_e2e: none` 二选一；两者皆无 ⇒ `solution check` FAIL。
- `case_ids` 是唯一选例真相；索引的 `需求` / `关联AC` 列只做追溯与人读。
- `关联AC` 一格可写多值（分隔符 `、` / `,` / `，`，逐 token 去首尾空白、逐 token 判 `AC-<CODE>-NNN`）；父仓 AC 挂靠统计按 token 拆分后求交（RFC-20261111-03 §1.6）。
- 父仓资产落点与入口见 `rings/e2e/reference.md` §10.1；`atlas solution e2e init` 幂等补 `e2e-index.md` 骨架，`--migrate` 为存量用例批量补 `成员依赖:`。

**跨仓子需求落点**（`RFC-20261222-02`）：成员仓 `<member assets_root>/requirements/<task_slug>/` 是成员那份需求的唯一正文源，`requirement.md` 写 `**类型**：跨仓子需求` + `**状态**`（四态）+ `**跨仓来源**：<solution>#<REQ-id>`（放在整个 `fact_snapshot` 段之后），`items.md` 四列表；父仓 `requirements[].requirement_root` 引用该成员项目根相对路径。成员卡 `acs` 从成员需求内容（`requirement.md` 正文 + `items.md` 原文列）命中成员仓已知域级 AC 推导（如 `AC-WEB-001`，≥1 fail-closed；父 `AC-SOLUTION-*` 只服务父跨仓 E2E / crosswalk，不写成成员卡 acs）。父仓完整需求落 `<solution assets>/requirements/<REQ-id>/`（初始需求）；solution 根不建 `.atlas/tasks`，`atlas workflow plan`/`run` 在 solution 根显式拒绝。`solution check` 新语义 FAIL code：`requirement_root_missing` / `requirement_root_invalid` / `scope_deprecated` / `requirement_id_invalid` / `task_slug_invalid` / `task_slug_duplicate` / `requirement_type_invalid` / `requirement_source_mismatch` / `parent_requirement_missing` / `parent_requirement_invalid`；父落点候选给 `awaiting_confirmation` WARN（入 `warnings[]`）。

模板：`templates/atlas.solution.yaml`（字段样板；运行期解析以本契约为准，模板不参与判定）。

默认模式与 RFC 一致：Phase 1 只接受 `federated`；Phase 2 交付后，绿地项目（无成员资产）恢复默认 `unified`，已有成员资产仍默认 `federated`，`--mode` 可覆盖。

## 3. 命令（Phase 1）

```bash
atlas solution init --name <名> --member <名>=<路径> [--member ...]  # 一次创建 solution 层（清单 / 锁 / 骨架，不迁移成员资产）
atlas solution adopt [--name <名>] [--member <名>=<路径> ...]        # 识别已有成员资产
atlas solution status                                               # 只读聚合
atlas solution diff                                                 # 只读对账：成员相对锁的提交/改动
atlas solution check [--strict]                                     # 默认 WARN（AC 定义行默认 FAIL）；--strict = CI 门禁
atlas solution check --fix-acs [--apply]                            # dry-run 列出悬空 AC；--apply 行级保字节写回后重跑 gate
atlas solution check --lenient                                      # 开发早期放宽：成员工作区缺席记 SKIP（仓内有封条即拒绝执行）
atlas solution check --allow-unverifiable-chain                     # 窄开关：只把「提交对象本地缺失」的 definition_commit_unverifiable 降 WARN
atlas solution migrate --to 2 [--definition-path <路径>]              # 清单 v1 → v2：只补缺，不自动 lock
atlas solution migrate --check-members                              # 只读：逐成员打印卡片 git add -f（active 与 archive）
atlas solution lock --update                                        # 人工刷新锁（拒绝 detached HEAD）
atlas solution requirement create --id <REQ> (--text <正文>|--from-file <文件>) --member <name>=@<文件>|<文本> [--member ...] [--title <标题>] [--dry-run|--apply]  # 父/成员落点 + 清单行级回填（默认 dry-run）
atlas solution requirement change --requirement <REQ> --id <CHG-YYYYMMDD-NN> (--text <正文>|--from-file <文件>) --related <REQ>#R-NN [--stage prod|integration|test] [--member-ref <member>=<ref> ...] [--dry-run|--apply]  # 父需求变更节点（source.mode=solution；默认 dry-run）
atlas solution requirement bug --requirement <REQ> --id <BUG-YYYYMMDD-NN> (--text <正文>|--from-file <文件>) --related <REQ>#R-NN [--stage prod|integration|test] [--member-ref <member>=<ref> ...] [--dry-run|--apply]  # 父需求缺陷节点（source.mode=solution；默认 dry-run）
atlas solution requirement close --requirement <REQ> --id <CHG-YYYYMMDD-NN|BUG-YYYYMMDD-NN> [--dry-run|--apply]  # 核验回推与 base 重写（RFC-20261228-01）并推进已收口
atlas solution task create --requirement <REQ> [--dry-run|--apply]   # 父级需求 → 成员任务卡（requirement 模式；旧跨仓卡 action=migrate）
atlas solution task status [--requirement <REQ>]                     # 只读对账（含 member_acs / requirement_root / legacy_missing_root / member_onboarding）
```

- `init` / `adopt` 写清单前执行 `git ls-files -s`：成员路径已被父仓跟踪（普通文件或 `160000` gitlink）直接拒绝，并给出 `git rm --cached` / 移除 `.gitmodules` 的修复指引；不再降级为 WARN。
- `init` 只在成员齐全且都不在 detached HEAD 时自动写入首版锁；成员未 clone 时暂不写，避免 `head: null` 的假锁。
- `adopt` 不移动、不复制成员资产；推荐在各成员仓先运行 `atlas init`，再从父仓自动识别直属子目录中「Git 仓 + Atlas 资产」的成员。显式 `--member name=path` 列出全部成员时不做自动识别，也不改变 `assets: member`；未初始化的成员会收到 WARN，补齐后运行 `atlas solution check`。首锁条件与 `init` 相同。
- `diff` 只读对账：按成员输出自锁以来的 commit / diffstat、已暂存 / 未暂存 / 工作区改动；锁中 commit 不在本地时显式提示先 fetch。
- `check` 的 manifest schema / 路径逃逸是输入错误（exit 2）；默认模式下成员非 git、被 ignore、被跟踪/gitlink、锁漂移、产品事实骨架未补齐 ⇒ WARN。
- **成员就绪两档**（2026-12-14，`RFC-20261214-02` R6b）：`未装线束`（该成员仓没跑 `atlas init`）/ `已装线束·未开户`（有 `atlas.config.yaml` 或 `.atlas/`，但没有 `<该成员自己的资产根>/facts/facts.md` 或结构事实）。**资产根必须读成员自己的 `atlas.config.yaml`，不得写死 `product/`**——自定义资产根的已开户成员会被误判成未开户。判据单源 = `_support/solution.py::member_onboarding`（三态 `none` / `partial` / `done`，与 `extensions/pi.ts` 的 `Onboarding` 同口径）。
- `check --strict` 把以下升为 `FAIL` 并返回 exit 1：锁缺失、锁未被父仓跟踪或与父仓 `HEAD` 不一致、锁↔清单 `url/path` 不一致、成员 dirty 或 dirty 无法判断、缺 URL、成员/契约版本漂移；`requirements[].acs` 引用方案产品事实中不存在的 AC 定义行**默认即 FAIL**（宽限旗标 `--allow-dangling-acs` 已于 0.5.0 移除；产品事实缺失 / 路径不匹配 / 零定义共用空集 guard ⇒ FAIL，同口径）。除 AC 定义行外，其余默认仍为 WARN。采纳仓不跑 `solution check --strict` 就等于没有这道门（最小 CI 样例见 §5.1）。
- `--lenient` 只放宽「成员工作区缺席」一项（记 `SKIP`，`member_workspace_absent`）；仓内存在任一封条（`<assets_root>/reviews/apply/**/*.seal.json`）即**拒绝执行**（exit 2，首行 `[FAIL] --lenient 仅限无封条`）。只有锁、没有封条时（fresh clone）允许执行。
- `migrate --to 2` 只补缺（`definition` / `acceptance_cutover` / `min_atlas`，以及产品事实 front matter 的 `prd_version` / `prd_schema`），已有字段一律不动，**不自动 `lock`**；B-0 的 `definition.path` 白名单只接受 `<assets_root>/facts/solution-facts.md`，非默认名 ⇒ 拒绝且不写任何文件。`--check-members` 只读打印逐成员卡片的 `git add -f` 命令（含 archive 实际路径）。
- `requirement create` 默认 dry-run、`--apply` 才写：宽松读清单（`parse_manifest_text`，跳过 `validate_manifest`）定位该 `id` 全部成员行；写父完整需求落点（初始需求/候选）与成员 `跨仓子需求` 落点（候选、`跨仓来源: <solution>#<REQ-id>`）；`atlas.solution.yaml` 按 `(id, member)` 行级保字节回填 `requirement_root`（`scope:` 恰 1 条原位替换；无 scope 则唯一 `task_slug:` 后插入）；落点已存在且合法但清单缺 root ⇒ `action=backfill` 不覆写落点；输出提交顺序：成员提交落点 → 父提交完整需求/清单 → `solution check`（非 strict）→ `lock --update` 并提交锁 → `check --strict`。
- `task create` 默认 dry-run，`--apply` 才写成员 `.atlas/tasks`：父/成员落点状态须 ∈ {已确认, 已拆}（门 A）；成员卡 `acs` 从成员需求 content（需在成员正文/条目点名成员仓已知域级 AC，≥1 fail-closed；父 AC-SOLUTION-* 不进卡）；新卡走 requirement 模式（`requirement_root` + `meta.solution/requirement/member` + `assignee` 原子写）；旧活跃成员卡（`meta.solution`、无 `requirement_root`）`--apply` 原地 `action=migrate`（task.json merge 只增 root/更新 acs/affected_domains、prd 仅 §1 局部替换 + ATLAS/Confirmed AC 行定向同步、不删卡；父仓已有封条时预览和写入均拒绝自动迁移，保留原卡与封条供维护者审查，重锚不能解除限制）；不写代码/资产/产品事实，不自动 commit；提交前按 `card_tracking_commands` 口径 `git add -f`。
- `commit` 入口保留给 Phase 2；Phase 1 调用时显式报「未交付」。
- **`adopt` / `init` 交尾**（2026-12-14，`RFC-20261214-02` R6a）：成功后在 stdout 打印固定摘要——父仓持有什么、成员持有什么、两类预期提醒（`未装线束` / `已装线束·未开户`）、三条下一步命令。文案单源在本节，`scripts/atlas_solution.py` 只渲染（`render_adopt_epilogue`）；`--json` 形态不打印。

### 3.1 已交付 vs 本次新增（`[Unreleased]`）

| 能力 | 状态 |
|---|---|
| `init` / `adopt` / `status` / `check` / `lock` / `task`（federated） | Phase 1 已交付（2026-11-04/05） |
| `members[].url`、scheme 白名单、内嵌凭据拒绝 | 本次新增，未发布 |
| 锁被父仓跟踪 / 与 HEAD 一致、锁↔清单 url/path 对账、dirty 判据、detached 拒绝 | 本次新增，未发布 |
| `solution diff`（成员相对锁的提交 / diffstat / 工作区对账） | 本次新增，未发布 |
| `check --strict`（CI 门禁，`overall=FAIL` → exit 1） | 本次新增，未发布 |

## 4. 父级产品事实

- `facts.md` 是产品级需求源；`solution-facts.md` 是跨仓域级产品事实，必须按 `templates/facts/domain.md` 完整形态落盘：`domain: solution`、`domain_code: SOLUTION`、`AC-SOLUTION-NNN`（三位）、FN/R/AC、§五三列 AC 表、结构类 AC 清单；`facts.md` §五列出 `solution`，README 追溯行 7 列且计数一致。
- `validate_facts` 对能证明是原样骨架的 `solution-facts.md` 报 WARN，不将它计作已填写的域。**域级与全局两个判定相互独立**（2026-12-14，`RFC-20261214-02` R1）：域级填掉之后，全局骨架的豁免不随之消失，否则首次填写那一刻产品事实门会转红、报「缺必填章节」。全局判定不依赖锁（`product` / `date` 取自文件自身 front matter）。
- **骨架判据 = 「无实质内容」，不是「逐字节相等」**（同 R1 / 评审 A-6）：不含任何 FN / R / AC 编号，且归一化（CRLF、行尾空白、纯 HTML 注释）后等于任一已知骨架形态。改 `status`、去尾空格、加注释仍算骨架；正文任何增删改都转红。
- **全局骨架豁免跨越 `lock --update`**（2026-12-15 补，残留 ②）：定义源填成真实产品事实并重锁后，锁里的骨架指纹消失，但全局 `facts.md` 若仍是骨架，豁免**必须继续成立**——否则文档写的下一步（`lock --update`）正好把门打红。判据不依赖锁里是否还有骨架指纹。
- **无首锁时的骨架识别**（同 R3）：成员仓没提交、`init`/`adopt` 不写首锁时，只要「工作树无锁 ∧ 该仓任何分支历史都无锁 ∧ 清单 v2 且 `definition` 指默认落点 ∧ 文件等于按自身 front matter 重算的骨架 ∧ 非 shallow clone」五条同时成立，仍认作骨架；否则按普通产品事实校验。
- **全局骨架的 §五 域列带反引号**（同 R2）：`| \`solution\` |` 是 `DOMAIN_SLUG` 认得出的形态。旧形态（不带反引号）继续识别，兼容期到 2027-06-30（`.atlas/deferred.json` 登记）。**改渲染器必须与 `validate_facts` 的 `extra` 判据同批落刀**——反引号会让 `solution` 被识别成「已列」，而域级骨架已从磁盘域列表移除，不豁免就报「清单多=['solution']」。
- **首次填写**：保留 `domain: solution`、`domain_code: SOLUTION` 和 `prd_version: 1`，填写真实内容、同步全局 §五 与追溯总表，提交产品事实后执行 `atlas solution lock --update`，再提交锁。即使空骨架已提交并刷新过锁，首次填写也不需要评审号。路径变更、版本变化、日期倒退或结构降档不享受此例外。
-产品事实 front matter 的整数 `prd_version` 表示身份（递增），`prd_schema` 表示结构档位；`init` 取域模板的初值（当前 1 / 2），`migrate` 对缺失的 `prd_version` 补 1、`prd_schema` 补 2。
- `prd_schema` 只支持 2：声明低于 2（含未写，按 1）⇒ `prd_schema_too_low` FAIL，高于 2 ⇒ `prd_schema_unsupported` FAIL；判据只读 front matter 的声明。`prd_schema: 2` 的 Assumptions 表**必须**含 `证据状态` / `证据指针` 两列，缺列 ⇒ `evidence_columns_missing` FAIL。无 Assumptions 表（写「无」或开户最小集整节缺席）不判缺列。

## 5. 跨仓契约锁

- 锁是**可复现基线**：必须被父仓 Git 跟踪，且与父仓 `HEAD` 一致；`check --strict` 以此作为 CI 判据。
- `lock --update` 记录成员 `url / path / branch / head(commit)`、member `_meta.json.baseline` 与契约文件 `sha256`。成员处于 detached HEAD（`branch` 为 `HEAD`）时**拒绝写入**，避免锁里出现不可复现的分支名。
- 锁与清单必须一致：`path` 完全一致；`url` 完全一致（两边都空 ⇒ `--strict` FAIL）。旧锁缺少 `url` 时需重新 `lock --update` 并提交。
- 成员工作区 dirty，或无法判断（`git status` 失败）⇒ `--strict` FAIL；默认 `check` 只 WARN。
- 默认 `check` 只对漂移发 WARN，不判断语义兼容；跨仓契约的语义兼容归人工/独立评审。
- 成员内部改动不改变 solution 根 `git status`；Phase 2 的 baseline/freshness 必须把成员 HEAD + dirty 纳入。
- 审查封口的逐树绑定（`RFC-20261223-04`：显式 `--tree` / `members[].path`）只作用于 review/verify/finish/progress 的**内容封口**，不是 Phase 2 的 baseline/freshness 语义；成员 HEAD+dirty 的锁/新鲜度仍按 Phase 2 边界处理。
- URL 安全：只接受 `http/https/ssh/git/file` 或 `user@host:path`；http(s) userinfo、任意形式的密码、token/签名查询参数一律拒绝写入清单与锁（避免凭据落盘）。
- 父仓只存清单、锁与父级产品事实/骨架；成员代码与成员产品事实资产留在成员仓，不迁移；父仓仅窄写成员任务卡与成员 `requirements/<task_slug>/`（`unified` 属 Phase 2，`import`/`export` 属 Phase 3）。
- `--allow-unverifiable-chain` 是**窄开关**：只把「锁里声明的 `definition.commit` 提交对象在本地缺失」这一类 `definition_commit_unverifiable` 降为 WARN；不降「已首次刷新后又被改回 null」，也不复用 `--lenient`。
- 锁版本：v1 清单写 `schema_version: 1`；v2 清单首次 `lock --update` 写 `2`（`LOCK_SCHEMA_VERSION`，以清单 v2 为准，与 `init` 的 `reader_version` 分支在 0.3.x/0.4.0 上等价）。
- **定义源锁**（v2）：锁 `definition` 记录 `domain / path / prd_version / prd_schema / prd_date / sha256 / blob / commit`；`sha256` 按 CRLF 归一后计算，`blob` 为 `git hash-object` 结果。原始骨架额外保存 `skeleton_sha256`，首次填写后移除。旧锁按方案名、日期和域模板复算；内容、已提交的文件或锁历史无法证明是同一骨架时，仍执行正常变更检查。
- **`definition.commit` 首刷语义**：`init` 首锁 `commit: null` 合法，`check` 只报 `definition_commit_pending` WARN；`lock --update` 在定义源已入库后写入真实 commit。此后 `commit` 再为 null ⇒ `definition_commit_unverifiable` FAIL，不得落 WARN。判据扫**锁文件的完整历史**（`git log -m --full-history --format=%H HEAD -- atlas.solution.lock.json`），必须同时带 `--full-history` 与 `-m`，否则 merge 会漏掉历史非 null 提交。残余：force-push 抹掉那条提交后主判据也看不见，只剩 `acceptance_cutover != null` 能兜。
- **`definition_source_missing`**（2026-12-14，`RFC-20261214-02` R4）：定义源文件不存在。`lock --update` 与任何读取定义源的路径都先判存在性——旧实现会把它报成 `prd_date_missing`（front matter 缺 date），把人指向错误方向。脏检查遇 git 状态 `D` 同样报「定义源被删除」并给出 `git checkout -- <路径>`。
- **`definition_unbound`**：清单 v2 + 锁 `schema_version: 2` 而 `definition` 缺失或为 `null` ⇒ FAIL；v2 清单 + 锁 1 是 B-0 的合法中间态，不判。修复只能在 0.3.x 跑 `migrate --to 2` 补齐。
- **`acceptance_cutover` 一致性**：`init` 首锁刻意不写 cutover（避免「快速正向」把刚建的仓判成已刷新）；首次 `lock --update` 起清单与锁都写。已刷新后任一侧有值且两侧不等 ⇒ `acceptance_cutover_mismatch` FAIL（该码为本批补的命名）。
- 风险：成员目录是 untracked。在 solution 根执行 `git clean -ffdx` 会删除整个成员工作区及未提交改动；不要把它当作安全清理命令。
- 路径安全：`members[].path` 逃逸根目录直接输入错误；成员 symlink 指向根外时，契约文件哈希返回 `missing`，**不读取根外文件**。

### 5.1 CI 按锁还原（父仓只存清单与锁）

CI 不依赖任何自动还原命令：按 `atlas.solution.lock.json` 逐成员 clone + checkout，再跑 strict。

```bash
set -euo pipefail
git clone <solution-repo> solution
cd solution
git checkout <parent-ref>          # 回滚时切到目标父仓 commit，锁随之还原

node -e '
const fs = require("fs"), cp = require("child_process");
const lock = JSON.parse(fs.readFileSync("atlas.solution.lock.json", "utf8"));
for (const m of lock.members) {
  if (!m.url || !m.head) throw new Error(`成员 ${m.name} 缺少 url/head`);
  if (!fs.existsSync(m.path)) cp.execFileSync("git", ["clone", "--", m.url, m.path], { stdio: "inherit" });
  cp.execFileSync("git", ["-C", m.path, "fetch", "--all", "--prune"], { stdio: "inherit" });
  cp.execFileSync("git", ["-C", m.path, "-c", "advice.detachedHead=false", "checkout", "--detach", m.head], { stdio: "inherit" });
}
'
atlas solution check --strict
```

- 该 checkout 是 detached HEAD，仅用于 CI / 回滚。`check --strict` 只在成员工作区干净且 HEAD 等于锁定提交时允许这种检出方式，其他命名分支仍按分支漂移处理。日常开发和刷新锁时使用成员仓自己的分支。
- 锁必须随父仓提交；`check --strict` 会校验锁与父仓 `HEAD` 一致。
- 锁中 commit 不在本地时，先对相应成员 `fetch`。

## 6. Phase 2/3/4 边界（显式盲区）

- `unified`（Phase 2）：solution 拥有唯一资产集、成员只提供代码根；需要 baseline v2 + 成员 SHA 向量 + 多根 freshness / impact / closeout。
- `solution_commit --member`（Phase 2）：按成员仓提交代码。
- `import` / `export`（Phase 3）：成员资产迁移；旧源删除，历史归 git。
- solution 根不创建 `.atlas/tasks`（成员各自持有）；`atlas workflow plan`/`run` 在检测到 solution 根（存在 `atlas.solution.yaml`）时显式拒绝（exit 2，指引 `atlas solution task create --requirement <REQ> --apply`）；`check` 若发现 `.atlas/config.yaml`，只做成员 `path` 文本校验（不校验 `git: true`）。
- Phase 4（可选增强）：多 host / `targets[]`、跨仓影响面与代码图谱、成员拆分导出、更多宿主集成；不在当前 Phase 1–3 的交付范围。
- 自动领取/自动启动不在本层：`task create` 只创建任务卡；成员仍需 `atlas workflow dispatch` 选择任务。
- 父级窄写边界 = 成员 `.atlas/tasks`（任务卡/指针/context）+ 成员 `requirements/<task_slug>/`（`跨仓子需求` 落点）；不写成员产品事实/代码。
- **父需求增量与文档面回推（`RFC-20261228-02`）**：solution 根仍不建 `.atlas/tasks`、`atlas workflow plan`/`run` 仍显式拒绝（exit 2）；父需求增量落 `<solution assets>/requirements/<REQ-id>/{changes,bugs}/<ID>/`（复用 `bootstrap_defect`，`record.json` 使用 `source.mode="solution"`，仅在合法 federated solution 根允许以非空 `documents[]` 替代 `implementation_files`，且 `atlas.solution.yaml` 仅 `action="confirmed"` 防写坏 YAML）。`solution check` 校验 `requirements[]` 已登记父需求的增量谱系与台账（新增 FAIL `parent_increment_invalid` / `parent_increment_record_invalid` 同步阻断 `lock --update`；WARN `parent_increment_open` / `legacy-material`）。
- **升级须知（0.7.0，`RFC-20261222-02`）**：`requirements[].scope` 退役、`requirement_root` 运行期必填；`id`/`task_slug` 收紧（`task_slug` ≤58）且 `(member,task_slug)` 唯一；旧清单先跑 `atlas solution requirement create --id <REQ> ... --apply` 写父/成员落点并回填清单（旧清单先修 `id`/`task_slug` 合法化）→ 成员提交落点 → 父提交清单 → `solution check`（非 strict）→ `lock --update`（先做只读新语义校验，FAIL 拒写锁）并提交锁 → `check --strict`；父/成员落点置 `已确认` 后 `atlas solution task create --requirement <REQ> --apply` 建卡/迁移旧卡；`requirements_digest` 五键不变（不含 root/scope），改 `id` 走 `lock --update`。

### 6.1 父仓只读聚合视图（二期，2026-11-08，`RFC-20261108-02`）

- 入口：`atlas solution e2e status [--requirement <id>] [--json] [--snapshot]`；输出父仓跨仓用例 + 成员本地 E2E 摘要，不接管成员执行。
- 成员 `review_state` 按**成员根**重算（成员自己的 `repo_provenance` / `review_fingerprint`），**只读不落盘**；禁止写回成员账本/索引。
- 父仓用例 `review_state` 用父仓根 + `solution_root=True`：无 run-time `prov` ⇒ `stale`；单仓控制台既有分支不变（无 prov ⇒ `legacy`）。
- 父仓用例 `成员依赖` 必填（缺失 ⇒ `validate_e2e_index` 父仓模式 FAIL）；`成员依赖:` 与字面量 `[]` 归一为空列表；`--migrate` 只生成冒号留空形态。
- `--snapshot` 是唯一写动作，只落 `<assets_root>/e2e/reviews/aggregate/`（保留名）；聚合报告不是成员状态的第二份账本。
- 控制台逐条只读聚合（2026-11-09）：`atlas console --root <solution>` 的 `/api/cases` 增加 `scope` / `members[]` / `conflicts[]`；成员用例按 `成员名:用例ID` 复合键分组展示，跨成员同名 ID 不改本地 ID、不合并，冲突显式列出。父仓不复制成员用例正文、不代跑、不回写成员索引/账本；执行与评审回成员仓控制台，`/api/run` 与 `/api/submit` 对成员复合键 409。成员分区另给成员控制台入口链接与可直接复制的启动命令（端口 = 父仓端口 + 1 + 清单序号，确定性推导、不探测），执行与评审仍由成员进程完成。父仓控制台启动时按同一推导自动拉起成员控制台（`--no-spawn` 关闭）：已响应的成员控制台复用且退出不回收，被其它进程占用则跳过并披露原因、不抢占，未就绪如实报失败并附日志尾部，正常退出/信号时只回收自己拉起的子进程；自动拉起不转发请求，不接管执行与回写。无本地 E2E 索引（成员状态非 `ok`）的成员不拉起控制台，端口按序号保留，页面保留该成员行并标明未启动控制台、不给入口链接。`/` 为普通仓根时行为不变。

## 7. 相关契约

- 布局：`shared/layout.md`
- 技术栈画像：`shared/stack-profile.md`
- 门登记：`shared/gates.md`
- 单一真相源迁移纪律：`shared/single-source.md`
