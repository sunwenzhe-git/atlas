#!/usr/bin/env python3
"""共享内核（`_support/`）的出厂测试 —— 单源守恒 + 结构唯一性 + 加载器行为。

依据（2026-10-12 单源批，ATLAS-UPSTREAM #198；`gates.md` 假绿测试义务）：
  * **黄金期望**：夹具 profile 文本经内核解析的结果 = 期望值 ⇒ 内核实现被改坏必红（M45）。
  * **结构唯一性守卫**：`def parse_profile` / `def parse_block` / `def strip_inline_comment` /
    `def yaml_scalar` 在整个包（scripts / validators / _support）**只准各出现在单源文件**——
    就地复制一份本地实现 ⇒ 红（M46，B197-1 漂移的结构根因守卫）。
  * **别名绑定**：消费者暴露的 `parse_profile` / `parse_block` 别名必须**就是**内核函数对象。
  * **加载器行为**：找不到 ⇒ 响亮 `FileNotFoundError`（不静默 None，M47）；同进程缓存同名同物。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


sys.path.insert(0, str(PKG_ROOT))
from _support.siblings import load_module  # noqa: E402

sp = load_module("stack_profile")
cb = load_module("case_block")
ac = load_module("ac_coverage")

# 冲突覆盖夹具：e2e 子块（§B101/B197-1/§5.8）+ backend_test + 行内注释 + 空值 + 引号 + 流式段
FIXTURE_PROFILE = """\
product: 测试产品   # 行内注释须剥
origin: greenfield
apps:
  - name: backend
    path: backend
    kind: backend
    role: landing
    stack: python
adapters:
  routes: null
  models: models
e2e:
  runner: node-playwright
  app_base_url: http://127.0.0.1:8000
  seed:
    mode: declare
    hook: scripts/seed.py
  app_login:
    endpoint: /api/v1/login/access-token
    storage_key: access_token
  mock:
    mode: on
    api_prefix: /api/v1
backend_test:
  command: uv run pytest backend/tests
  mode: advisory
impl_review:
  cli: ocr
  llm: null
"""

# 黄金期望（内核语义 = 原 gen 实现与 vsp 对齐版的最大公约）。
EXPECT = {
    "product": "测试产品",
    "origin": "greenfield",
    "apps": [{"name": "backend", "path": "backend", "kind": "backend",
              "role": "landing", "stack": "python"}],
    "adapters_routes": None,
    "adapters_models": "models",
    "e2e_runner": "node-playwright",
    "e2e_url": "http://127.0.0.1:8000",
    "seed_mode": "declare",
    "seed_hook": "scripts/seed.py",
    "login_endpoint": "/api/v1/login/access-token",
    "login_storage": "access_token",
    "mock_mode": "on",
    "mock_prefix": "/api/v1",
    "bt_command": "uv run pytest backend/tests",
    "bt_mode": "advisory",
}


def test_profile_golden_expectations() -> None:
    """黄金期望：夹具文本解析结果 = 期望值（内核被改坏 ⇒ 红；变异 M45 即删 e2e 子块分支）。"""
    d = sp.parse_profile(FIXTURE_PROFILE)
    e2e = d["e2e"]
    assert d["product"] == EXPECT["product"], d["product"]
    assert d["origin"] == EXPECT["origin"]
    assert d["apps"] == EXPECT["apps"], d["apps"]
    assert d["adapters"].get("routes") is None
    assert d["adapters"].get("models") == EXPECT["adapters_models"]
    assert e2e["runner"] == EXPECT["e2e_runner"]
    assert e2e["app_base_url"] == EXPECT["e2e_url"]
    assert e2e["seed"]["mode"] == EXPECT["seed_mode"]
    assert e2e["seed"]["hook"] == EXPECT["seed_hook"]
    assert e2e["app_login"]["endpoint"] == EXPECT["login_endpoint"]
    assert e2e["app_login"]["storage_key"] == EXPECT["login_storage"]
    assert e2e["mock"]["mode"] == EXPECT["mock_mode"]
    assert e2e["mock"]["api_prefix"] == EXPECT["mock_prefix"]
    assert d["backend_test"]["command"] == EXPECT["bt_command"]
    assert d["backend_test"]["mode"] == EXPECT["bt_mode"]
    assert d["impl_review"]["cli"] == "ocr"
    assert d["impl_review"]["llm"] is None


def test_profile_parses_backend_test_targets() -> None:
    """ABI v2.1：`backend_test.targets[]` 与 `apps` 同形的块列表必须逐字段读出。"""
    text = """\
