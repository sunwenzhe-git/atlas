# ANALYSIS-20261227-04 · agent 沙箱执行域两件（sandbox-runtime + monty 并注，机制拆解）

> **关联 QUEUE 行**：观察室「外部情报·agent 沙箱执行域两件（anthropics/sandbox-runtime + pydantic/monty 并注行）」（2026-12-27 Trending 周扫）。
> **取证口径**：初稿 = 两仓 README（GitHub 页全文级）2026-12-27 已读；**评审轮（tech-proposal-reviewer，2026-12-27）以 codeload 克隆实核并钉 HEAD：sandbox-runtime = `47408b1`（srt README 1386 行）、monty = `7053aac`**（`git ls-remote` 可复现：`47408b1994099a3c42dbb849e95d225dbfabaf2b` / `7053aace09bdef02f2f83d51f14dfede8e87467e`；raw.githubusercontent.com 全程 200，不受 API 403 限流影响）；LICENSE 头逐字核 = Apache-2.0（srt `:1-2`）/ MIT（monty `:1-3` Pydantic Services Inc. 2026 to present）；monty `docs/limitations/index.md` 与 `docs/resource-limits.md` 经评审确认在仓（资源上限默认 No limit，须 checkout 时显式给——`docs_resource-limits.md:50-55`），其余 docs 未通读；源码未读；两仓均未归档原件，升室须重抓。
> **结论一句话**：判不立项（按现行 G0/G1 口径：G0 受益面说不清、G1 不比现状更合理）——现役执行面（Playwright 直跑 / `atlas-prepare.mjs` / 2026-12-16 已落的外部执行器分支）零「隔离」消费诉求，两件作为沙箱选型参照域补位挂观察（与 google/ax 行同域，另与 LoopForge 行 Docker 沙盒不采裁决对齐），零本批改动。

## 1. 病灶与 Atlas 对应面对照

- **执行层裁定原文（评审 M1 更正）**：`proposals/RFC-20261103-10-execution-layer-delimitation.md:49` 第 ① 块 = **双轨**（生成留 Atlas，执行迁执行层）——不是「生成留 Atlas」一条；`:105` 写「双轨切分前 `atlas_verify` 仍是唯一运行者」。②③④ 转述属实（`:50-52`）。**执行半边远未移交**，而 ②③ 自建执行层根本未启动——「沙箱选型无从谈起」的归因链在此。
- **外部执行器分支已落（评审 M2 更正）**：2026-12-16 已落「E2E 外部执行器与代理接线」（`proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md`）——`e2e.runner` 三档与 M337–M341 钉（`shared/gates.md:100`）、外部报告 v2 信封（`shared/schemas/e2e-external-report.json`）、`run_case_command` 调用（`scripts/e2e_console.py:1719-1753`）、契约面 `rings/e2e/reference.md:81,248-251,591-594`。**「执行在 Atlas 之外、按契约回传」的形态已存在**——但它不构成隔离消费面：采纳仓自管外部分支的执行、Atlas 只收报告（信封回传），Atlas 不驱动也不约束外部执行环境。这是判 G0 受益面说不清的依据，也是升室判据改写的前提（见 §5）。
- **真实「Atlas 在宿主触发非 Atlas 代码」的面**（评审 m5 纠正）盘点 = `atlas-prepare.mjs`（③ 钩子，Node，`scripts/e2e_console.py:272,1878-1895`、`RFC-20261103-10:26,51`）、external `command` / `run_case_command`、② 独立审查执行器（子代理）。E2E 生成器 `scripts/gen_e2e_scripts.py` 是确定性派生（无模型调用；`BACKLOG-execution-layer.md:54`）——不是「生成脚本」。
- **病案面（评审 M7 更正）**：`duty-review/bugs.md` 对「伤宿主|外发|沙箱|rm -rf」**零命中**，`duty-review/QUEUE.md` 仅本行自身命中（初稿误引「#90–#93 行」——该行号段现为其它条目，引文落空已删）。E2E 失败自动留证（`RFC-20261018-01`）管失败取证不是执行隔离。
- **防复读机边界（评审 m7/m8 修正）**：归档区 2026-10-18 裁决②「托管云沙盒会话不采」针对「验收依赖外部托管沙盒」（依赖外部服务，违反项目自足口径——该口气在 `shared/gates.md:100`「全局兜底软链修复 ⇒ WARN」；「依赖强度」是 QUEUE 归档区 2026-10-18 行的归纳）；**同域既有裁决 = LoopForge 行「其 Docker 沙盒执行面不采（防复读机裁决同族）」**（QUEUE 观察室 2026-11-27 行）——本行两件不翻案，只作本地轻量形态补位。**「本地 ⇒ 不冲突」只在「非托管云」意义上成立**：srt 的 OS 级机制本身带机器全局状态依赖（Linux Ubuntu 24.04 需改 sysctl，srt `:747`；Windows 须管理员安装 `:806,1090` + 专用本地账户 `:109`），这正是 G1「不比现状更合理」的一部分。

