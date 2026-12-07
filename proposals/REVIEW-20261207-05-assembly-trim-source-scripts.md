# 并行双评合流台账：`RFC-20261207-05` 业务仓 `.atlas/scripts/` 装配减负

> 评审对象：`proposals/RFC-20261207-05-assembly-trim-source-scripts.md`（草案）  
> 评审协议：`proposals/KICKOFF-requirement-protocol.md` §4.1（盲读独立复述 + 并行双路独立只读对抗 + 四分法合流）  
> 评审日期：2026-12-07  
> 合成裁决：**`PASS_WITH_CHANGES`（两路均要求合流前置修齐后放行实施）**

---

## 1. 两路评审盲读复述（阶段 A 留痕）

### 视角 1：装配契约、升级兼容性与测试防线
- **问题与根因**：`install.py`、`pkg_digest.py`、`backflow.py` 对 `scripts/` 执行全量拷贝、摘要与扫描，使 13 个仅供 Atlas 源仓运维、发版、靶场或宿主侧 `eval` 使用的脚本（约 260 KB）被无差别装入各业务仓 `.atlas/scripts/`，造成体积冗余与虚假版本漂移，且旧副本还会遮蔽全局 `atlas eval`。
- **定案边界与取舍**：保持单一标准装配口径，不拆顶层目录也不加 `--minimal` 开关：以 `scripts/pkg_digest.py` 的 `NON_ASSEMBLED_SCRIPTS`（13 件）及 `is_excluded_assembly_rel` 为唯一真相源，同步过滤摘要、拷贝与回灌；`copy_drift` 放行未改动的旧残留以无缝升级，`bin/atlas.js` `eval` 直连 `PKG_ROOT`。

### 视角 2：运行时引用完备性、CLI 路由与分类边界
- **问题与根因**：`install.py`、`scripts/pkg_digest.py`、`scripts/backflow.py` 仍对 `scripts/` 整目录拷贝、摘要与扫描，把 13 个仅 Atlas 源仓运维/发版/靶场/评测或宿主 CLI 使用的脚本装入业务仓 `.atlas/scripts/`，造成约 260 KB 副本冗余与虚假 `装配版本` 漂移，且旧 `.atlas/scripts/atlas_eval.py` 会遮蔽全局 CLI。
- **定案边界与取舍**：不拆分新顶层目录、不新增分档开关，以 `pkg_digest.py` 的 `NON_ASSEMBLED_SCRIPTS` 为唯一真相源，同步过滤 `install.py` 拷贝与 `backflow.py` 扫描；`copy_drift` 放行未改动旧残留并阻断本地篡改；`bin/atlas.js` `case 'eval'` 固定直达 `PKG_ROOT/scripts/atlas_eval.py`。

---

## 2. 独立裁决与全仓引用核查结论

| 评审路 | 角色 | 独立裁决 | 关键实证摘要 |
|---|---|---|---|
| 视角 1 | Assembly Contract & Compatibility Reviewer | `PASS_WITH_CHANGES` | 确认 `copy_drift` 直接复用 `manifest()` 会漏检本地修改、`baseline_dirs` 缩水及 `EmptyAssembly` 退化；`install.py` 顶层导入会撞 `test_atlas_solution.py`；`backflow.py` 需免疫跨树 `sys.modules["pkg_digest"]`；指出 `M300` 门册落点与 D156 `bugs.md:49` |
| 视角 2 | Runtime Reference & Boundary Reviewer | `PASS_WITH_CHANGES` | 逐一核查全仓 `skills` / `shared` / `rings` / `apply` / `validators` / `_support` / `patches` / `extensions` / `tests`，确认 13 件零采纳仓运行时依赖，其余 44 件（含 `repo_surface.py`、`atlas_apply_seal.py`、`ablate_all.py`、`ablation.py`）边界清晰无误排；独立同点命中 `copy_drift` 读盘盲区与 post-RFC 新增删档风险、`install.py` 首装 `sys.path`、以及 `126→130` 计数纠偏 |

---

## 3. Findings 四分法合流处置表

