# ANALYSIS-20261205-07：Kubernetes 架构可迁移件评估（升级漂移清单 + 多平台自检遍历）

> 状态：**已双评（2026-12-05 两路独立对抗评审，修后通过）· 已拍板 · 已落刀（`RFC-20261205-03`）**
> 来源：用户 2026-12-05 提问「Kubernetes 的全套架构对我们 atlas 有帮助吗？」；本备忘只评估**机制抽象**，不逐字照搬 K8s。
> 口径：K8s 侧为机制层口径（`managedFields` / `last-applied` / `kubectl diff` / conformance 套件），**非某版本源码逐行取证**；Atlas 侧锚点均为本会话实读。
> 关联：`DESIGN.md:553`（D92 ③ 副本内容抽检「留待独立 RFC」）、`duty-review/QUEUE.md:79`（副本侧篡改复算缺口观察行）、`proposals/ANALYSIS-20261129-01-assembly-copies-freshness-mechanism.md` §3.5、`README.md:200`、`install.py`、`scripts/pkg_digest.py`、`scripts/atlas_check.py`、`scripts/backflow.py`、`patches/project-wiring/apply-wiring.py`。

---

## 0. 一句话结论

K8s 全套架构**不抄**；两个抽象件值得借，但双评后形态都收窄了：

- **件 A（升级前副本漂移清单）**：**立项成立**。Atlas 已有 `.atlas/MANIFEST.json` 逐文件基线，但 `--update` 在整包 `rm -rf` 前从不拿它与副本现状比对；默认接线后 `.atlas/*` 被 `.gitignore` 忽略，连脏树 WARN 都不会出现。这是 D92 ③ 明示的「独立 RFC」唯一许可路径。
- **件 B（多平台自检遍历）**：**降级为顺手件**，并入 A 批次。真正缺口只有一处：安装自检只验 `platform_dirs[0]`（`install.py:922-934`）；「三平台字节一致」由同源 `cp_r` 构造保证，单独立 conformance 套件属同义反复。

---

## 1. 病灶与 Atlas 对应面

### 1.1 件 A：升级会覆盖副本侧手改，默认形下连 WARN 都没有

**现行链路（实读）**

1. `.atlas/` 白名单子目录整包刷新：`install.py:545-558` 先 `rm -rf` 每个 `pkg_dirs`，再 `cp_r`；`cp_r` 自身也是「目标存在即 `shutil.rmtree(dst)`」——`install.py:111-115`。
2. skill 副本同样先删后拷：`install.py:609-620`。
3. 安装器落两份戳：`.atlas/VERSION`（摘要）与 `.atlas/MANIFEST.json`（`{digest, files: {rel_posix: sha256}}`，`scripts/pkg_digest.py:145-160`、`:168-185`，写序先 MANIFEST 后 VERSION）。
4. `--update` 的脏树守卫只读 `git status --porcelain` 的 `.atlas/` 与 `AGENTS.md`：
   - 已跟踪且未提交 ⇒ 拒绝（`install.py:401-411`）；
   - 未跟踪（且未被 ignore）⇒ WARN 放行（`install.py:412-428`），随后照常 `rm -rf`。
5. 采纳仓默认接线（`.gitignore` 已存在且用户未写自己的 `.atlas` 规则时）把 `.atlas/*` 写进 `.gitignore`，只保留 `tasks/` 与 `spec/`：`patches/project-wiring/apply-wiring.py:148-150`、`:167-193`。
   ⇒ `.atlas/shared/`、`.atlas/scripts/`、`.atlas/validators/` 等**默认被 git 忽略**，`git status --porcelain` 根本不列它们（双评更正：不是「一条笼统 WARN」，是**零信号**）。

**结论**：默认采纳仓形态下，`.atlas/scripts/*.py` 或 `.atlas/shared/*.md` 的手改，升级时：
- 不会被拒；
- 不产生任何 git 脏树提示；
- 随后被 `rm -rf` 无痕覆盖。

这正是 K8s「升级前先 diff 出本地漂移、而不是直接覆盖」的对应缺口。

**在案证据（不是本备忘新造）**

