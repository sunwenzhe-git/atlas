# ANALYSIS-20261220-04：review.json v2 签字取证面是否已过重——减法评估

> **性质**：atlas-ablate 减法评估（层 1 成本账 + 采纳仓行使率实测），**不预设结论**。
> **触发**：2026-12-20 维护者读 `RFC-20261220-03` 后提问「怎么都演进到 v4 做什么的，我之前好像拍板拍错了」→ 选 B「评估 v2 签字取证那套在今天是否过重」。
> **证据口径**：Atlas 源仓代码 + 6 个采纳仓 39 份 `review.json` 全量实测（2026-12-20）。所有数字可复算，复算命令见 §5。
> **边界**：本备忘**不提案退役**，只出证据与候选分级。退役一律维护者拍板（`atlas:skills/atlas-ablate/SKILL.md` §1）。

---

## 0. 一句话结论

**v2 的三件套里，`fingerprint` 有真实行使（7 次），`disposition` 的「取值」有行使（57 条）但「签字取证」零行使（0/57），`pre_existing` 与 `verification` 完全零行使（0 次）。**

**候选分级**：`verification`（零行使 + 零代码消费者之外的用途）与 `escalation`（1 次、且是空 checks 报告）进**观察名单**；`pre_existing` 因语义是「豁免闸」、属保险型倾向，**不进清单**；`fingerprint` 有真实行使，**保留**。

**关键反直觉事实**：`disposition: "open"` 那 57 条**不是人填的**——是转换器自动写的默认值（`atlas:scripts/cli_review_convert.py:165`）。所以「57 条有 disposition」这个数字**不代表有人在用处置机制**，只代表转换器在填默认值。这是本备忘最重要的核错。

---

## 1. 核错表（先核错，防把「字段存在」当「机制在用」）

| 表面读数 | 实核 | 处置 |
|---|---|---|
| 「disposition 有 57 条行使」 | 57 条**全部**是 `disposition: "open"`，且 `disposition_by` 签名 0 条、`disposition_evidence` 取证 0 条 | **不得**读作机制在用；`open` = 转换器默认值（`:165`） |
| 「v2 在真实仓有使用」 | 39 份报告里 v1 = 33 份、v3 = 1 份、v4 = 5 份；**v2 零份** | v2 从未成为采纳仓的落盘版本 |
| 「v4 有 5 份，说明内容封口在用」 | 5 份 `review_scope` 全在 `百炼/v3`，是该仓 2026-11/12 的评审产物 | 成立，但仅 1 个仓 |
| 「escalation 有 1 次行使」 | 该报告的 `checks = 0`（空报告触发了轮次升级） | 是轮次纪律生效，非「升级复议」被真实使用 |
| 「pre_existing 是 v2 核心创新」 | 164 条 check 里 `pre_existing=true` **0 条** | 语义正确但零行使 |

---

## 2. 行使率实测（39 份报告 / 164 条 check）

### 2.1 版本分布

| 版本 | 份数 | 说明 |
|---|---|---|
| v1 | 33 | 历史报告 + 兜底产物（`RFC-20261220-03` 正在收口的部分） |
| v2 | **0** | 从未成为落盘版本 |
| v3 | 1 | `百炼/v3` 的 delta 报告 |
| v4 | 5 | 全在 `百炼/v3`，带 `review_scope` |

### 2.2 字段行使率

| 字段 | 行使次数 | 占 164 条 check | 读法 |
|---|---|---|---|
| `rollback` | 128 | 78% | **v1 就有的必填项**，不是 v2 新增 |
| `disposition`（有值） | 57 | 35% | **全部是转换器默认 `open`，非人填** |
| └ `disposition_by`（签名） | **0** | **0%** | 签字机制零行使 |
| └ `disposition_evidence`（取证） | **0** | **0%** | 取证机制零行使 |
| `fingerprint` | 7 | 4% | **真实行使**（防重复报同类问题） |
| `pre_existing` | **0** | **0%** | 零行使 |
| `verification` | **0** | **0%** | 零行使 |
| `escalation`（报告级） | 1 | — | 空报告触发轮次升级，非升级复议 |

### 2.3 代码体积

| 对象 | 行数 | 占比 |
|---|---|---|
| `_support/review_policy.py` 全文 | 485 | — |
| v2/v3/v4 校验函数（含签字/取证/指纹/升级） | ~207 | 43% |

---

