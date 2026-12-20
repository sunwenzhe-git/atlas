# RFC-20261220-03 · v1 评审报告格式退役（**v2 收窄：只做 (a)，(b)(c) 退回后置**）

- **状态**：**v2 已按双评收窄**——两路独立评审均判「需重大调整」（4C/5M/5m 与 4C/8M/7m），一致结论 = 只做 (a)，(b)(c) 退回 QUEUE 后置。本稿为收窄后的可落刀版本。
- **日期**：2026-12-20 · **owner**：@sunwenzhe
- **演进车道**：**慢车道**（改执行层脚本；但 v2 收窄后只动 1 个文件 + 1 条钉，零契约 / 零判据改动）
- **来源**：`duty-review/QUEUE.md` 观察行「旧版本格式兼容面存量」于 2026-12-20 观察室复核升室，当日拍板 A（原话「按你推荐的来」）
- **评审记录**：`proposals/REVIEW-20261220-03-a-…md`（技术正确性，**需重大调整**）· `proposals/REVIEW-20261220-03-b-…md`（方案与边界，**需重大调整**）
- **关联存量**：`609a6c9`（2026-12-09 深评）；`RFC-20261205-02`；`shared/gates.md:53`；M35 / M100

---

## 0. v1 → v2 的变更（如实留痕，v1 错在哪）

v1 提了「三步走（a 补版本号 / b 迁移存量 / c 删读入分支）」。双评证明 **v1 的三处事实错误**，v2 据此收窄：

| v1 的主张 | 实核结果 | v2 处置 |
|---|---|---|
| §2.1：`gen_e2e_scripts.py:1951` 是「自愈读入侧」，应 1→2 | **错两处**：`:1951` 属 `review_report_status()`（`:1928`），变量是 `data` 不是 `existing`；`existing.get("schema_version", 1)` **全仓不存在**。且该改动**行为空操作**（`:1950` 无条件 `return "critical"`，`review_gate` 只消费 level 不解析计数） | **整段删除**。步骤 (a) 只留 payload 增 `schema_version: 2` |
| §2.3：删「v1 专属读入分支」 | **错**：`validate_review_report.py` 无任何 v1 专属分支，else 是「校验的缺席」；全是 `>= 2/3/4` 递增下限。另有**第三态 0**（`:115-117`）落同一路径 | **删掉「删分支」表述**；真实动作只能是「抬默认值」或「不动」 |
| §1.1：存量 33 份 = 25 兜底 + 8 手写 | **错**：实测（去 maxdepth 全量）= **32 份 v1 = 15 兜底 + 17 手写**；v1 漏了 `有声书项目/new/Polyvoice`（9 份 v1）与 `.trellis/` 下 1 份；`app-management-svc` 实测零份 | 本稿 §1.1 重列；但因 (b) 退回后置，此清单只作后置触发器的基线 |
| §1.2：四处回落「全部生效」 | **夸大 4 倍**：`delta_only` 全 0 ⇒ `review_policy.py:179/229` 对所有真实 v1 不可达；兜底恒 `WARN` ⇒ `gen_e2e_scripts.py:1951` 对 15 份兜底不可达。**唯一 live 的是 `validate_review_report.py:114`** | 本稿 §1.2 按可达性重列 |
| §1.2 证据 B：`--schema-version 1` 无调用方 | **错**：`tests/test_cli_review_convert.py:149` 是在役防绕过钉 | 本稿 §1.2 更正为「生产侧无、测试侧 1 处」 |
| §2.4：防绕过语义「与格式无关」 | **错**：`:114` 的同一个变量喂 `:157-158` → `calculate_status(..., schema_version=)` → `review_policy.py:128`。抬默认值 = 判分变松 | 本稿 §2.4 改为「**同一变量的两条决策，必须同批**」 |
| §2.2 的 b-2「封存到 archive/」 | **撞 2026-12-09 深评否决的封档机制本体**，且与 `independent-review.md:95`「防改名绕过审查」同形反例 | **删除 b-2** |
| §5：升室判据由口供满足 | **错**：口供「v1 兼容可以清理的」不是「仍产出老格式产物」。真正满足判据的是**证据 A**（仓内代码实证） | 本稿 §5 更正归因 |

---

## 1. 一句话结论与范围

**只做 (a)：给兜底报告补 `schema_version: 2`，消除唯一的 live v1 生产者。** 存量不动、判据不动、契约不动。(b) 迁移与 (c) 收窄默认值**退回 QUEUE 后置**，并登记触发器。

### 0.1 范围内 / 范围外