- `DESIGN.md:553` D92 ③ 原文：给装配版本门加副本内容抽检「未立案就上判据 ⇒ 回灌批在路即 WARN 风暴，**留待独立 RFC**」。
- `QUEUE.md:79`：`.atlas/MANIFEST.json` 基线从不与副本现状比对，副本被手改时门仍报 ok，完全无声；升室判据 = 「副本手改导致行为错位且对账门报 ok」实证。该行同时明记 v3 案「当日手工移植」即此形态（`duty-review/bugs.md` 安装与装配段）。
- `ANALYSIS-20261129-01` §3.5 把同一缺口登记为「第五静默态」，修法备注 = 「对白名单子目录 rglob+sha256 对照基线，cheap 口径同档」。

**为什么现有守卫不够**（三条互不替代）

1. git 脏树守卫只护**已跟踪**触点；默认接线下 `.atlas/*` 被忽略，护不到。
2. `--update` 的摘要 WARN 是**目录级双摘要**，即使触发也只能说「不一致」，不能指名「哪个文件被改」。
3. `atlas check` 的「装配版本」门只重算**源包**摘要（`atlas_check.py:809-817`），不读副本现状，所以升级前、升级后都看不见副本手改。

### 1.2 件 B：安装自检只验第一个平台

**现行链路（实读）**

1. 平台探测三选：`.agents/skills`、`.claude/skills`、`.codex/skills`，全部存在则全部装配（`install.py:431-439`）。
2. 每个 skill 逐个平台「先删后拷」：`install.py:613-620`；拷贝失败经 `run()` 直接 `die(1)`（`install.py:91-101`），不存在「某平台缺文件却静默成功」。
3. 自检阶段只取 `first_platform = platform_dirs[0]`，只检查该平台的 `SKILL.md` 存在与 frontmatter name：`install.py:922-934`。
   ⇒ 第二个、第三个平台目录的副本损坏/被外部工具篡改，安装自检不会发现（拷贝当下是对的，问题在之后）。
4. 仓内测试面没有「三平台都装到了」的断言；`tests/test_install_selfcheck.py` 的真装集成用例走 `--no-skill`（F34/F54/F55），不覆盖平台拷贝。

**结论**：这是**判据面只覆盖第一个平台**的形态缺口，不是已发生事故；修法极小，但不宜扩成 suite。

### 1.3 已在 Atlas 等价、无需再借的两件

| K8s 抽象 | Atlas 现役等价物 | 结论 |
|---|---|---|
| 声明式期望态 + 清单 | `.atlas/MANIFEST.json` + `.atlas/VERSION`（`pkg_digest.stamp_file`） | 已有，不重复造 |
| 漂移检测（`kubectl diff`） | `atlas check`「装配版本」门（源包侧）+ `RFC-20261129-01` CLI banner | 已有源包侧；缺口仅在**副本侧**与**升级前**两个时点 |

---

## 2. K8s 机制拆解（只取两个抽象）

1. **managed-by + 期望态比对**：升级前用已有所有权/基线记录算出「本地改过什么」，而不是覆盖后再对账。
2. **一致性套件（conformance）**：同一组行为判据对不同平台跑，保证「装到哪都成立」。

Atlas 只借第 1 条的**时点**（覆盖前），第 2 条收窄为「自检遍历全部平台」的一条判据——因为三平台产物由同源拷贝构造，不需要外部 conformance 套件。

---

## 3. 可抄件清单与定案（双评修订）

### 3.1 件 A：升级前副本漂移清单（建议立项）

**关键修正（双评 Critical）**：`.atlas/MANIFEST.json` 由 `stamp_file` 对**源包** `SCRIPT_DIR` 生成（`pkg_digest.py:177-184`），其 `files` 含 `skills/*`（`ASSEMBLY_COVER_DIRS` 第 10 项，`pkg_digest.py:55-56`，docstring `:20-23`）；而 `.atlas` **从不装 skills**（`install.py:546-547` 只拷十个 `pkg_dirs`；skills 只进平台目录 `:613-620`）。若直接拿 `ASSEMBLY_COVER_DIRS` 扫 `.atlas`，全部 skill 键会恒判 `deleted` ⇒ **健康副本每次升级都被拒**，恰复现 D93 要防的摩擦。

