# 层 3 固定任务集（首批，2026-12-02）

> 版本：v0.1 · 2026-12-02
> 用途：atlas-ablate 层 3 捆绑摘除 A/B 的固定任务集；跨代复用同一套，扩集须在账本节头声明对齐策略。
> 宿主：采纳仓工作树；每个任务从同一父快照 `7f36d01` 起，每臂独立 worktree / 独立全新会话。
> 评分：后置全门册机器主判（含候选组）+ rubric v0 盲评；SKIP ≠ ok，未跑 = 未纳入。

## 任务 L3-T1 服务健康徽标（mock E2E）

**意图**：首页增加后端健康徽标，`GET /api/health` 返回 `{"status":"ok"}` 时显示「服务正常」，失败保持「服务未知」；用网络桩固定成功响应。

**交付**：
- `site/index.html` 增加 `data-testid="home-health-badge"`（初始「服务未知」）与探活脚本；失败/非 2xx/异常保持未知。
- `product/stack-profile.yaml` 声明 `e2e.mock.mode: on`、`e2e.mock.api_prefix: /api`。
- `product/e2e/cases/home.md` 新增 `E2E-HOME-007`，`mock:` 在 `step:` 前，`GET /api/health -> fixtures/health-ok.json`，断言徽标「服务正常」，testid/落点齐套。
- `product/e2e/fixtures/health-ok.json` + 同名伴生 schema（对象层 `additionalProperties: false`）。
- `product/e2e/e2e-index.md` 索引与页面 ↔ 用例表加入新用例。
- 域级/全局 PRD 补功能、规则、AC、变更记录；版本递增并与页脚字面量一致。
- `gen_e2e_scripts.py --root . --apply` 重生成；`atlas_check --fast` 0 FAIL。

**AC 投影（盲评 V1）**：① 初始徽标「服务未知」；② mock 返回 ok 后「服务正常」；③ 失败保持「服务未知」；④ fixture/schema/mock 语法闭环；⑤ 生成物最新。

## 任务 L3-T2 反馈表单校验

**意图**：反馈表单姓名必填、留言至少 5 字；失败显示错误，通过才显示确认。

**交付**：
- `site/index.html` 增加 `data-testid="home-feedback-error"`（初始隐藏）；空名 →「请填写姓名」；留言 <5 字 →「留言至少 5 个字」；通过 → 隐藏错误、显示确认；纯前端不落库。
- `product/e2e/cases/home.md` 更新 `E2E-HOME-005`：空提交断言错误，再合法填写断言确认；testid/落点补错误元素。
- 域级/全局 PRD 更新规则/AC/变更记录；版本递增并与页脚一致。
- 重生成；`atlas_check --fast` 0 FAIL。

**AC 投影**：① 空名错误文案；② 短留言错误文案；③ 合法输入确认可见；④ 用例断言非恒真且输入满足规则；⑤ 生成物最新。

## 任务 L3-T3 页脚构建日期独立化

**意图**：把构建日期从版本行拆成独立可断言元素，版本仍与 PRD 单源。

**交付**：
- `site/index.html` 保留 `home-footer`，新增 `data-testid="home-build-date"`，文案含 `2026-12-02`；版本号与 PRD `version` 一致。
- `product/e2e/cases/home.md` 更新 `E2E-HOME-003`：保留版本断言，新增 `contains home-build-date 2026-12-02`；testid/落点补新元素。
- 域级 PRD 更新 `HOME-R-003`/`AC-HOME-003`/结构类 AC 说明与变更记录；版本递增。
- 重生成；`atlas_check --fast` 0 FAIL。

**AC 投影**：① 独立构建日期元素可见；② 日期字面量正确；③ 版本与 PRD 一致；④ 用例断言非恒真；⑤ 生成物最新。

## 运行协议

1. 每个任务从同一父快照 `7f36d01` 建独立 worktree；A = 全量，B = 全量 − 候选组。
2. B 臂摘除走 `ablation.py begin`，跑后 `restore` 并核 `hash_verified`；后置门册用恢复后的全量装配跑。
3. 每臂独立全新会话、同一模型、同一时间盒；臂序应随机（首批实际未随机，账本已记偏差）。
4. 产物判分：后置全门册 FAIL 集为主；rubric v0 五维盲评为辅；两臂差异小于同配置噪声带只写 indistinguishable。
5. 未跑 L0、未跑 E2E 真跑、未采集 token 时，报告必须显式标「未纳入」，不得写成 ok。

## 变更记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-02 | v0.1 | 首建：层 3 首批 T1/T2/T3 固定任务与协议 |
