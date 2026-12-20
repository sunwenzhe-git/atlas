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
于是「新增测试文件但没更新 `tests/fixtures/platform_collected/*.json`」在本机全绿、CI 四轨全红
（2026-12-20 实测：`3ce402d` + `9ebb7fc` 两次踩同一个坑）。

**改什么要连带更新**（三处同批）：

| 载体 | 改什么 |
|---|---|
| `tests/platform_skips.json` → `product_path_modules` / `non_product_modules` | 新测试文件必须落进其中一个分区（分区必须严格等于 `tests/test_*.py` 全集） |
| `tests/fixtures/platform_collected/<四轨>.json` → `nodes` | **用 `pytest --collect-only` 的实时结果整体重写**，不要手工拼——历史 fixture 里有 `/u65b9` 这类转义被吃掉的坏数据，打补丁会把它留着 |
| `tests/platform_skips.json` → `baselines` | `collected` 改实时节点数；新增平台 skip 条目时对应轨 `accepted_skips` +1 |

**新增 skip 声明**（`@pytest.mark.skipif` 等）还要在 `tests/platform_skips.json` 的 `entries`
加一条：`expected_on` = **预期跳过的环境**（不是会跑的环境），且 `kind ∈ FIXED_KINDS` 时
节点必须存在于这些环境的 collected 集。

**测试文件里禁裸用 `sys.platform`**：用 `tests/_platform.py` 的 `is_windows()` / `is_posix()`
（`test_platform_skips.py` 的 AST 卫生检查会咬）。导入写 `from _platform import ...`，
**不要**写 `from tests import _platform`——`tests` 会撞上 `adapters/tests.py`。