**正确形态**

1. `scripts/pkg_digest.py` 新增 `copy_drift(atlas_dest, manifest_path) -> DriftReport`，**复用现有遍历器**：
   - `actual = manifest(atlas_dest)["files"]`（同一 `_assembly_files`，不写第三份遍历）；
   - `baseline = MANIFEST.json["files"]`；
   - 两侧都按「**实际装配集**」过滤：键的顶层段 ∈ `backflow.BACKFLOW_DIRS`（十个包面目录）或键 ∈ `ASSEMBLY_COVER_FILES`（`LICENSE`/`NOTICE`）；
   - 输出 `modified` / `added` / `deleted` 三类相对路径。
2. **半态与旧装配**（复用 `atlas_check.py:792-808` 的配对口径）：
   - `MANIFEST.digest` ≠ `VERSION` 首行 ⇒ `unverifiable`，WARN 放行；
   - 无 MANIFEST / 坏 JSON ⇒ `unverifiable`，WARN 放行；
   - 旧 MANIFEST 里的 `tests/*`、`skills/*` 键经上述顶层过滤自然排除，不误判 `deleted`。
3. `install.py` 在 `[1/4]` `rm -rf` **之前**调用：
   - 有漂移且无 `--force` ⇒ 逐文件列出 + `die(2)`（与出厂残留清理闸同码，语义都是「内容安全拒绝」）；
   - `--force` ⇒ WARN 列出后放行；
   - `--dry-run` ⇒ 报告并同样 `die(2)`（预测真跑；与 v1 清单守卫 `install.py:363-367` 的口径一致，不学脏树守卫的 dry-run 跳过）；
   - `unverifiable` ⇒ WARN 放行，不制造存量回归。
4. 不做自动合并：漂移是人的决定，机器只负责在覆盖前让它可见。

**覆盖边界（显式登记）**：`package.json` 被拷入 `.atlas`（`install.py:595-599`）但不在 `ASSEMBLY_COVER_FILES`，因此**不在本刀比对面**；与 `QUEUE.md:79` 次要面同族，另批处置（见 §5 拍板点 4）。

**成本**：`pkg_digest.py` ~60 行 + `install.py` ~25 行 + 测试 ~8 条（含健康零漂移、删除、半态、旧装配、dry-run）。无契约面变更，无 golden 重录；`install.py` 插行后需跑 `tests/test_map_anchors.py --fix`（`docs/map/cli.md:32` 钉着 `install.py:544` / `:785`）。

**最有力反方与回应**

- 反方 1（D93 旧裁决）：「未跟踪且已过期的副本是 npm 升级最常见形态，按不一致就拒会逼所有人 `--force`」。
  - 回应：比的是**副本现状 vs 副本自己的 MANIFEST 装配子集**，不是「副本 vs 源包」。未手改的旧副本基线自洽 ⇒ 零漂移 ⇒ 照常升级。D93 的病灶不复现；须用「健康旧副本零漂移」正钉钉死（双评要求）。
- 反方 2：「有人就是要在 `.atlas/shared` 里做项目级改写」。
  - 回应：`.atlas` 契约面按 `shared/single-source.md` 是随包分发正本，项目资产在 `product/`；确有本地改写应走回灌/提案。默认拒 + `--force` 与已跟踪脏树守卫语义一致（码值差异：脏树 `die(1)`、本闸 `die(2)`，按内容安全类归 2）。
- 反方 3（双评 Major）：「MANIFEST 不是『副本基线』，而是源包快照；且 `factory_tests_residual` 已有 manifest-vs-副本 同款实现，别造第三份遍历」。
  - 回应：已按此修——措辞改为「副本自带的源包基线」；实现复用 `pkg_digest.manifest()`，不新增遍历器。
- 反方 4（双评 Minor）：「D92③ 的推迟理由正是担心 WARN 风暴；现在改成默认拒，是否升级了摩擦？」。
  - 回应：D92③ 担心的是「未立案就上判据」与副本清单口径未定；本件的比对面限定为「基线自带的装配子集」，并先补健康零漂移正钉。是否把默认反应降为 WARN，见 §5 拍板点 1。