backend_test:
  mode: enforce
  targets:
    - name: backend
      test_dir: backend/tests
      extractor: pytest
      result: .adapter-out/exec.ndjson
"""
    d = sp.parse_profile(text)
    assert d["backend_test"]["targets"] == [{
        "name": "backend",
        "test_dir": "backend/tests",
        "extractor": "pytest",
        "result": ".adapter-out/exec.ndjson",
    }]


def test_profile_scalar_forms() -> None:
    """标量口径：null 家族 → None、引号剥离、顶层标量结束当前段（不吞进上一段）。

    null 家族只认 `null` / `~` / 空（2026-10-16 收窄，RFC-20261015-02）：裸 `none` 是
    **合法字符串**（`e2e.app_login.mode: none` = 靶场无访问门的显式声明，必须原样读出）——
    旧口径把它也归入 null ⇒ mode 被吞成 None，缺省判据读成 `real`（变异 M72：把收窄去掉
    ⇒ 本用例的第二组断言红）。
    """
    d = sp.parse_profile("prototype: null\norigin: adopt\ne2e:\n  runner: node-playwright\n")
    assert d["prototype"] is None
    assert d["origin"] == "adopt"          # 顶层标量结束段 —— 不吞进 prototype
    assert d["e2e"]["runner"] == "node-playwright"
    assert sp.yaml_scalar("'x'") == "x"
    assert sp.yaml_scalar("~") is None
    assert sp.strip_inline_comment("a: b   # 注释") == "a: b"
    # 裸 `none` 收窄后的口径：是字符串不是 null（None 同判——两种 Python 风写法都不是 null）
    assert sp.yaml_scalar("none") == "none"
    assert sp.yaml_scalar("None") == "None"
    assert sp.parse_profile("e2e:\n  app_login:\n    mode: none\n")["e2e"]["app_login"]["mode"] == "none"


def test_block_golden_and_shape() -> None:
    """用例块黄金期望：键空间 / `- ` 归集 / 带值追加 / 标量键（= 迁移前两处实现的语义）。"""
    body = """id: E2E-LOGIN-001