| | 具体边界 |
|---|---|
| **范围内** | `scripts/gen_e2e_scripts.py:1994-2007` 的 `auto_heal_review_report()` payload 增 `"schema_version": 2`；新增 1 条钉「兜底报告必带 `schema_version: 2`」 |
| **范围外（本批不做）** | ① (b) 迁移 17 份历史手写 v1 报告；② (c) 收窄四处回落默认值；③ v1 防绕过语义（`review_policy.py:118`）；④ `LEGACY_STATUSES`（撞 M294）；⑤ `validate_prd` 3 列旧表；⑥ e2e 无指纹快照 / impact 手动 v1 通道 |

**为什么 (b)(c) 退回**：双评独立实测一致得出 **「删 v1 分支对真实语料的行为差量 = 0」**——32 份 v1 报告里 `pre_existing` = 0、`disposition ∈ {fixed,false_positive}` = 0，v1 与 v2 的 `is_blocking_critical` 对每一份真实报告结果完全相同。省不下任何真实成本，却要付：迁移 17 份文件、改契约示例（`independent-review.md:45-68` 无 `schema_version` 键）、改门册两处（`gates.md:53` / `iron-gates.md:98`）、改地图锚、改 18/52 测试夹具、以及打红采纳仓。**收益与代价严重不匹配。**

---

## 2. 现象与取证（2026-12-20 实测）

### 2.1 采纳仓普查（去掉 `-maxdepth`，全量）

| 仓 | git | `.atlas` 装配 | check 事件 | `review.json` | v1 |
|---|---|---|---|---|---|
| `百炼/v3` | ✅ | 2026-12-08 | 35 | 11 | 5 |
| `百炼/v2前端` | ✅ | 2026-11-21 | 20 | 4 | 4 |
| `跨网传输`（主仓） | ✅ | 2026-11-17 | 24 | 14 | 14 |
| `跨网传输/hc-unify-application` | ✅ | 2026-11-17 | 51 | 6 | 6 |
| `跨网传输/app-management-svc` | ✅ | 2026-11-17 | 82 | **0** | 0 |
| `跨网传输/devops-track-web` | ✅ | 2026-11-17 | 21 | 6 | 6 |
| `有声书项目/new/Polyvoice` | ✅ | 2026-10-12 | 0 | 9 | **9** |
| `project/官网` | ❌ 非 git | 2026-10-09（空装配） | 0 | 0 | 0 |

**v1 合计 = 32 份**：15 份 `auto-baseline` 兜底 + 17 份非兜底（手写 / 旧转换器 / `.trellis` 下）。

> 注：`百炼/v2前端/.trellis/tasks/10-16-atlas-e2e-genchain-defects/review.json` 说明「v1 存量」扫 `product/reviews` 扫不干净，必须全仓 `find -name review.json`。

### 2.2 四条回落的实际可达性（治 v1 的「四处生效」夸大）

| 回落点 | 对 32 份真实 v1 报告是否可达 | 依据 |
|---|---|---|
| `validate_review_report.py:114` | **可达（唯一 live）** | 任何报告进该校验器都会读 |
| `_support/review_policy.py:179` | **不可达** | 在 `delta_warnings()` 内，`:180` `if schema_version < 3: return []` 提前退出；32 份 v1 里 `delta_only` 全为 0 |
| `_support/review_policy.py:229` | **不可达** | 同上（`delta_notes()`，`:230`） |
| `gen_e2e_scripts.py:1951` | **对兜底不可达** | 在 `review_report_status()` 的 `if status == "FAIL"` 分支内（`:1950`）；15 份兜底恒 `WARN` |

### 2.3 唯一的 live v1 生产者 = `auto_heal_review_report()`

`scripts/gen_e2e_scripts.py:1975` 的 payload（`:1994-2007`）14 键不含 `schema_version`。触发条件 `:2776`：`if gate_ok and will_auto_heal and args.apply:`；目标目录 `:1979` `dirname = f"{today}-{scope}"`。

⇒ **它只写当天的目录，不回写已存在的旧日期目录**（这正是 v1 漏算 C1 的成因）。所以补版本号只影响**未来新产**的兜底报告，存量 15 份不受影响 —— 这既让 (a) 安全，也说明 (a) **不能**替代 (b)。

---

## 3. 提案（v2 收窄后）

### 3.1 唯一改动

`scripts/gen_e2e_scripts.py` 的 `auto_heal_review_report()` payload 增一个键：

```python
payload = {
    "schema_version": 2,      # 新增：本报告形状的最小合法档位
    "ok": True,
    "status": "WARN",
    "basis": "auto-baseline",
    ...
}
```

**为什么是 2 不是 4**：该报告 `checks: []` / `reviewed: 0` / `executed: false`，没有 delta 对账内容（v3 需要 `delta_only`），也没有 `scope-manifest`（v4 的硬要求，`cli_review_convert.py:231` 明写「v4 报告必须提供 `--scope-manifest`」）。v2 是该形状的最小合法档位。

