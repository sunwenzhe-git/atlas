# REVIEW-20261223-05-b · 回推冲突降噪与稳定锚（B 路独立评审 r1）

- **对象**：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（r1）
- **结论**：**修后通过**（C1–C4 修净、M1–M8 处置并补进 §3 改动面后可通过；按现文直接落刀不通过）
- **评审方式**：只读独立评审，不改文件

---

## Critical

- **C1（迁移实为「重跑 + 重签」，会硬阻断 finish）**：旧记录指纹含 `.atlas/tasks/**` 或落点产物时，新口径下 `source.sha256` 必变；`atlas_bug.run` 的 applied 短路要求 sha 相等，重分析后新 adapter 冲突 ID 不同 ⇒ `applied` 降 `needs_decision`，verify 不能代签 ⇒ `validate_backflow` 返回 pending ⇒ finish 阻断。建议做「等价换算」：旧 `implementation_files` 按同一排除前缀过滤后与新快照逐项全等 ⇒ 直接换新 `source`、不重建冲突、不降级，并补 M 钉与升级须知。
- **C2（漏 `tests/test_bug_workflow_integration.py` 手工指纹）**：`:133` / `:315` / `:750` 三处用 `source_snapshot` 手建 `record.source`；`:750` 把 `requirement.md` 当实现文件，靠 `legacy_implementation_artifacts` 救助口才通过。新前缀排除无条件生效会绕过救助口 ⇒ 该用例落刀即红。RFC §3 未列测试文件，且未设计 legacy 救助口与新排除的交互。
- **C3（M387–M389 未登记到派生源）**：`scripts/ledger_snapshot.py:172-188` 只从 `tests/` 的钉子字面派生；若只写 `shared/gates.md`，派生上限仍 M364。若写进 tests docstring，派生上限变 M389，`docs/map/gates.md:64/:89` 两处 `〔数:变异编号上限=M364〕` 锚随即漂红。RFC §3 未列。
- **C4（与在飞 RFC-04 同函数签名叠加）**：RFC-04 也给 `source_snapshot`/`_raw_entries` 增 `trees` 参数并改 `validate_backflow:964`、`atlas_bug.py:434/492/497`。两批先后落刀会静默覆盖对方过滤语义。需约定叠加签名与落地顺序，并在 §4.2 写明落刀后重跑 M382 与 M388。

## Major

- **M1**：只用 3 个合成字面量，未用 issue #118 的 47 条真实冲突做回放；根因 1 的「关闭」不可判据。建议把 47 条做成固定表，设「47 → ≤1 adapter + N 强锚」门槛。
- **M2**：`error` 正则 `[A-Z]{2,}_[A-Z0-9_]+`（`bug_backflow.py:40`）是同级噪声（命中 `COLOR_RED`、`MAX_RETRY`、`HTTP_OK` 等）却保留为强锚；与「噪声几乎全来自样式/键名」的论断冲突。
- **M3**：同 ID 已 resolved 冲突在重分析时被 `merged[item["id"]] = dict(item)`（`atlas_bug.py:498-502`）无条件覆盖回 open；source 未变而被迫重分析（如只改 `--root-cause`）会重开 adapter 冲突，破坏「一次签字」。
- **M4**：`shared/gates.md:66` 只补「查什么」，漏登放松面（不查纯新增弱标识符、不查流程产物/落点子树 diff、`old_sha256` 二选一口径）。
- **M5**：schema 去掉 `decisions.old` 的 `minLength` 后，`tests/test_bug_record_schema.py:17-46` 只对账键集/枚举，无守恒断言；建议扩既有用例断言 schema 与 runtime 两侧。
- **M6**：`unsupported` 判定在排除之前算（`bug_backflow.py:308-313`），被排除路径里的 symlink/gitlink 仍会硬失败；应先过滤再判 `obj_type`。
- **M7**：旧 RFC-20261125-03 §4 第 2 条「改接口字段未改 PRD」被本 RFC 实质收窄，旧正文未标「已收窄」；应补一行指针并考虑 `DESIGN.md` §12 决策行。
- **M8**：改 `_support/`/`templates/`/`shared/gates.md` 触装配面，installer golden 未列进 §4.3 验证命令。

## Minor

- m1 锚点不准：adapter reason 拼 `executable_file` 实际在 `bug_backflow.py:552-553`。
- m2 M389 把两个独立注入（无版本直接返回 / old 非空强制）合成一个钉；应拆 M389/M390 或写明顺序两次注入。
- m3 `test_executable_change_with_identifier_conflict_has_generic_pending` 扩成端到端后名实不符；不要改名（会改 collected 节点），加注释。
- m4 `bug_backflow.py:617` 行文案固定「缺陷回推」，需求变更也这么写；顺手按类型取词。
- m5 `bug_backflow.py:616` 的 `## 变更记录` 标题搜索未剥围栏；无 frontmatter 文档扩面后会被代码块里的示例标题误定位。
- m6 `docs/map/cli.md:21` 与 `:22` 两处行数锚（`bug_backflow.py`、`bug_record.py`）都会漂。
- m7 旧顶层（base 即落点）节点前缀等于整个谱系 base，会连带排除同级 `changes/`、`bugs/` 子节点文件；口径应写明。
- m8 RFC 末尾「后续需要独立用例」「若未来出现…再按…升格」会被后置登记门扫到；同行需 `DEF-` 或改入观察室。

## 逐问速答

- 五点与根因一一对应；无一条属过度设计；2.1 是放松判据的产品决策，建议独立提交/独立钉便于回滚；2.4 哈希放宽是唯一扩大授权面的改动，需在门册与评审记录写清。
- 复用既有测试节点可接受；代价是缺新增反例用例（见 M1/M2）。
- schema 只需动 `decisions.items.old` 一处；缺守恒断言（M5）。
- 门册/地图/CHANGELOG 不齐：漏 `docs/map/gates.md` 两处上限锚、`docs/map/cli.md` 两处行数锚、installer golden、M 字面落 tests；**不应新增门**，但行 66 必须写「不查什么」。
- 兼容问题不是 §11，而是会阻断 finish 且要重签（C1）。
- §5「未采纳」在 `proposals/` 合规；冒头后置措辞需 `DEF-` 或观察室。
