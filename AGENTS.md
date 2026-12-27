# AGENTS.md — Atlas 源包

修改本仓前先读：`shared/global-rules.md`（硬规则）、`shared/closeout.md`（收口步骤）。
本仓是 atlas 源包，命令用源包路径（`python3 scripts/...`）；目标项目装配后才是 `.atlas/scripts/...`。

## 后置三态（硬）

任何「现在不做、以后再做」的事项只能三选一：**现在做 / 登记后置 / 明确不做**。没有第四态。

- **登记后置**：写 `.atlas/deferred.json`（schema `shared/schemas/deferred.json`），必须给出
  `why_not_now`、`trigger`（`date` + `expires`，或 `event` + `file` 的 `contains|exists|absent`）、
  `owner`、`surfaces`、`closeout`（`delete|rehome|accept`）。
  ```bash
  python3 scripts/atlas_defer.py add --title "..." --why "..." --owner @你 \
      --surface 门 --trigger date --expires 2027-01-31 \
      --closeout delete --delete-path validators/old.py
  ```
- **明确不做**：`status=dropped` + `reason`，条目保留在账本中。
- **文本回引**：在 `proposals/` 或 `docs/` 里写「后续再 / 暂时不 / 阶段 2 / 等条件成熟」等措辞时，
  同一行必须带 `DEF-YYYYMMDD-NN` 引用，且该 id 必须真实存在于账本。否则 `atlas_check` 的「后置登记」门变红。
- **收口**：`shared/closeout.md` 步骤 13「清账」；存在到期 open 项时不得宣称收口完成。

## 观察项（`duty-review/QUEUE.md`）

「还没决定做不做、先看信号」的事项**不进** `.atlas/deferred.json`，进 `duty-review/QUEUE.md` 的「观察室」：

- 一行一条，必须带 **owner / 补验期限 / 升室判据 / 出室判据**，并标车道（`【快车道：skills/提示面】` 或 `【慢车道：契约/门禁面】`）。
- 协议见 `duty-review/README.md`；巡检器只登记建议，不自己改协议。
- 区分：**后置** = 已决定要做但推迟（有触发器 + 清偿判据）；**观察** = 还没决定做不做（够不上判据，先盯信号）。

## 自仓开发工作顺序（工作习惯，非契约；2026-12-15）

只约束 agent 在源仓写**慢车道**改动时的推进顺序；不是验收条款、不产生机器门、不得在 RFC / 收口里作为证据引用（依据 = `proposals/ANALYSIS-20261215-01-matt-pocock-tdd-skill-mechanism.md` §6）。

- **适用**：缺陷修复 / 收窗守卫收敛类，且已有代码可以先断言失败；新建 helper、重构、纯文档 / 契约 / golden 不套用。
- **顺序**：一条行为 → 一条必红断言（**红必须是断言失败**，排除导入 / 收集 / 夹具错误）→ 最小实现到绿 → 下一条；切片内只跑目标测试子集。
- **批末**：按门 / 行为组统一做四段对拍（`shared/global-rules.md` §6）；跑全量 `pytest tests/` + `atlas_check --fast`；契约 / 门册 / 地图 / golden / CHANGELOG 最后统一收尾。
- **禁止**：把「已按本顺序执行」当证据；本习惯可随时停用，不影响任何门。

## 门

- `python3 scripts/atlas_check.py --fast`：含「后置登记」门（扫本次改动新增文本）。
- `python3 scripts/atlas_defer.py report --unregistered`：全仓措辞报告（只 WARN）。
- `python3 -m pytest tests/test_deferred_ledger.py -q`：源包账本 + 到期门 + 扫描的出厂测试。

### 改测试文件后必须带 `ATLAS_TEST_ENV` 跑全量（2026-12-20 教训）

```bash
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
```