**实测安全性**（评审人 A/B 独立复跑一致）：auto-baseline payload 按 v2 校验 **0 形态错误**（无 `delta_only` / `escalation` / `cli_status` / `selected_files` 等 v3+ 字段），`calculate_status([], warn_floor=True, schema_version=2)` = `WARN`，与 payload 声明的 `status: "WARN"` 一致。

### 3.2 新增一条钉

`tests/test_gen_e2e_scripts.py` 增一条断言：自愈产出的 `review.json` 必含 `"schema_version": 2` 且按 v2 校验无形态错。这是**防回归网**——没有它，任何人删掉这个键都不会有测试变红（评审 M-4 指出「v1 防绕过闸今天零测试覆盖」的同族问题）。

### 3.2a 附带补钉：v1 防绕过闸（治评审 M-4 的「零覆盖」）

评审 M-4 指出：全仓 review 测试**没有任何 `schema_version=1` 的报告夹具**，M100 只钉 v2 签字严格性 ⇒ `review_policy.py:128-129` 的 `if schema_version < 2: return True` **删掉不会有任何用例变红**，而它守的是「`--schema-version 1` 不得成为绕过后门」（`shared/gates.md:53` 登记为机器门判据）。

本批顺带补 `tests/test_review_report.py::test_v1_reports_block_on_any_critical_without_exemption`，四条断言：

| # | 断言 | 守什么 |
|---|---|---|
| ① | v1 + Critical + `pre_existing: true` ⇒ 阻断；v1 + Critical + 带签字 `false_positive` ⇒ 阻断 | v2 的两个豁免面在 v1 下都不得生效 |
| ② | `schema_version=0` ⇒ 同样恒阻断 | 缺省回落（`get(..., 1)`）也是 v1 |
| ③ | 同样两份在 v2 下不阻断 | 反向对照：本钉测的是版本分支，不是字段缺失 |
| ④ | 非 Critical 在 v1 下不阻断 | 不得把整段判据写成无条件 `True` |

**变异验证**：把 `return True` 改成 `return False` ⇒ 本钉红且红因正确（断言失败，非导入错）；还原 ⇒ 53 passed，`git diff` 逐字节一致。

**这不改变 `DEF-20261220-04` 的处置**——补钉只是让「将来要删」有回归网，不是批准删。

### 3.3 本批**不做**的事（明确登记）

| 不做 | 理由 | 去向 |
|---|---|---|
| (b) 迁移 17 份历史手写 v1 报告 | 与「不回扫存量历史报告」纪律（`validate_review_report.py:29-32`、`shared/gates.md:53`）冲突；且实测 v1/v2 行为差量为 0，无迁移必要 | QUEUE 观察行，见 §5 |
| (c) 收窄四处回落默认值 | 唯一 live 的 `:114` 一抬，`calculate_status(..., schema_version=)` 跟着变 ⇒ 判分变松（评审 C-2）；且会让 `tests/test_review_report.py` 18/52 用例与 M35 变异钉降级 | QUEUE 观察行，见 §5 |
| 删 v1 防绕过语义（`review_policy.py:118`） | 与格式退役是两条决策 | `DEF-20261220-04`（见 §5）；**该面原先零测试覆盖，本批已补钉**，见 §3.2a |
| b-2「封存到 `archive/`」 | 撞 2026-12-09 深评否决的封档机制本体；且与 `independent-review.md:95`「防改名绕过审查」同形反例 | **永久不做** |

---

## 4. 与 2026-12-09 深评（`609a6c9`）的关系（治评审 M1 / M5）

`duty-review/QUEUE.md` 归档区原行明写：「本行**不再接受「删兼容」提案**——到期只做口供确认…若未来出现外部仓老产物实证，按升室判据走 DR2 **而非重提迁移器**」。

**本 RFC 与它的关系，逐条交代：**

| 深评否决的四条 | 本 RFC 是否重犯 |
|---|---|
| ⑥ schema 2/3/4 是现役生产档位 | **不犯**——本批只给兜底报告补 2，不动任何档位 |
| ② 3→5 列迁移已在 finish 门在役 | **不犯**——不在范围内 |
| ① 删 `LEGACY_STATUSES` 撞 M294 | **不犯**——不在范围内 |
| 封档机制零消费面 | **不犯**——b-2 已删除（见 §3.3） |
| 「不再接受删兼容提案」 | **本批不是「删兼容」**：不改任何读取路径、不删任何代码块、不动任何存量报告。只是让新产出的兜底报告带上自己的版本号。**若评审认为「补版本号」也算「删兼容」，本批可降为纯观察不动手** |

---

## 5. 退回后置的三条（登记触发器）