intent: 登录落列表
pages:
- login
precondition:
- 已登录
step:
- goto /login
- click btn-1
expected:
- visible title-1
- text title-1 欢迎
testid:
- login-page
"""
    d = cb.parse_block(body)
    assert d["pages"] == ["login"]
    assert d["precondition"] == ["已登录"]
    assert d["step"] == ["goto /login", "click btn-1"]
    assert d["expected"] == ["visible title-1", "text title-1 欢迎"]
    assert d["testid"] == ["login-page"]
    assert d["id"] == "E2E-LOGIN-001"      # 键空间外的标量键
    assert d["intent"] == "登录落列表"
    assert set(d) >= {"pages", "precondition", "seed", "mock", "step", "expected", "testid"}
    # 带值追加形态（`pages: login`）后当前键仍为 pages ⇒ 后续 `- ` 行继续归入（边缘语义，如实钉住）
    d2 = cb.parse_block("pages: login\n- extra\n")
    assert d2["pages"] == ["login", "extra"]
    # `testid` 空值写法归一（2026-12-16，issue #100 / D226，变异 M336）：`testid:` / `testid: []` /
    # `testid: ""` / 仅注释同义为空清单——不归一会得到 `["[]"]` 这类真值假项（骗过非空判据、
    # 生成器去等不存在的 id）。只丢占位项，列表项的行内说明照旧保留。
    for body in ("testid:\n", "testid: []\n", 'testid: ""\n', "testid:   # 只有注释\n"):
        assert cb.parse_block("id: E2E-X-001\n" + body)["testid"] == [], body
    assert cb.parse_block("testid:\n- home-cta-btn   # 说明\n")["testid"] == ["home-cta-btn   # 说明"]


def test_block_scalar_strips_inline_comment_list_item_keeps_note() -> None:
    """I1（2026-10-16，issue #R1）：**标量键**的行内 `#` 注释被剥（机器面取值），
    **列表项逐字节不变**（其 `#` 是给人读的 note，由消费侧 `parse_line` 单点消费）。

    坏输入必红（变异 M83）：把标量分支还原为 `d[k] = v` ⇒ 第一条断言红
    （`/x/1   # 说明` 被整段当值，再作为 JS 字面量发射）。
    """
    d = cb.parse_block("守卫: /x/1   # 说明\nstep:\n- goto /x   # note\nintent: 一  # 二\n")
    assert d["守卫"] == "/x/1"                  # 标量：剥注释
    assert d["intent"] == "一"                  # 标量：剥注释（同口径）
    assert d["step"] == ["goto /x   # note"]    # 列表项：逐字节不变


def test_pure_api_block_predicate_and_line_verb() -> None:
    """纯接口用例判据（契约 §5.5，issue #100 / `DESIGN.md` D226）：**单源在内核**，两消费者共用。

    `line_verb` 取列表项的动词词位：先剥行内 `#` 说明（同一函数对象），再剥行首
    `after:<N>` / `initial:` / `unchanged:` —— 与生成器 `split_prefix` → `parse_line` 链同结论
    （平价断言防两处前缀文法漂移）。`is_pure_api_block`：`expected` 至少一条且全为 `api`、
    `step` 非空且全为无元素参数的动作动词；任一条越界即 False。
    """
    assert cb.line_verb('api GET /healthz -> json status "ok"   # 说明') == "api"
    assert cb.line_verb("after:1 api GET /healthz -> status 200") == "api"
    assert cb.line_verb("unchanged: visible a-btn") == "visible"
    assert cb.line_verb("initial:") == ""
    assert cb.line_verb("") == ""
    gen = _load("gen_e2e_scripts", "scripts/gen_e2e_scripts.py")
    for raw in ("visible a-b   # 说明", "after:2 text a-b 值", "initial: count a-b 0",
                "unchanged: enabled a-b", "goto /x", "", "   # 纯说明",
                "after:1 initial: api GET /x -> status 200", "initial: after:1 api GET /x",
                "after:1 "):
        _kind, rest = gen.split_prefix(raw)
        assert cb.line_verb(raw) == gen.parse_line(rest)[0], raw

    assert cb.is_pure_api_block(
        {"step": ["goto /"], "expected": ['api GET /healthz -> json status "ok"']}) is True
    assert cb.is_pure_api_block(
        {"step": ["refresh", "send POST /a -> capture id data.id"],
         "expected": ["after:2 api GET /a/$id -> status 200"]}) is True
    for not_pure in (
        {"step": ["goto /"], "expected": ["api GET /a -> status 200", "visible a-btn"]},  # 混入元素断言
        {"step": ["goto /", "click a-btn"], "expected": ["api GET /a -> status 200"]},    # 混入元素步骤
        {"step": ["goto /"], "expected": ["request app.a data.ok true"]},                 # 只有被动断言
        {"step": ["goto /"], "expected": []},                                             # 无断言
        {"step": [], "expected": ["api GET /a -> status 200"]},                           # 无步骤
    ):
        assert cb.is_pure_api_block(not_pure) is False, not_pure


def test_hash_guard_value_preserved_across_lf_crlf_bom_and_backslash() -> None:
    """2026-12-01：`守卫: #/...` 的值首 `#` 是 hash 路由值，不是注释起点。

    口径（R1 的补丁）：行首 `#/` / `#\\` 保留为**值**；整行注释 `# 说明` 与
    `值 # 注释` 仍按注释剥除。CRLF / BOM / 反斜杠样本必须与 LF 结果一致
    （Windows 分片与 macOS 分片同解析）。
    """
    body = "守卫: #/app/agent/detail/wf-e2e-fixture\nstep:\n- goto /app/agent/detail\n落点:\n- btn C:\\repo\\a.tsx\n"
    d = cb.parse_block(body)
    assert d["守卫"] == "#/app/agent/detail/wf-e2e-fixture"
    assert d["落点"] == ["btn C:\\repo\\a.tsx"]
    assert cb.parse_block(body.replace("\n", "\r\n")) == d
    assert cb.parse_block("\ufeff" + body.replace("\n", "\r\n")) == d
    win = cb.parse_block("守卫: #\\app\\agent\\detail\r\n")
    assert win["守卫"] == "#\\app\\agent\\detail"
    assert sp.strip_inline_comment("# 纯注释") == ""
    assert sp.strip_inline_comment("值 # 注释") == "值"
    assert sp.strip_inline_comment("#/app/x # 说明") == "#/app/x"


def test_strip_inline_comment_is_one_function_object() -> None:
    """I3（2026-10-16，issue #R1/#R3/#F5）：「剥注释」口径全局只有**一个函数对象**
    （不是等价实现）—— 四消费者（内核 / 块体解析器 / 生成器 / 索引校验器）同一对象。

    这是「无共享通道 ⇒ 就地复制」的结构守卫：引用别名合法，**第二次实现**（哪怕输出
    相同）非法；`test_definitions_are_single_sourced` 从 `def <name>(` 面扣，本钉从
    对象同一性面扣（两面互补）。
    """
    gen = _load("gen_e2e_scripts", "scripts/gen_e2e_scripts.py")
    idx = _load("validate_e2e_index", "validators/validate_e2e_index.py")
    assert cb.strip_inline_comment is sp.strip_inline_comment
    assert gen.strip_inline_comment is sp.strip_inline_comment
    assert idx.strip_inline_comment is sp.strip_inline_comment


def test_no_second_comment_stripping_implementation_in_line_parsers() -> None:
    """D94 ③ 残余清偿（2026-10-17，变异 MB8）：**同一文件内不得再有第二份剥注释口径**。

    对象同一性钉（上一条）只能证明「别名指向同一对象」，证明不了「没人另写一份」
    —— `_code()` 曾是活样本：它有 `strip_inline_comment` 的别名在手，却仍写着
    `line.split("#", 1)[0].strip()`（任何 `#` 都截断），把 `/console/#/…` 这类路径砍断。
    本钉从**形态**面扣：行解析器（校验器 / 生成器）的**代码行**里不得出现 `split("#"`。

    变异 **MB8**：把 `_code()` 退回 `split("#", 1)[0]` ⇒ 本钉红。
    """
    offenders = []
    for rel in ("validators/validate_e2e_index.py", "scripts/gen_e2e_scripts.py"):
        for i, line in enumerate((PKG_ROOT / rel).read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.startswith("#") or 'split("#", 1)[0]' in s and s.startswith("#"):
                continue          # 注释行不算实现
            if 'split("#"' in line:
                offenders.append(f"{rel}:{i}")
    assert not offenders, f"发现第二份剥注释口径（应用 `_code()` / `strip_inline_comment`）：{offenders}"


def test_definitions_are_single_sourced() -> None:
    """结构唯一性守卫（M46）：四个共享函数在全包只准各有一处定义（单源文件）。

    「无共享通道 ⇒ 就地复制」是 B197-1 漂移的结构根因；本守卫把根因钉死：
    任何文件（scripts/ validators/ _support/）里按 `def <name>(` 出现第二处 ⇒ 红。
    """
    allowed = {
        "parse_profile": "_support/stack_profile.py",
        "strip_inline_comment": "_support/stack_profile.py",
        "yaml_scalar": "_support/stack_profile.py",
        "parse_block": "_support/case_block.py",
        "parse_dims_cell": "_support/ac_coverage.py",
        "parse_dim_token": "_support/ac_coverage.py",
        "parse_dims_list": "_support/ac_coverage.py",
        "iter_md_tables": "_support/ac_coverage.py",
        "split_md_row": "_support/ac_coverage.py",
        "has_dim_claim": "_support/ac_coverage.py",
        "unknown_dim_tokens": "_support/ac_coverage.py",
    }
    found: dict[str, list[str]] = {k: [] for k in allowed}
    for sub in ("scripts", "validators", "_support"):
        for f in sorted((PKG_ROOT / sub).rglob("*.py")):
            if "__pycache__" in str(f):
                continue
            rel = f.relative_to(PKG_ROOT).as_posix()
            text = f.read_text(encoding="utf-8")
            for fn in allowed:
                if re.search(rf"^def {fn}\(", text, re.M):
                    found[fn].append(rel)
    bad = {fn: files for fn, files in found.items() if files != [allowed[fn]]}
    assert not bad, f"共享函数出现第二处定义（单源纪律被破坏）：{bad}"


def test_kernel_reverse_dependencies_are_ratcheted() -> None:
    """分层棘轮（2026-11-17 F3）：`_support/` 不得加载 `validators/`，现存处数只许减不许增。

    这是**已知的分层倒置**（内核 → 校验器），靠惰性加载掩盖环，不是设计意图。
    本批不拆（抽 `_support/e2e_index_core.py` 属排序 P3 / 2B），只把现状钉死：
    数量或位置（文件 + 校验器名）任何变化 ⇒ 红；要动就先拆掉旧的，别扩清单。
    """
    allowlist = {
        ("_support/solution_e2e.py", "validate_e2e_index"): (
            6,
            "索引/分片解析复用校验器的 tables / MAIN_COLUMNS / gather_shards（同一份解析，"
            "不另写）；拆到 _support/e2e_index_core.py 属 2026-11-17 排序 P3（2B），"
            "会同时改 validator 顶部 1 段与 solution_e2e 6 处调用，本批不拆",
        ),
    }
    edges: dict[tuple[str, str], int] = {}
    pattern = re.compile(
        r"""(?:load_module|_load_sibling)\(\s*['"]((?:validate_)\w+)['"]""")
    for f in sorted((PKG_ROOT / "_support").glob("*.py")):
        for name in pattern.findall(f.read_text(encoding="utf-8")):
            key = (f"_support/{f.name}", name)
            edges[key] = edges.get(key, 0) + 1
    expected = {key: count for key, (count, _) in allowlist.items()}
    assert edges == expected, (
        "反向依赖清单变了：新增 / 移动 `_support → validators` 都必须先拆旧的，不要扩清单。\n"
        f"  实际: {edges}\n  允许: {expected}")
    for key, (count, reason) in allowlist.items():
        assert count > 0 and reason.strip(), f"{key} 的登记必须写明为什么现在拆不掉"


def test_consumer_aliases_are_the_kernel_objects() -> None:
    """消费者暴露的别名必须就是内核函数对象（防「引用另一份实现」的再引入）。"""
    gen = _load("gen_e2e_scripts", "scripts/gen_e2e_scripts.py")
    vsp = _load("validate_stack_profile", "validators/validate_stack_profile.py")
    idx = _load("validate_e2e_index", "validators/validate_e2e_index.py")
    assert gen.parse_profile is sp.parse_profile
    assert gen.parse_block is cb.parse_block
    assert gen.strip_inline_comment is sp.strip_inline_comment
    assert vsp.parse_profile is sp.parse_profile
    assert vsp.strip_inline_comment is sp.strip_inline_comment
    assert vsp.yaml_scalar is sp.yaml_scalar
    assert idx.parse_block is cb.parse_block
    assert idx.strip_inline_comment is sp.strip_inline_comment
    assert idx.parse_dims_cell is ac.parse_dims_cell


def test_ac_coverage_parsers_golden_and_table_parity() -> None:
    """D153：维度 token 口径 golden + Markdown 表切分与 E2E 门 parity。"""
    golden = {
        "C01-C02": {"C01", "C02"},
        "C01正常流": {"C01"},
        "N/A": set(),
        "": set(),
        "C99": set(),
        "C01": {"C01"},
        "C01-C03": {"C01", "C02", "C03"},
    }
    for raw, expected in golden.items():
        dims, _looks = ac.parse_dims_cell(raw)
        assert dims == expected, raw
    assert ac.parse_dims_cell("C99")[1] is True
    assert ac.parse_dims_cell("N/A")[1] is False
    assert ac.parse_dim_token("C01") == "C01"
    assert ac.parse_dim_token("C01正常流") is None
    assert ac.parse_dims_list(["C01", "C02"])[0] == {"C01", "C02"}
    assert ac.parse_dims_list("C01,C02")[0] == {"C01", "C02"}
    assert ac.parse_dims_list(["C01正常流"])[1] == ["C01正常流"]
    assert ac.parse_dims_list({"C01"})[2] is False

    sample = "| a | b |\n|---|---|\n| 1 | 2 |\n\ntext\n| c |\n|---|\n| 3 |\n"
    idx = _load("validate_e2e_index", "validators/validate_e2e_index.py")
    assert list(ac.iter_md_tables(sample)) == idx.tables(sample)


def test_ac_coverage_golden_file() -> None:
    """D153：7 组语料固定 golden（防解析口径静默漂移）。"""
    path = PKG_ROOT / "tests" / "fixtures" / "e2e_coverage_dims_golden.json"
    golden = json.loads(path.read_text(encoding="utf-8"))
    for case in golden["parse_dims_cell"]:
        dims, looks = ac.parse_dims_cell(case["raw"])
        assert sorted(dims) == sorted(case["dims"]), case
        assert bool(looks) is case["looks"], case


def test_loader_fails_loud_when_missing() -> None:
    """加载器：找不到 ⇒ 响亮 FileNotFoundError（不静默 None —— M47 变异点）。"""
    try:
        load_module("no_such_module_xyz_2026")
    except FileNotFoundError as exc:
        assert "no_such_module_xyz_2026" in str(exc)
    else:
        raise AssertionError("缺失模块未响亮报错（静默继续 = 门失效）")


def test_loader_caches_same_object() -> None:
    """加载器缓存：同名二次加载返回同一模块对象（防同进程双加载分叉）。"""
    a = load_module("stack_profile")
    b = load_module("stack_profile")
    assert a is b is sp


def test_e2e_external_profile_parsing_and_case_block() -> None:
    """RFC-20261216-02：stack_profile 解析 e2e.external.targets[] 与 case_block exec_ref/external 路由。"""
    prof = sp.parse_profile("""
product: demo
e2e:
  runner: hybrid
  app_base_url: http://127.0.0.1:3000
  external:
    targets:
      - name: svc-a
        target_env: local
        probe_tcp: 127.0.0.1:9000
        result: .adapter-out/svc-a.json
        adapter_paths: [scripts/ext_a.py, scripts/common.sh]
        timeout_s: 90
      - name: svc-b
        probe_command: python3 scripts/probe_b.py
        result_command: python3 scripts/res_b.py
        adapter_paths:
          - scripts/ext_b.py
        zombie_key: keep-me-for-validator
""")
    e2e = prof["e2e"]
    assert e2e["runner"] == "hybrid"
    targets = e2e["external"]["targets"]
    assert [t["name"] for t in targets] == ["svc-a", "svc-b"]
    assert targets[0]["adapter_paths"] == ["scripts/ext_a.py", "scripts/common.sh"]
    assert targets[1]["adapter_paths"] == ["scripts/ext_b.py"]
    assert targets[1]["zombie_key"] == "keep-me-for-validator"

    assert cb.parse_external_route("external:svc-a") == "svc-a"
    assert cb.parse_external_route("external:") == ""
    assert cb.parse_external_route("/orders") is None
    assert cb.parse_external_route("external:BAD_CAP") == ""
    assert cb.is_valid_exec_ref("pkg/suite#TestCreate")
    assert not cb.is_valid_exec_ref("")
    assert not cb.is_valid_exec_ref("has space")

    parsed = cb.parse_block("id: E2E-EXT-001\nexec_ref: pkg/suite#TestCreate # 注释\n")
    assert parsed["exec_ref"] == "pkg/suite#TestCreate"


def test_e2e_external_freshness_dirty_surfaces_and_probe_gate(tmp_path) -> None:
    """RFC-20261216-02：新鲜度门的脏面 = 暂存面 ∪ 工作树面；申报面不得整体豁免 E2E 判分资产。

    变异证明 M342：① 脏面退回只取 `git diff`（漏掉 `git add` 未提交的改动）；
    ② `local_dirty_paths` 允许申报 `product/` 整目录豁免。
    """
    import subprocess as sp_

    ext = load_module("e2e_external")
    root = tmp_path / "repo"
    (root / ".atlas").mkdir(parents=True)
    (root / "product" / "e2e" / "cases").mkdir(parents=True)
    case = root / "product" / "e2e" / "cases" / "svc.md"
    case.write_text("# svc\n", encoding="utf-8")

    def git(*args: str) -> None:
        sp_.run(["git", *args], cwd=str(root), check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", ".")
    git("commit", "-qm", "init")

    head, half, undeclared, err = ext._git_head_and_dirty(root)
    assert err is None and head and not (half or undeclared)

    # 全暂存（index ≠ HEAD，工作树 == index）必须算脏
    case.write_text("# svc changed\n", encoding="utf-8")
    git("add", "product/e2e/cases/svc.md")
    head, half, undeclared, err = ext._git_head_and_dirty(root)
    assert err is None
    assert "product/e2e/cases/svc.md" in (half + undeclared), (half, undeclared)

    # 申报面不得把 E2E 判分资产整体豁免（用**未暂存**改动，才真正走申报面判断）
    git("commit", "-qm", "staged-change")
    case.write_text("# svc changed again\n", encoding="utf-8")
    (root / ".atlas" / "config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - product/\n", encoding="utf-8")
    head, half, undeclared, err = ext._git_head_and_dirty(root)
    assert err is None
    assert "product/e2e/cases/svc.md" in (half + undeclared), (half, undeclared)

    # 申报面仍可豁免真正的常驻本地脏面（非判分资产）
    (root / "notes.txt").write_text("local\n", encoding="utf-8")
    (root / ".atlas" / "config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - notes.txt\n", encoding="utf-8")
    head, half, undeclared, err = ext._git_head_and_dirty(root)
    assert err is None and "notes.txt" not in (half + undeclared), (half, undeclared)

    # 声明 command 却无任何探针 ⇒ 不得当作「就绪」（否则靶场没起会被报成用例失败）
    ok_no_probe, why = ext.probe_target({"name": "svc", "command": "true"}, root)
    assert ok_no_probe is False and "probe_tcp" in why
    ok_offline, _ = ext.probe_target(
        {"name": "svc", "result": ".adapter-out/a.json"}, root)
    assert ok_offline is True