**判收（可机检）**

1. 健康装配（刚装完、未手改）⇒ 零漂移，`--update` 不加 `--force` 直接放行；
2. 手改 `.atlas/scripts/*.py` ⇒ exit 2，输出含该相对路径；
3. 手删 `.atlas/shared/*.md` ⇒ exit 2，`deleted` 指名；
4. 手加非基线文件（如 `.atlas/validators/extra.py`）⇒ exit 2，`added` 指名；
5. 同一手改 + `--force` ⇒ 放行并 WARN；
6. 无 MANIFEST / 半态（manifest 与 VERSION 不配套）⇒ WARN 放行；
7. `--dry-run` 报告漂移且零落盘；
8. 变异钉：摘掉漂移调用 ⇒ 测试 2 红；把比对面改回 `ASSEMBLY_COVER_DIRS` 全量 ⇒ 测试 1 红（防 Critical 回归）。

**不做项**

- 不做三路合并 / 字段级 merge；
- 不把 `atlas check` 的副本侧复算并进本刀（另批，门的执行频率远高于安装）；
- 不动 `.atlas/config.yaml`、`runs/`、`tasks/`、`spec/` 的既有保护语义（它们本就不在装配集）。

### 3.2 件 B：安装自检遍历全部平台（降级为顺手件）

**形态**

1. `install.py:922-934` 自检从 `platform_dirs[0]` 改为遍历全部 `platform_dirs`（约 2 行）；
2. 一条测试：临时目标预建三平台目录，真跑 `install.py --target <tmp> --no-wiring`，断言每个平台目录都含全部 `atlas-*` skill（守**平台探测表完整性**，不是字节一致性）；
3. **不建**三平台 `SKILL.md` sha256 一致性套件——同源 `cp_r` 使字节一致由构造保证，属同义反复（双评 A/B 两路一致）。

**成本**：2 行 + ~15 行测试。并入件 A 批次。

**反方与回应**

- 反方：「没有真实事故，属于预立」。
  - 回应：不是新机制，只补已有装配承诺的判据；且回收了「第一个平台绿 ⇒ 全绿」的隐含假设，成本近零。

---

## 4. 明确不抄的 K8s 面

| K8s 面 | 不抄理由 |
|---|---|
| control plane / apiserver / etcd / scheduler / controller-manager / kubelet | Atlas 是文件装配与按需门禁，不是集群编排器；无守护进程、无分布式状态 |
| 控制器 reconcile 循环（level-triggered 持续收敛） | Atlas 无长驻运行时；门在 `atlas check` / install 时按需执行 |
| CRD / admission webhook / 插件准入链 | 无插件运行时与多租户准入需求 |
| server-side apply 三路合并 / 字段所有权 | 对单文件装配过度设计；文件级「拒或 force」已覆盖主要风险 |
| 组件版本 skew 矩阵 | Atlas 单 npm 包分发，无独立组件版本组合 |
| Namespace / RBAC / NetworkPolicy | 与 Atlas 治理面无关 |
| 全量 `kubectl diff` 式 diff UI | 漂移清单足够，无需完整 diff 界面 |

---

## 5. RFC 起案建议（拍板前不落刀）

**建议 RFC-20261205-03「装配升级安全：副本漂移前置清单 + 自检全平台」**（同日仅 `RFC-20261205-02` 在案；起案前再核一次号）。

- **改动面**：
  1. `scripts/pkg_digest.py`：`copy_drift()`（复用 `manifest()` 与装配子集过滤）；
  2. `install.py`：`[1/4]` 前置漂移门 + 自检遍历全平台；
  3. `tests/test_install_selfcheck.py`（或同族新文件）：漂移七态 + 平台探测完整性；
  4. `docs/map/cli.md:32` 行号锚：跑 `tests/test_map_anchors.py --fix`；
  5. `DESIGN.md` / `QUEUE.md:79`：登记 D93 前提**收窄**（新增非 git 基线，不翻转其行为裁决）与观察行处置；
  6. CHANGELOG `[Unreleased]`（发版时 `docs/guide/changelog.md` 由 `release.py` 生成，不手改）。