## 2. 机制拆解（README 证据，锚 = HEAD `47408b1` / `7053aac`，引文经评审逐字核）

### 2.1 anthropics/sandbox-runtime（OS 级，无容器——`:3`「without requiring a container」有据）

1. **OS 机制三轨**：macOS = `sandbox-exec` 动态生成 Seatbelt profile；Linux = bubblewrap + network namespace 移除 + 双 seccomp BPF（`:759` 系统调用清单）；Windows（alpha，`:726,786`）= 专用本地账户 + WFP 出口栅栏（按 SID）+ 写受限 token + NTFS ACE。
2. **网络 allow-only 默认拒**（`:122` 原文实核）：默认全拒、逐域白名单、host 侧代理执行白名单；DNS 解析结果二次校验拦 loopback / link-local / cloud metadata / 宿主自身地址 / 被拒 IP（`network.deniedResolvedAddresses`）。
3. **写盘 only-allow、deny 优先**（`:119-120,561-567` 实核）：写默认全拒（`allowWrite` 开洞、`denyWrite` > `allowWrite`）；读默认放行（`denyRead` 拒区 + `allowRead` 在拒区内重开，allowRead 胜）。**隐式洞（评审 m3 补）**：`:569` 列了隐式可写路径（stdio、`/tmp/claude`、`~/.npm/_logs`、`~/.claude/debug`）；`:119` 更具体 `denyRead` 仍拒；`:763` `allowAllUnixSockets` + `enableWeakerNestedSandbox` 同样关闭写拒（初稿只列了 `allowNestedUserNamespaces`）。
4. **凭据掩码（评审 M6 修正前置条件）**：`credentials` 掩码「**requires `network.tlsTerminate`**」（`:631` 原文）——即依赖 TLS 终止 MITM；`:622,624,632,843` 为豁免通道。
5. **违规按命令归因（评审 m1 收窄）**：per-commandId 网络白名单带 ≥128-bit 不可猜 id（`:369,381`）；`:381` 原文「this is attribution, not a boundary between concurrent commands of one session」；`:304` 归因载体沙内可写、`:302` 归因键默认取命令串前 100 字符——**作取证归因对照须注明「键由沙内进程自报，不防沙内伪造」**。
6. **fail-closed 配置面（附保留）**：settings 不可读/非法 = 报错而非静默回退默认（`:180-185`，Zod `:150`）。**但 srt 自身非一致 fail-closed**（评审 m2）：`:553`「If seccomp isn't available, sockets are unrestricted and a warning is shown」。
7. **自证面三件（评审 M3 改真原文，初稿引文系伪造已删）**：Windows 每会话探测出口栅栏、逃逸即拒启。**「双隔离必须同时在场」真实原文**（`:115`）：「Both filesystem and network isolation are required for effective sandboxing. Without file isolation, a compromised process could exfiltrate SSH keys or other sensitive files. Without network isolation, a process could escape the sandbox and gain unrestricted network access.」**Linux 规则时点**真实表述（`:593`）：「expanded to the entries that exist when the command is wrapped, so a file that appears later is not covered」。
8. **明示限制清单**：嵌套沙箱（Chromium/Electron/rootless podman）需 `allowNestedUserNamespaces: true` 且 voids denyWrite；Windows Schannel 系工具无法握手须跑沙箱外；macOS `allowAppleEvents` / `enableWeakerNetworkIsolation` 各开一条已文档化外泄通道（`:474` tlsTerminate、`:620` ignoreViolations 为豁免开关）。

