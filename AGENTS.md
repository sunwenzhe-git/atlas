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

## 门

- `python3 scripts/atlas_check.py --fast`：含「后置登记」门（扫本次改动新增文本）。
- `python3 scripts/atlas_defer.py report --unregistered`：全仓措辞报告（只 WARN）。
- `python3 -m pytest tests/test_deferred_ledger.py -q`：源包账本 + 到期门 + 扫描的出厂测试。