| 编号 | 级别 | 来源 | 问题要点 | 合流处置 |
|---|---|---|---|---|
| F-1 | **Major** | 视角 1 + 视角 2 合流 | `pkg_digest.copy_drift` 若直接用 `manifest(atlas_dest)` 会跳过排除件，导致：① 本地改过旧排除件被静默 `rm_rf` 抹掉；② post-RFC 手工放回 `.atlas/scripts/<excluded>` 被静默抹掉而不报 `added`；③ `baseline_dirs` 缩水；④ 仅有排除基线的最小副本触发 `EmptyAssembly` 退回 `unverifiable` | **自证面直接修**：在 `copy_drift` 保留全量 `in_scope` 算 `baseline_dirs`，对 `NON_ASSEMBLED_SCRIPTS` 走**直接读盘 SHA-256 核对**（`in baseline`：缺或同 hash 忽略，改过记 `modified`；`not in baseline` 且 `"scripts" in baseline_dirs`：磁盘存在记 `added`）；`EmptyAssembly` 在存在 `excluded_baseline` 时按 `actual={}` 继续校验不逃逸 |
| F-2 | **Major** | 视角 1 + 视角 2 合流 | `install.py` 不可在模块顶层导入 `pkg_digest`（会打断只拷 `install.py`+`_support` 的 `test_atlas_solution.py`），且首装路径 `IS_UPDATE=False` 在 `[1/4]` 拷贝循环处尚未把 `scripts/` 注入 `sys.path`；`cp_r` 与 `skills/` 共用须精确限定只在 `scripts/` 根层过滤 | **自证面直接修**：`install.py` 在 `[1/4]` 执行处用 `spec_from_file_location` 懒加载同源 `scripts/pkg_digest.py`（不放顶层、不依赖前置 `sys.path`）；`cp_r` 增可选 `exclude_root_names`，仅当 `Path(directory).resolve() == src.resolve()` 时并入，Windows 路径在 `is_excluded_assembly_rel` 内部统一 `.replace("\\", "/")` 归一 |
| F-3 | **Major** | 视角 1 + 视角 2 合流 | `scripts/backflow.py` 在 `test_backflow.py`（`spec_from_file_location`）无 `PKG_ROOT/scripts` 入 `sys.path` 时会 `ImportError`，且存在旧副本 `sys.modules["pkg_digest"]` 污染风险；手改旧排除件触发阻断时若无提示会产生运行摩擦 | **自证面直接修**：`backflow.py` 通过同路径 `pkg_digest.py` + 独立模块名加载（复用已加载且同文件且含 `is_excluded_assembly_rel` 的模块，否则按文件加载）；`install.py` 漂移明细命中排除项时附加一行「不走 `backflow`，手工对比后用 `--force` 清理」提示 |
| F-4 | **Major** | 视角 1 | 守卫四处加强：① 运行时互斥须 AST 检查 `_support/`、`validators/`、`adapters/`、`patches/`、`extensions/`、非排除 `scripts/*.py` 的 `import` / `load_module`（避免仅 grep `.atlas/scripts/` 被绕过或误伤 `SKILL.md:133` 源仓说明）；② `M300` docstring 首行开头并入 `shared/gates.md` §2.2 `装配版本` 正门行；③ `npm pack --dry-run --json` 校验包含 `atlas_eval.py`/`recall_campaign.py`/`recall_report.py`（防 `!` glob 误伤）；④ 显式写明 `changelog_guard.DETECT` 保持不变 | **判断面+自证面直接修**：①②③全数并入实施与测试；④经核 `atlas_eval.py` 等仍随 npm 分发，维持 `changelog_guard.DETECT`（全 `scripts/` 触发 `[Unreleased]` 检查）且写明理由于 RFC §2.3 |
| F-5 | **Major** | 视角 1 | RFC §4.5 原先直接写不适用，漏掉 `shared/closeout.md:83` 与 `duty-review/bugs.md:49`（「装配态残留物与守卫语义未分层；动守卫先想升级链会不会被迫 `--force`」）的 DR4 交叉检查 | **自证面直接修**：修改 `copy_drift` 与 `backflow` 拒停门确触达 DR4 同根族；在 RFC §4.5 补齐 `closeout_derive.py` 交叉检查与独立留出升级矩阵的 pre-fix 红证与 post-fix 绿证 |
| F-6 | **Minor** | 视角 2 | `test_cli_commands.py` 补全 `run --help`/`gate --help` 抗遮蔽回归；写明 `eval run/gate` 独立于源仓而 `host/campaign` 依赖 `--harness-root` git 与 `recall_report.py` 源仓定位；纠偏 RFC 数字（`install.py` `c()` 声明 **130 条**，`scripts/` 57 文件合计 `1,313,074 B`）；§3 显式列出 `docs/map/cli.md` | **自证面直接修**：全部纳入 RFC 修订与实施清单 |

---

## 4. 评审结论

所有 Major/Minor 发现已全部分析并写入 `RFC-20261207-05` 修订版与实施计划，具备完整落刀条件。