## 3. 逐字段分诊

### 3.1 `verification`（外部/二次审查者验证结论）——观察名单

**零行使。** 字段形态 = `{status: confirmed|rejected|inconclusive, by, evidence, at}`。

**它想治的病**：一个审查者说「这是 Critical」，另一个人复核后说「我确认 / 我否认」。听起来合理。

**为什么零行使**：
- Atlas 的评审模型是「实例⑤ 出报告 → 门读报告判 status」，**没有第二个审查者的位置**。
- 唯一的多审查场景是 `REVIEW-*-a/b` 双评，但那是**提案评审**，走的是 `proposals/` 文件，不进 `review.json`。
- 所以这个字段从设计起就**没有消费者**（G0 闸：谁读？没有）。

**候选分级**：观察名单。证据缺口 = 无法证明「未来不会有多审查者场景」。

### 3.2 `escalation`（轮次 ≥4 强制升级人工复议）——观察名单

**1 次行使，且是空报告。**

**它想治的病**：AI 自审死循环（round 1→2→3→4…永远不收敛）。这条**病是真的**，而且 `round` 计数在真实仓里确实在跑。

**但**：`escalation` 字段本身的行使是 1 次空报告——说明真实的「AI 打转」场景还没撞到过。而 round 计数**不需要 escalation 字段也能防打转**（转换器可以硬拒 round>N）。

**候选分级**：观察名单。降频方向 = 把「必须登记 escalation 对象」降为「round ≥4 直接拒」（少一个必填对象）。

### 3.3 `pre_existing`（改动前即存在的存量问题，不阻断本次收口）——**不进清单**

**零行使。**

**但这是保险型**：它的语义是「**豁免**一个 Critical 的阻断权」。零行使 = 没有人用过这个豁免，**不代表豁免不需要**。

按 `atlas:skills/atlas-ablate/SKILL.md` §3 护栏①：保险型门/语义**永不进减法清单**，除非守卫语料证明冗余。

**候选分级**：不进清单。理由 = 它是豁免闸，零行使恰恰是好事（说明没人滥用）。

### 3.4 `fingerprint`（去重指纹，防反复报同类问题刷分）——**保留**

**7 次真实行使**，在 `百炼/v3` 的 v4 报告里。这是 v2 三件套里**唯一有真实使用**的。

**它想治的病**：同一个问题第 1 轮报、第 2 轮还报、第 3 轮还报——每次都是「新发现」，实际是刷分。指纹让校验器直接 FAIL。

**候选分级**：保留。有行使、有明确病灶、成本低（一个 hash 函数 + 一条去重检查）。

### 3.5 `disposition` 的签字取证（`disposition_by` / `disposition_evidence`）——**观察名单（本备忘核心发现）**

**零行使，但 `disposition` 字段本身有 57 条值。**

**关键核错**：那 57 条全是转换器写的 `"open"` 默认值（`atlas:scripts/cli_review_convert.py:165`）。**没有任何一条是人填的**——签名 0、取证 0。

**它想治的病**：「AI 说这个 Critical 已修复」——但谁签的字？拿什么取证？所以要求 `disposition_by` 和 `disposition_evidence` 必须是非空字符串（数字/数组不算）。

**这个病是真的**（「AI 自证已修」是 Atlas 反复栽的坑），**但机制零行使**：因为真实流程里，Critical 要么被真修掉（`disposition: fixed` 需要签字），要么留在 `open` 阻断。**从来没有人走过「豁免」这条路**，所以签字取证从来没被要求过。

**候选分级**：观察名单。**这是最值得讨论的一条**——它的「零行使」有两种解释：
- (a) 机制设计对了，没人需要豁免 → 那签字取证是**冗余的严格**；
- (b) 机制太重，想豁免的人被签字要求吓退了 → 那它是**过时的拦截**。

**当前无法区分**（缺「有人想豁免但被劝退」的现场记录）。这就是证据缺口。

---

## 4. 与 `RFC-20261220-03` 的关系

**互补，不冲突。**

`RFC-20261220-03` 治的是**格式版本**（v1 兼容层要不要清），结论 = 只给兜底报告补版本号。

本备忘治的是**机制强度**（v2 加的那些签字/取证/验证字段今天是否过重），结论 = 三个字段零行使、一个字段有行使。

**两份可以合并成一个决策**：如果决定「v2 的签字取证降为可选」，那 `RFC-20261220-03` 的 (c)「收窄默认值」就有了新理由（因为不再需要为签字留兼容）。