### 2.2 pydantic/monty（解释器级——**worker 子进程池**，评审 M4 更正，非「进程内」）

1. **形态**：`docs_index.md:61` 原文「a sandbox is a checkout from a pool of worker subprocesses」；`:70-71` 隔离「enforced by the VM itself」——即**解释器级能力剥夺 + worker 子进程池**（非进程内嵌入式解释器）。
2. **无环境**（README `:27` 原文实核）：「Filesystem, environment variables and network do not exist inside the sandbox」——唯一出口 = 显式传入 host functions 与 mounts，沙内只见返回值。
3. **成本（评审 M4 更正归属）**：README `:25` 原文「around 1500ms for a sandbox service」——1500ms 是**远程 sandboxing service**（`docs_index.md:33-34` 表：本地 Docker 新建 195ms、合计 900ms）；warm pool <1ms 自报（未独立复核）。
4. **边界**：Python 3.15 **子集**；按设计缺 `socket` / `subprocess` / `multiprocessing` / `threading` / `ctypes`（`docs_limitations_index.md:153`）——**本就不是跑采纳仓既有代码的形态**；资源上限默认 No limit 须显式给（`docs_resource-limits.md:50-55`）；同类形态自列 Docker / Pyodide / WASI（README `:71-72`）——「现有三档」非「已集齐」（评审 m4）。
5. **生态位**：Pydantic AI「Code Mode」底座 + Logfire hosted Agent Sandboxes；三语言绑定（py / js / rust crate）。

## 3. 可抄件清单（观察级；判据口径 = 现行 G0/G1，非旧「无病案」门槛）

| # | 可抄件 | 迁移形态（若升室） | 现状判断 |
|---|---|---|---|
| S1 | 网络默认拒 + 逐域白名单 + DNS 二次校验 | E2E 外部执行面拟增「隔离条款」时的网络隔离参照（OS 级一档） | 挂本行升室判据（见 §5） |
| S2 | 写盘 only-allow + deny 优先、读写两轴默认方向相反；**附隐式可写路径清单与豁免开关代价**（评审 m3） | 同上文件系统参照；漏掉隐式洞等于没隔离——「先列隐式路径」纪律可抄 | 同上 |
| S3 | 凭据掩码 + proxy 侧重注入 | **前置条件 = TLS 终止 MITM**（`:631`，与 §4.3 不抄 `tlsTerminate` 一致）——**并入不抄件**（评审 M6） | 不抄 |
| S4 | per-commandId 违规归因 | 取证归因粒度对照；**注明键由沙内自报、不防伪造**（评审 m1） | 挂升室同批 |
| S5 | 配置非法即报错不静默兜底 | **更正（评审 m2）**：Atlas check 侧副本复算异常被吞（`scripts/atlas_check.py:595-596` 返回 None、`:641` 仅 full 路径）**不构成同向等价**；真正同向的只有 install 侧前置漂移门（`RFC-20261205-03`）；且 srt 自身 seccomp 缺失时放行（`:553`）——两侧都非一致 fail-closed | 观察，非已有等价 |
| S6 | ~~monty 进程内沙箱~~ | **无对应面（评审 M5 更正）**：③ 数据准备钩子是 `atlas-prepare.mjs`（Node，`e2e_console.py:272,1878-1895`），monty 是 Python 3.15 子集、缺 socket/subprocess 等——语言与形态双不匹配 | 删除 |

## 4. 不抄件及理由

1. **沙箱本体**（srt CLI / monty 运行时）：Atlas 现役执行面零隔离消费诉求（§1 病案面零命中）；引入即新增跨平台依赖与机器全局状态依赖（srt `:747,109,806`），五轴体验无净改善。
2. **`ignoreViolations` / `allowNestedUserNamespaces` / `allowAllUnixSockets`+`enableWeakerNestedSandbox` 类豁免通道**：豁免长期化撞 zerolang 行⑦「例外字节钉 + 定期审计」域对立面；Atlas 豁免对账面（ablate 保险型豁免，`skills/atlas-ablate/SKILL.md:207`）已有更严档。
3. **TLS 终止 MITM 实验**（`network.tlsTerminate`，`:474`）：证书信任面改造超出治理层边界；S3 凭据掩码依赖它（`:631`）故一并归此。
4. **宿主 hosted Agent Sandboxes**（Logfire）：托管云形态，直接撞归档区 2026-10-18 裁决② + LoopForge 行 Docker 沙盒不采同族。