- **拍板点（五件）**：
  1. 件 A 默认反应取**拒（`--force` 越过）**还是**仅 WARN 列清单**？建议拒——与已跟踪脏树语义一致，且漂移是少数事件。
  2. 件 B 是否**并入同批**？建议并入（2 行 + 一条测试）。
  3. `atlas check` 副本侧复算（`QUEUE.md:79` 另一半）是否本批一起做？建议**不**，另批。
  4. `.atlas/package.json` 是否随本批纳入摘要白名单？建议**不**（会改变 VERSION 摘要面与旧基线兼容处理），另批。
  5. 旧装配无 MANIFEST / 半态：建议 WARN 放行（不阻断存量），下一个 beta 后自然收敛。
- **`README.md:200`**：不动。该句主语是业务配置/产品资产，与 `.atlas` 装配副本不同层；改辞反而扩大承诺（双评一致）。
- **验证与留出**：全部在临时目标仓验证，不触碰采纳仓；beta 发版后按「手改一个 `.atlas/scripts` 文件 → `atlas update`」复验一次真实链路。无业务代码面，不设业务留出集。

---

## §评审记录（2026-12-05，两路独立对抗评审）

**轮次**：tech-proposal-reviewer 双路（A/B）对同一冻结输入 `ANALYSIS-20261205-07` v1 评审；两路均判「修后通过」。

**两路一致咬出的 Critical（C1）**：v1 的件 A 用 `ASSEMBLY_COVER_DIRS` 扫 `.atlas`，但该常量含 `skills` 而 `.atlas` 从不装 skills ⇒ 健康副本每次升级都会被拒。另：v1 把 MANIFEST 称为「副本基线」不准确（它是源包快照），且 `factory_tests_residual` 已是同款 manifest-vs-副本 实现，新增遍历有第三份单源风险。

**两路一致咬出的 Major**：
- 旧 MANIFEST 含 `tests/*` 键（2026-11-14 前）⇒ 用当前常量扫旧副本会误判 `deleted`；
- 半态（manifest 新 / VERSION 旧）未处理，应有配对校验；
- `.atlas/package.json` 不在基线覆盖集，v1 未登记；
- 件 B 的「三平台字节一致」套件同义反复，且「缺文件仍报 OK」表述不成立（拷贝失败会 `die(1)`）；
- 件 B 变异钉不可执行；应降级为自检遍历 + 一条负例/平台完整性测试；
- D93 前提已变（出现非 git 基线）应显式登记收窄；
- 改动面漏 `docs/map/cli.md` 行号锚。

**Minor（采纳）**：默认接线后是「零信号」而非「一条 WARN」；dry-run 口径按 v1 清单守卫预测真跑；退出码差异点名；`test_install_selfcheck` 含真装集成用例（走 `--no-skill`），v1「只测源点」表述过宽；README:200 不动；成本低估，已上调。

**四分法处置**：
- **必修（全采纳）**：件 A 比对面改为「副本自带基线 ∩ 实际装配集」并复用 `manifest()`；补健康零漂移正钉与旧 tests/skills 键过滤；补半态配对；登记 `package.json` 边界；件 B 降级为自检遍历 + 平台完整性测试；D93 收窄登记；补 map 行号锚。
- **采纳**：零信号措辞、dry-run 口径、退出码说明、成本上调、README 不动。
- **否决**：三平台字节一致性 suite（两路一致判同义反复）；「缺文件仍报 OK」原表述（证伪）。
- **存疑→裁决**：件 B 是否「立项」——A 路主张降为观察，B 路主张修后立项。合议取**最严且可执行**：只做 2 行自检遍历 + 一条平台完整性测试，并入 A 批次，不单独立 RFC 章节、不建 suite。

**修后结论**：件 A 立项成立（D92③ 许可路径 + QUEUE:79 证据），但起 RFC 前必须以 §3.1 的修正形态为准；件 B 收窄为顺手件。**双评合并判定：修后通过，可起 RFC 草案（已双评·待拍板）。**