但**不建议现在合并**——`RFC-20261220-03` 已双评收窄、可落刀；本备忘是新证据，按 DR1 该另起。

---

## 5. 复算命令

```bash
# 版本分布 + 字段行使率
cd /Users/sunwenzhe/Desktop && python3 - <<'PY'
import json, pathlib, collections
roots = ["百炼/v3","百炼/v2前端","跨网传输","有声书项目/new/Polyvoice","project/官网"]
stat = collections.Counter(); vers = collections.Counter(); files = 0
for r in roots:
    for f in pathlib.Path(r).rglob("review.json"):
        if "node_modules" in str(f): continue
        try: d = json.loads(f.read_text(encoding="utf-8"))
        except Exception: continue
        if not isinstance(d, dict): continue
        files += 1; vers[d.get("schema_version", 1)] += 1
        for c in (d.get("checks") or []):
            if not isinstance(c, dict): continue
            stat["checks_total"] += 1
            if c.get("pre_existing") is True: stat["pre_existing"] += 1
            if c.get("disposition"): stat["disposition"] += 1
            if c.get("fingerprint"): stat["fingerprint"] += 1
            if c.get("verification"): stat["verification"] += 1
            if c.get("rollback"): stat["rollback"] += 1
        if d.get("escalation"): stat["escalation"] += 1
print(files, dict(sorted(vers.items())), dict(stat))
PY

# 签字/取证填写率（0/57 的关键证据）
cd /Users/sunwenzhe/Desktop && python3 - <<'PY'
import json, pathlib, collections
roots = ["百炼/v3","百炼/v2前端","跨网传输","有声书项目/new/Polyvoice","project/官网"]
dv = collections.Counter(); by = ev = tot = 0
for r in roots:
    for f in pathlib.Path(r).rglob("review.json"):
        if "node_modules" in str(f): continue
        try: d = json.loads(f.read_text(encoding="utf-8"))
        except Exception: continue
        for c in (d.get("checks") or []):
            if isinstance(c, dict) and c.get("disposition"):
                tot += 1; dv[c["disposition"]] += 1
                if isinstance(c.get("disposition_by"), str) and c["disposition_by"].strip(): by += 1
                if isinstance(c.get("disposition_evidence"), str) and c["disposition_evidence"].strip(): ev += 1
print(tot, dict(dv), "signed_by=", by, "evidence=", ev)
PY
```

---

## 6. 证据缺口（如实登记）

1. **无法区分「没人需要豁免」与「被签字要求劝退」**——缺现场记录。这是 `disposition` 签字取证那条的核心缺口。
2. **采纳仓样本 = 6 仓 39 份**，全部为本机存量；不含外部采纳者。
3. **未跑层 2 守卫语料 / 层 3 A/B**——本备忘只做层 1（成本账 + 行使率），按 skill 纪律，报告须声明「本批无收益面证据」。
4. **`verification` 零行使的替代解释**：可能是「字段刚加，还没轮到用」，而非「设计错」。无法排除。

---

## 7. 建议的下一步（维护者拍板面）

| 选项 | 动作 | 代价 | 收益 |
|---|---|---|---|
| **A（默认，最小）** | 只登记本备忘，不立项；`RFC-20261220-03` 照原计划落刀 | 零 | 留下证据，等下一轮有现场记录再判 |
| **B** | 起 RFC：把 `disposition_by` / `disposition_evidence` 从**必填**降为**可选**（保留字段与语义，只在填写时校验） | 改 `review_policy.py` 两处 + 改 18/52 测试夹具 | 降低豁免门槛，但**可能放松判分**（需评估） |
| **C** | 起 RFC：删 `verification` 字段（零行使 + 零消费者） | 改校验器 + 契约 + 测试 | 减代码，但删了将来要多审查者场景就得加回来 |

**我的建议 = A**。理由：证据缺口太大（无法区分「不需要」与「被劝退」），按 skill §3 护栏②「双证据立案」，现在只有成本证据、没有收益面证据，**不够立案**。B 有放松判分的风险（正是 `RFC-20261220-03` 双评警告过的同一类错），C 删了不好加回。

**升格条件**：出现一条现场记录，证明「有人想用 `disposition: fixed` 豁免一个 Critical，但被签字/取证要求劝退」⇒ 本备忘升为 RFC，按 B 走。