**为什么**：`tests/test_platform_skips.py` 的「实时 collected ⇔ fixture 漂移」校验
（`check_live_collect`）**只在 `ATLAS_TEST_ENV` 设置时**才跑。裸 `pytest tests/` 会跳过它，
于是「新增测试文件但没更新 `tests/fixtures/platform_collected/common.json` 与各轨差异清单」在本机全绿、CI 三轨全红（macOS 轨 2026-12-24 已从 CI 删、本地 `ATLAS_TEST_ENV=macos` 覆盖；平台夹具仍四轨）
（2026-12-20 实测：`3ce402d` + `9ebb7fc` 两次踩同一个坑）。

**改什么要连带更新**（三处同批）：

| 载体 | 改什么 |
|---|---|
| `tests/platform_skips.json` → `product_path_modules` / `non_product_modules` | 新测试文件必须落进其中一个分区（分区必须严格等于 `tests/test_*.py` 全集） |
| `tests/fixtures/platform_collected/common.json` → `nodes`、各轨 `<env>.json` → `add/remove` | **公共节点用实时 `--collect-only` 整体重写**；四轨只保留真实差异，禁止把私有节点并进公共清单。装载器校验重复、冲突与平台独有节点 |
| `tests/platform_skips.json` → `baselines` | `collected` 改实时节点数；新增平台 skip 条目时对应轨 `accepted_skips` +1 |

**新增 skip 声明**（`@pytest.mark.skipif` 等）还要在 `tests/platform_skips.json` 的 `entries`
加一条：`expected_on` = **预期跳过的环境**（不是会跑的环境），且 `kind ∈ FIXED_KINDS` 时
节点必须存在于这些环境的 collected 集。

**测试文件里禁裸用 `sys.platform`**：用 `tests/_platform.py` 的 `is_windows()` / `is_posix()`
（`test_platform_skips.py` 的 AST 卫生检查会咬）。导入写 `from _platform import ...`，
**不要**写 `from tests import _platform`——`tests` 会撞上 `adapters/tests.py`。

### 新增一个 `def test_` 要连带改三层（2026-12-20 实测，同一批连撞两次）

上表只覆盖第 1 层。**加一条测试函数会让三个不同机制同时失配**，一次只改一层就红：

| 层 | 载体 | 判据 |
|---|---|---|
| **1. 平台夹具** | `tests/fixtures/platform_collected/common.json` + 各轨差异 `<env>.json` + `tests/platform_skips.json` 的 `baselines.collected` | 每轨展开的节点集须**严格等于**该轨实时 `--collect-only`y`；`baseline.collected` 又必须**严格等于** fixture 节点数 |
| **2. 地图锚** | `docs/map/{atlas-map.html,index.md,e2egen.md}` | 行数锚 `〔数:最大单件行数=N〕` / `` `path`(N 行 `` / 表格 `` | `path` | N | ``；符号锚 `path:NNN`。**加注释也会推高行数**——2026-12-20 加 5 行注释把 `gen_e2e_scripts.py` 3628→3633，同时把 `review_gate` 从 `:2070` 推到 `:2075`，一次红 5 条 |
| **3. 门册用例计数** | `shared/gates.md` 的 `〔数:用例数.<测试文件>.py=N〕` | `test_canonical_consistency.py::test_ledger_tokens_match_source` 要求等于源文件实际用例数；2026-12-20 加 1 条钉后 52→53，3 处失配 |

**怎么少踩**：改完先跑
`pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`
（约 10 秒），三层一次暴露，别等全量 10 分钟。

**联动税一键对齐**（2026-12-24）：
`uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`
—— 公共及四轨差异夹具 + `baselines.collected` / `〔数:〕` 派生占位 / 地图符号行锚 / 地图行数与计数声明
一条命令幂等对齐（`--check` 只报告、有漂移 exit 1；须带 pytest 的解释器）。改完测试/代码先跑它，再跑三件套。

**并行会话提交了新测试却没更新夹具时**：`HEAD` 自身就会红（2026-12-20 实测 `ac1337d` 即如此）。
此时基线要按「实时 collected」重算，而不是按你自己的工作区增量——否则对方单独提交时基线又错。