## 5. RFC 起案建议

**不立**（按现行 G0/G1：`skills/atlas-ablate/SKILL.md:259-260`，G0 = 受益面、G1 = 合理性，真实病案是加分不是前提）：
- **G0（受益面）**：现役执行面（Playwright 直跑 / `atlas-prepare.mjs` / 2026-12-16 外部执行器分支〔采纳仓自管执行、Atlas 只收报告〕）零「隔离」需求实例，五轴（省 token / 更顺 / 更快 / 更准 / 更省心）无净改善，受益面说不清。
- **G1（合理性）**：引入 srt 或 monty 须新增跨平台依赖与机器全局状态依赖（srt `:747,109,806`；monty 语言不匹配），均不比现状更合理。
- **升室判据（评审 M2/m5/m6 改写）**：②/③ 自建执行层启动（`RFC-20261103-10` 执行半边移交）或 `e2e.external.targets[]` 契约拟增隔离条款 ⇒ 按 DR2 三档形态（gVisor/microVM〔google/ax 行，对 ②〕/ OS 级 / 解释器级）一并对照起决策行；提前判据（可单独升室）= Atlas 触发的宿主侧可执行面出现「伤宿主 / 外发网络」实证 ≥1。

## 6. 评审记录

**轮 1（2026-12-27，tech-proposal-reviewer 对抗评审，克隆实核并钉 HEAD `47408b1`/`7053aac`）**：**需修改后通过**——1 Critical + 7 Major + 10 Minor，**全部采纳、零否决、零存疑**。修订明细：
- C1：判据口径从已废止的「G1 无病案」改现行 G0/G1（`SKILL.md:259-260`）；
- M1：`RFC-20261103-10` ① 块改「双轨」+ 执行半边亦未移交（`:49`/`:105`）；
- M2：删「执行器迁出未启动 / 现役 = 本机 Playwright 直跑」失实表述，补 2026-12-16 外部执行器分支（`RFC-20261216-02`、`shared/gates.md:100`、`e2e_console.py:1719-1753`）与「为何不算消费面」；判据改写；
- M3：两处伪造「原文」换真引文（`:115` 双隔离原文 / `:593` wrap 时点原文）；
- M4：monty 改「解释器级（worker 子进程池）」（`docs_index.md:61`）；1500ms 归属改远程 sandboxing service（README `:25`、本地 Docker 195ms/900ms 表）；
- M5：S6 删除（monty 与 ③ 钩子语言/形态双不匹配）；
- M6：S3 并入不抄件（依赖 `network.tlsTerminate`，`:631`）；
- M7：删落空引文「#90–#93 行」，改 bugs.md 零命中实测；
- m1–m10：S4 归因注记 / S5 更正（`atlas_check.py:595-596` 异常吞 + `:641` 仅 full + srt `:553`）/ S2 隐式洞与豁免开关 / 「现有三档」改口径 / 升室判据对真实面（prepare.mjs / external command / ②）/ 同进退不对称修正 + 提前判据单列 / LoopForge 行同域裁决补引 / gates.md:100 锚更正 + 机器全局状态依赖代价 / HEAD 已钉（`git ls-remote` 可复现）/ 「平台夹具四轨」与 G0 锚位修正。
评审实核通过项：两仓许可证逐字、minimax 侧证（`ANALYSIS-20261220-02:6`）、归档区 2026-10-18 裁决②转述、`docs/limitations` 与 `docs/resource-limits.md` 存在、srt 多段逐字属实（`:122` 网络 / `:119-120,561-567` 读写 / `:180-185` 配置 / `:759` seccomp / `:109,824,865` Windows）、monty README `:27` 原文属实、Atlas 侧 `scripts/` 无 sandbox 命中。