按 `AGENTS.md` 后置三态硬规则，以下三条须落 `.atlas/deferred.json`（`status=open` + `trigger` + `owner` + `closeout`），**不在本批落刀**：

| 条目 | DEF 编号 | trigger | closeout |
|---|---|---|---|
| (b) 迁移 17 份历史手写 v1 | `DEF-20261220-02` | `date`：2027-06-30 复核（届时看是否有人要迁移） | `delete`（触发后重起 RFC） |
| (c) 收窄 `validate_review_report.py:114` 默认值 | `DEF-20261220-03` | `date`：2027-06-30 复核（届时看是否出现「显式 `schema_version: 1` 被用于绕过 v2 形态校验 / 指纹去重」实例） | `delete` |
| v1 防绕过语义（`review_policy.py:118`） | `DEF-20261220-04` | `date`：2027-06-30 复核（届时看是否出现「`--schema-version 1` 被当作降门旁路」实例） | `delete` |

> 注：评审 M7 指出 v1 稿「范围外（明确不做）」却没落 deferred 条目 = 纪律缺口。本节即为补正。
> 触发器的首版曾写成 `event` + `--event-contains "§3.3 被改回「范围内」"`，但「范围内」三字在本 RFC 多处出现（§0.1 表、§4 表）⇒ **条件恒真、三条立刻被判到期**。已改为固定日期 `2027-06-30`（`atlas_defer.py report` 实测「到期 0」）。

---

## 6. 生效会写到哪

| 改动 | 载体 |
|---|---|
| payload 增 `schema_version: 2` | `scripts/gen_e2e_scripts.py:1994-2007` |
| 防回归钉 | `tests/test_gen_e2e_scripts.py`（新增 1 条） |
| 平台夹具连带（AGENTS.md 2026-12-20 教训） | `tests/platform_skips.json` 的 `baselines.collected` +1；`tests/fixtures/platform_collected/<四轨>.json` 用 `--collect-only` 实时结果整体重写；`test_gen_e2e_scripts.py` 已在 `product_path_modules` 分区内，无需移动 |
| 后置登记 | `.atlas/deferred.json` 三条：`DEF-20261220-02`（(b) 存量迁移）/ `DEF-20261220-03`（(c) 收窄默认值）/ `DEF-20261220-04`（v1 防绕过语义）；均为 `trigger: date` + `expires: 2027-06-30` |
| 地图锚连带 | `docs/map/{atlas-map.html,index.md,e2egen.md}`：行数 3628→3633（payload 加 5 行注释）；符号锚 `gen_e2e_scripts.py:2070`→`:2075`（`review_gate` 下移） |
| **不改** | 契约（`independent-review.md`）、门册（`gates.md`）、存量报告、任何判据 |

---

## 7. 风险与反方声音

1. **补版本号会让兜底报告「看起来像真报告」**——它本质是「独立审查未执行」的诚实标注（`other: ["本报告为接入基线报告，机器兜底生成，独立审查未执行（rings/e2e §12.6）"]`）。**缓解**：`basis: "auto-baseline"` 与 `executed: false` 保留，`schema_version` 只是形态声明；且 `check_review_report`（`atlas_check.py:535`）对基线报告判 WARN 而非 ok，人读面仍能区分。
2. **本 RFC 收益有限**：它消除的是「未来新产的兜底报告不再按 v1 读」，而存量 15 份兜底 + 17 份手写仍按 v1 读。**这是有意为之**——(b)(c) 的代价实测不匹配收益（§1）。
3. **可能完全不该做**：若评审认为「15 份兜底报告按 v1 读」本身无害（它们 `checks: []`，v1/v2 差异面为零），则本 RFC 可整案退回观察。**这是合理的评审结论**，作者不反对。

---

## 8. 拍板与评审记录

- **2026-12-20 维护者口供**：「v1 兼容可以清理的」
- **2026-12-20 维护者拍板**：「按你推荐的来」⇒ 选 A（起 RFC）
- **2026-12-20 双评**：A 路「需重大调整」（4C/5M/5m）；B 路「需重大调整」（4C/8M/7m）。两路独立收敛到同一建议 = 只做 (a)。
- **v2 收窄依据**：见 §0 变更表。

---

## 9. 待落刀前必答清单

- [ ] 确认 §3.1 的 payload 改动位置（`:1994-2007`）与 `:1979` 的 `{today}-{scope}` 目录语义
- [ ] 确认新增钉的落点文件与断言形态（评审 A 建议：`test_gen_e2e_scripts.py`）
- [ ] 按 AGENTS.md 三处同批更新平台夹具（`platform_skips.json` baselines + 四轨 fixture 用 `--collect-only` 重写）
- [ ] `.atlas/deferred.json` 三条后置登记
- [ ] **用户确认**：是否接受「只做 (a)」而非原计划的完整三步走
