#!/usr/bin/env python3
"""出厂测试 —— `3509 §B87`（变异证明工具）与 `§B90`（薄桩在 adopt 下列两块）。

只为这两条新增/改动的**工具**钉行为；各环校验器的测试在 `test_validators.py`。
"""
from __future__ import annotations

import ast
import importlib.util
import inspect
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from _platform import is_windows

PKG_ROOT = Path(__file__).resolve().parents[1]
# adapters/tests.py 的运行命令按平台取名（Windows 原生没有 python3）
PYTEST_CMD = "python -m pytest" if is_windows() else "python3 -m pytest"


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mp = load("mutation_proof", "scripts/mutation_proof.py")
stub = load("gen_testid_stub", "scripts/gen_testid_stub.py")
rel = load("release_tool", "scripts/release.py")


# ---------------------------------------------------------------- B87 变异证明工具

def test_mutation_proof_happy_path() -> None:
    """基线 GREEN → 注入 RED → 逐字节还原 → GREEN ⇒ 构成证据。

    变异：让 `proof` 不再校验「还原后必须绿」⇒ 末一段断言红。
    """
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        t = td / "gate.txt"
        t.write_bytes(b"ok\n")
        state = {"injected": False}

        def run():
            return (1, "red\n") if state["injected"] else (0, "green\n")

        def mutate(b: bytes) -> bytes:
            state["injected"] = True
            out = b.replace(b"ok", b"bad")
            # 还原发生在 proof 内部，这里用「注入标记」模拟门的红；还原后由 run 侧复位
            return out

        def run_and_reset():
            # 第一次调用（基线）后不变；注入后红；还原后（字节已回）自动复位
            if state["injected"] and t.read_bytes() == b"ok\n":
                state["injected"] = False
            return run()

        assert mp.proof("happy", t, mutate, run_and_reset, td / "out") is True
        report = (td / "out" / "happy.txt").read_text(encoding="utf-8")
        assert report.count("sha256") >= 2
        # 2026-10-17 独立评审：报告必须含**注入 diff** —— 否则「反向破坏的是不是自述那一处」
        # 无法独立复现，证据止于作者自述（现场实例：某轮变异自述「判据被绕过 ⇒ status 变 ok」，
        # 注入后实际红因是夹具缺字段导致的运行期崩，从未触到该断言）。
        assert "## 注入 diff" in report, report
        assert "-ok" in report and "+bad" in report, report


def test_mutation_proof_rejects_noop_mutation() -> None:
    """注入**没有改变字节** ⇒ 抛 `MutationNotApplied`（`§B87` 的假阴性防线）。

    变异：把这条防线去掉（不再比较 mutated == before）⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        t = td / "gate.txt"
        t.write_bytes(b"ok\n")
        try:
            mp.proof("noop", t, lambda b: b, lambda: (0, "green\n"), td / "out")
        except mp.MutationNotApplied:
            return
        raise AssertionError("锚点未命中却未抛 MutationNotApplied —— 会造出「门不咬」的假阴性")


def test_mutation_proof_reports_not_a_proof_when_gate_is_toothless() -> None:
    """注入后门**仍绿** ⇒ 本切片不构成证据（返回 False）。"""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        t = td / "gate.txt"
        t.write_bytes(b"ok\n")
        assert mp.proof("toothless", t, lambda b: b.replace(b"ok", b"bad"),
                        lambda: (0, "green\n"), td / "out") is False


def test_mutation_proof_baseline_must_be_green() -> None:
    """基线本来是红的 ⇒ 本切片作废（返回 False），不拿它当证据。"""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        t = td / "gate.txt"
        t.write_bytes(b"ok\n")
        assert mp.proof("baseline-red", t, lambda b: b.replace(b"ok", b"bad"),
                        lambda: (1, "red\n"), td / "out") is False


# ---------------------------------------------------------------- B90 薄桩两块清单

def _mk_adopt_root(td: Path, *, real: dict, proto: dict) -> Path:
    root = td
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(
        "product: 夹具\norigin: adopt\napps:\n  - name: web\n    path: web\n"
        "    kind: frontend\n    role: landing\n    stack: 展示\n"
        "adapters:\n  routes: null\nprototype:\n  dir: product/prototype\n"
        "e2e:\n  runner: python-playwright\n", encoding="utf-8")
    for rel, text in real.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (root / "product" / "prototype").mkdir(parents=True, exist_ok=True)
    for name, ids in proto.items():
        (root / "product" / "prototype" / name).write_text(
            "<main>" + "".join(f'<b data-testid="{i}"></b>' for i in ids) + "</main>",
            encoding="utf-8")
    return root


def test_stub_lists_want_and_actual_blocks() -> None:
    """E1 薄桩两块：① 分片应然（实现者的命名依据）② 前端实然（现状）。

    变异：只列第二块 ⇒ 应然名字从薄桩消失 ⇒ 红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = _mk_adopt_root(
            Path(td),
            real={"web/src/Page.vue": '<b data-testid="voices-page"></b>'},
            proto={"voices.html": ["voices-page", "voices-new-btn"]},
        )
        # 用例分片引用 voices-page 与 voices-new-btn ⇒ 第一块（应然）两行
        d = root / "product" / "e2e" / "cases"
        d.mkdir(parents=True, exist_ok=True)
        (d / "voices.md").write_text(
            "## E2E-VOICES-001 x\n\n```atlas-case\nid: E2E-VOICES-001\nstep:\n"
            "  - click voices-page\n  - click voices-new-btn\n```\n", encoding="utf-8")
        text, n = stub.render(root, ["web"])
        assert "## 第一块：分片应然" in text, text
        assert "## 第二块：前端实然" in text, text
        first = text.split("## 第二块", 1)[0]
        assert "`voices-new-btn`" in first, "应然名字没进第一块"
        assert n == 2, f"应然计数应 = 2，实际 {n}"
        second = text.split("## 第二块：前端实然", 1)[1]
        assert "`voices-page`" in second and "`voices-new-btn`" not in second, second


def test_stub_frontend_empty_lists_empty_actual() -> None:
    """前端无 data-testid ⇒ 第二块（实然）空标注；第一块（应然）照常（实现者的依据）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: 夹具\napps:\n  - name: web\n    path: web\n"
            "    kind: frontend\n    role: landing\n    stack: 展示\n", encoding="utf-8")
        d = root / "product" / "e2e" / "cases"
        d.mkdir(parents=True)
        (d / "voices.md").write_text(
            "## E2E-VOICES-001 x\n\n```atlas-case\nid: E2E-VOICES-001\nstep:\n"
            "  - click voices-page\n```\n", encoding="utf-8")
        text, n = stub.render(root, ["web"])
        assert n == 1
        assert "| （空） | 前端暂无 `data-testid`（全部页未实现） |" in text, text


def test_f23_tests_adapter_python3_m_pytest() -> None:
    """F23（R6「融与化」）：adapters/tests.py 探测到 pytest 配置时输出 python3 -m pytest 命令形态。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: legacy-test\norigin: adopt\napps:\n  - name: svc\n    path: svc\n    kind: backend\n",
            encoding="utf-8",
        )
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        svc = root / "svc"
        svc.mkdir(parents=True)
        (svc / "test_notes.py").write_text("def test_x(): pass\n", encoding="utf-8")
        out_json = root / "tests.json"

        cmd = [
            sys.executable,
            str(PKG_ROOT / "adapters" / "tests.py"),
            "--root", str(root),
            "--out", str(out_json),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        data = json.loads(out_json.read_text(encoding="utf-8"))
        assert data["adapter_version"] == "0.4.0"
        assert len(data["items"]) == 1
        assert data["items"][0]["run_command"] == PYTEST_CMD


def test_f30_assembly_cover_in_sync_with_install_sh() -> None:
    """F30（R7，2026-10-15）：pkg_digest 装配集白名单 ⇔ install.py 拷贝清单**双向同步钉**
    （防将来新增拷贝目录自成摘要盲区；含 docs-only 改动不再激发装配版本回环）。
    2026-11-03（RFC-20261103-04 第 4 步）：装配单源迁 install.py，解析对象同步。"""
    import pytest

    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        pytest.skip("包内无 install.py（副本态）——同步钉要求源包态执行")
    import importlib.util

    spec = importlib.util.spec_from_file_location("pkg_digest", PKG_ROOT / "scripts" / "pkg_digest.py")
    pd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pd)

    install_txt = install_py.read_text(encoding="utf-8")
    m = re.search(r"pkg_dirs = \[(.*?)\]", install_txt, re.S)
    assert m, install_txt
    pkg_dirs = set(re.findall(r'"([^"]+)"', m.group(1)))
    cover = set(pd.ASSEMBLY_COVER_DIRS)

    # ① install.py pkg_dir 清单里的每一笔必须都在摘要白名单
    missing = pkg_dirs - cover - {"LICENSE"}
    assert not missing, f"install.py 拷贝了 {missing}，pkg_digest 未覆盖（摘要盲区）"
    # ①b（RFC-20261114-01 评审 M1 补反向）摘要白名单不得含 pkg_dirs 之外的装配目录——
    #   摘要口径只遍历装配集（pkg_digest 自述不变量）；skills/* 与 agents/ 走 [2/6] 拷贝集是
    #   仅有的两个合法超出（agents 入摘要：RFC-20261226-01 §2.1）。
    #   防「摘了 pkg_dirs 摘不掉 cover」的静默死重：白名单里的目录被摘 ⇒ 本钉红。
    extra = cover - pkg_dirs - {"skills", "agents"}
    assert not extra, f"pkg_digest 覆盖 {extra}，install.py 已不装配（摘要口径死重）"
    # ② skills/* 与 agents/ 是 [2/6] 拷贝集（不在 pkg_dir 循环）⇒ 必须也在白名单
    assert "skills/" in install_txt and "skills" in cover
    assert (PKG_ROOT / "agents").is_dir() and "agents" in cover
    # ③ 非装配文件不进摘要：临时 math clone 中仅 docs 改动 ⇒ digest 不变
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for d in ("scripts", "docsx".replace("docsx", "docs")):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / "scripts" / "x.py").write_text("# keep\n", encoding="utf-8")
        (root / "docs" / "readme.md").write_text("docs v1\n", encoding="utf-8")
        (root / "CHANGELOG.md").write_text("v1\n", encoding="utf-8")
        d1 = pd.digest(root)
        (root / "docs" / "readme.md").write_text("docs v2\n", encoding="utf-8")
        (root / "CHANGELOG.md").write_text("v2\n", encoding="utf-8")
        (root / "scripts" / "x.py").write_text("# changed\n", encoding="utf-8")
        d2 = pd.digest(root)
        assert d1 != d2, "装配集内文件变化必须摘摆动"
        # docs 文件变动带同 change 一样受 scripts 驱动，拆分到纯净场景：
        with tempfile.TemporaryDirectory() as t2:
            root2 = Path(t2)
            (root2 / "scripts").mkdir(parents=True)
            (root2 / "scripts" / "x.py").write_text("# keep\n", encoding="utf-8")
            (root2 / "docs").mkdir(parents=True)
            (root2 / "docs" / "readme.md").write_text("v1\n", encoding="utf-8")
            d3 = pd.digest(root2)
            (root2 / "docs" / "readme.md").write_text("v2\n", encoding="utf-8")
            assert pd.digest(root2) == d3, "非装配集文件变动不得摆动摘要（F8 关门）"


def _load_pkg_digest():
    return load("pkg_digest", "scripts/pkg_digest.py")


def test_f37_digest_covers_files_under_node_modules_prefix() -> None:
    """F37（2026-10-15）：源包位于 npm 全局安装路径 `<prefix>/lib/node_modules/<pkg>` 时，
    摘要必须**非空且随内容变**。

    旧口径拿**绝对** parts 判 `SKIP_DIRS` ⇒ 每个文件都命中 `node_modules` 被滤掉 ⇒
    摘要恒为 `sha256('')[:16]`，而 install.sh 落戳与 atlas_check 重算两侧同错 ⇒ 恒等 ⇒
    「装配版本」门在任何内容漂移下都不报红（issue #1 现场实证）。本钉把「装配版本」门
    从「只会通过的门」拽回可证伪。
    """
    import hashlib

    pd = _load_pkg_digest()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "lib" / "node_modules" / "atlas-project-harness"
        (root / "shared").mkdir(parents=True)
        (root / "shared" / "closeout.md").write_text("v1\n", encoding="utf-8")
        d1 = pd.digest(root)
        assert d1 != hashlib.sha256(b"").hexdigest()[:16], "空摘要 ⇒ 门恒等恒 ok（F37 病根）"
        (root / "shared" / "closeout.md").write_text("v2\n", encoding="utf-8")
        assert pd.digest(root) != d1, "改装配集内文件必须摆动摘要"


def test_f37_empty_assembly_raises_instead_of_empty_digest() -> None:
    """F37：装配集为空（一个可摘要文件都没有）⇒ 响亮报错，不得静默返回空摘要。

    「装配 0 文件」不是一次合法装配；空摘要流过落戳就等于把门设成恒等。
    """
    pd = _load_pkg_digest()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "docs").mkdir(parents=True)          # 非装配集目录 ⇒ 摘要覆盖不到
        (root / "docs" / "readme.md").write_text("x\n", encoding="utf-8")
        try:
            pd.digest(root)
        except pd.EmptyAssembly:
            pass
        else:
            raise AssertionError("空装配必须抛 EmptyAssembly，而不是返回空摘要")


def _run_tests_adapter(root: Path, *extra: str):
    out_json = root / "tests.json"
    cmd = [sys.executable, str(PKG_ROOT / "adapters" / "tests.py"),
           "--root", str(root), "--out", str(out_json), *extra]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res, (json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else None)


def _mk_profile(root: Path, apps: str = "  - name: svc\n    path: svc\n    kind: backend\n") -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(
        f"product: legacy-test\norigin: adopt\napps:\n{apps}", encoding="utf-8")


def test_f40_ts_test_with_only_pytest_config_gets_no_command() -> None:
    """F40（2026-10-15，issue #4 现场）：根有 `pytest.ini`、全仓唯一测试文件是 `.test.ts`
    ⇒ `run_command` 必须**留空**并出声，绝不产「`.test.ts` + `python3 -m pytest`」这种
    自相矛盾条目。

    为何要紧：该产出「非空且形态合法」⇒ 骗过 §6.2 的接线前置（`§B118` 只识别「产出为空」），
    把错误事实喂进事实区，且它会随 `refresh_structure --chain` 反复回来。

    变异证明 **M62**：把 runner 退回「只看配置存在性」⇒ `run_command == RUN_PYTEST`，本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pytest.ini").write_text("[pytest]\nmarkers =\n    ac: x\n", encoding="utf-8")
        (root / "svc").mkdir()
        (root / "svc" / "util.test.ts").write_text("// t\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr                  # WARN 不得置非零（否则砍链）
        assert len(data["items"]) == 1
        assert data["items"][0]["location"].endswith("util.test.ts")
        assert data["items"][0]["run_command"] is None, data["items"][0]
        assert "WARN" in res.stderr and "util.test.ts" in res.stderr, res.stderr


def test_f40_node_family_runner_comes_from_node_config() -> None:
    """F40 正控：JS/TS 测试按**同族配置**取命令（playwright > vitest > jest > npm test）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "vitest.config.ts").write_text("export default {}\n", encoding="utf-8")
        (root / "svc").mkdir()
        (root / "svc" / "a.test.ts").write_text("t\n", encoding="utf-8")
        _, data = _run_tests_adapter(root)
        assert data["items"][0]["run_command"] == "npx vitest run", data["items"][0]

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "playwright.config.ts").write_text("export default {}\n", encoding="utf-8")
        (root / "svc").mkdir()
        (root / "svc" / "b.spec.ts").write_text("t\n", encoding="utf-8")
        _, data = _run_tests_adapter(root)
        assert data["items"][0]["run_command"] == "npx playwright test", data["items"][0]
        assert data["items"][0]["type"] == "e2e", data["items"][0]


def test_f40_root_config_found_under_app_scope() -> None:
    """F40：`--app` 调用（域级类别的主路径）**不得漏掉项目根的配置**。

    旧实现用同一遍遍历取配置与测试文件，而 `iter_files(base=app_path)` 只走 app 目录 ⇒
    落在项目根的 `pytest.ini` 拿不到，命令被静默降级成 null。配置是**项目级**的，探测必须
    扫整项目；测试文件盘点才按 app 收窄。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (root / "svc").mkdir()
        (root / "svc" / "test_notes.py").write_text("def test_x(): pass\n", encoding="utf-8")
        _, data = _run_tests_adapter(root, "--app", "svc")
        assert [i["location"] for i in data["items"]] == ["svc/test_notes.py"], data["items"]
        assert data["items"][0]["run_command"] == PYTEST_CMD, data["items"][0]


def test_rfc20261023_02_manifest_lists_assembly_files_and_matches_digest() -> None:
    """RFC-20261023-02 ②：装配基线 manifest = `{digest, files}`；files 覆盖装配集且摘要
    与 `digest()` 逐字节一致；装配集外文件不进基线。

    变异（**M-new-4** 的联动面）：摘要与逐文件表分叉而门仍接受 ⇒
    `test_rfc20261023_02_manifest_unpaired_warns` 红。
    """
    pd = load("pkg_digest", "scripts/pkg_digest.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "scripts").mkdir()
        (root / "scripts" / "a.py").write_text("a\n", encoding="utf-8")
        (root / "validators").mkdir()
        (root / "validators" / "x.py").write_text("x\n", encoding="utf-8")
        (root / "docs").mkdir()
        (root / "docs" / "d.md").write_text("d\n", encoding="utf-8")
        m = pd.manifest(root)
        assert set(m) == {"digest", "files"}, m
        assert set(m["files"]) == {"scripts/a.py", "validators/x.py"}, m
        assert m["digest"] == pd.digest(root)
        # 装配集外变化不进基线；装配集内变化同时改逐文件指纹与摘要
        (root / "docs" / "d.md").write_text("d2\n", encoding="utf-8")
        assert pd.manifest(root)["files"] == m["files"]
        (root / "scripts" / "a.py").write_text("a2\n", encoding="utf-8")
        m2 = pd.manifest(root)
        assert m2["files"]["scripts/a.py"] != m["files"]["scripts/a.py"]
        assert m2["digest"] != m["digest"]


def test_rfc20261023_02_stamp_writes_paired_manifest_and_version() -> None:
    """落戳双写：VERSION 三行契约不变；MANIFEST.digest == VERSION 首行；
    「VERSION 在场 ⇒ manifest 在场」（写序先 MANIFEST 后 VERSION 的可观测推论）。"""
    pd = load("pkg_digest", "scripts/pkg_digest.py")
    with tempfile.TemporaryDirectory() as td:
        src, root = Path(td) / "src", Path(td) / "proj"
        (src / "scripts").mkdir(parents=True)
        (src / "scripts" / "a.py").write_text("a\n", encoding="utf-8")
        root.mkdir()
        d = pd.stamp_file(src, root / ".atlas" / "VERSION")
        vlines = [l for l in (root / ".atlas" / "VERSION").read_text(encoding="utf-8").splitlines() if l.strip()]
        assert vlines[0] == d and len(vlines) == 3, vlines
        m = json.loads((root / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))
        assert m["digest"] == d and m["files"], m


def test_rfc20261023_02_manifest_empty_assembly_raises() -> None:
    """空装配集 ⇒ `EmptyAssembly`（不得把空基线记成一次合法装配）。"""
    pd = load("pkg_digest", "scripts/pkg_digest.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "docs").mkdir()
        (root / "docs" / "d.md").write_text("d\n", encoding="utf-8")
        try:
            pd.manifest(root)
        except pd.EmptyAssembly:
            return
        raise AssertionError("空装配集必须抛 EmptyAssembly")


# ---------------------------------------------------------------- RFC-20261226-01 §2.1：平台清单与 agents 入摘要

def test_rfc20261226_01_agents_enter_assembly_digest() -> None:
    """`agents/` 属装配集（install.py 装到平台 agent 目录）⇒ 入摘要与基线 `files`；
    只改一个 agent 文件，摘要与逐文件指纹都要变。"""
    pd = _load_pkg_digest()
    assert "agents" in pd.ASSEMBLY_COVER_DIRS
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "agents").mkdir()
        (root / "agents" / "atlas-x.md").write_text("v1\n", encoding="utf-8")
        m1 = pd.manifest(root)
        assert set(m1["files"]) == {"agents/atlas-x.md"}, m1
        (root / "agents" / "atlas-x.md").write_text("v2\n", encoding="utf-8")
        m2 = pd.manifest(root)
        assert m2["digest"] != m1["digest"], "agent 文件变化未摆动摘要"
        assert m2["files"]["agents/atlas-x.md"] != m1["files"]["agents/atlas-x.md"]


def test_rfc20261226_01_stamp_file_records_platform_section() -> None:
    """MANIFEST 的 `platform` 段 = {目标根相对路径: sha256}，与源包 `files` 分列；
    不传 `platform` 时不写该键（既有两键形态逐字不变）。"""
    pd = _load_pkg_digest()
    assert "platform" in inspect.signature(pd.stamp_file).parameters, "stamp_file 须接受平台段"
    section = {".agents/skills/atlas-x/SKILL.md": "a" * 64, ".agents/atlas-reviewer.md": "b" * 64}
    with tempfile.TemporaryDirectory() as td:
        src, root = Path(td) / "src", Path(td) / "proj"
        (src / "scripts").mkdir(parents=True)
        (src / "scripts" / "a.py").write_text("a\n", encoding="utf-8")
        d = pd.stamp_file(src, root / ".atlas" / "VERSION", platform=section)
        m = json.loads((root / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))
        assert m["digest"] == d and m["platform"] == section, m
        assert set(m["files"]) == {"scripts/a.py"}, "platform 路径不得混进源包 files"
        pd.stamp_file(src, root / ".atlas" / "VERSION")
        assert "platform" not in json.loads(
            (root / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))


def test_rfc20261226_01_platform_section_errors_name_out_of_bounds() -> None:
    """平台清单形态 / 路径判据：合法段 ⇒ 空列表；越界、`..`、`.` 段、反斜杠、绝对路径、
    agent 段外文件、非 sha256 值、非对象 ⇒ 逐项指名（不静默放过任何一条）。"""
    pd = _load_pkg_digest()
    assert callable(getattr(pd, "platform_section_errors", None)), "pkg_digest 须提供平台清单判据"
    sha = "a" * 64
    good = {
        ".agents/skills/atlas-x/SKILL.md": sha,
        ".claude/skills/atlas-x/references/a.md": sha,
        ".codex/skills/atlas-x/SKILL.md": sha,
        ".agents/atlas-reviewer.md": sha,
        ".claude/agents/atlas-reviewer.md": sha,
    }
    assert pd.platform_section_errors(good) == []
    assert pd.platform_section_errors({}) == []
    bad = {
        "../escape/.agents/skills/atlas-x/SKILL.md": sha,
        "src/app.py": sha,
        ".agents/skills/atlas-x/../SKILL.md": sha,
        ".agents/skills/atlas-x/./SKILL.md": sha,
        ".agents/skills\\atlas-x\\SKILL.md": sha,
        "/abs/.agents/skills/atlas-x/SKILL.md": sha,
        ".agents/nested/atlas-reviewer.md": sha,
        ".agents/skills/atlas-x/SKILL.md": "nothex",
    }
    errs = pd.platform_section_errors(bad)
    assert len(errs) == len(bad), (len(errs), errs)
    for key in bad:
        assert any(key in e for e in errs), (key, errs)
    assert pd.platform_section_errors(["x"]), "非对象形态必须判非法"
    assert pd.platform_section_errors({".agents/atlas-reviewer.md": 7}), "非字符串值必须判非法"


def test_rfc20261226_01_read_manifest_reports_pairing() -> None:
    """读清单并核 VERSION 配套：`(data, "")` = 配套（旧值可作归属依据）；
    `(data, reason)` = 清单可读但不配套（半态：不作依据，但原样可携）；
    `(None, reason)` = 缺席 / 坏 JSON / 形态非法。"""
    pd = _load_pkg_digest()
    assert callable(getattr(pd, "read_manifest", None)), "pkg_digest 须提供配套读取"
    with tempfile.TemporaryDirectory() as td:
        atlas = Path(td) / ".atlas"
        data, reason = pd.read_manifest(atlas)
        assert data is None and "MANIFEST" in reason, (data, reason)
        atlas.mkdir()
        (atlas / "MANIFEST.json").write_text("{not json", encoding="utf-8")
        assert pd.read_manifest(atlas)[0] is None
        (atlas / "MANIFEST.json").write_text('{"digest": "d", "files": {}}', encoding="utf-8")
        data, reason = pd.read_manifest(atlas)
        assert data == {"digest": "d", "files": {}} and "VERSION" in reason, (data, reason)
        (atlas / "VERSION").write_text("other\nwhen\nwhere\n", encoding="utf-8")
        data, reason = pd.read_manifest(atlas)
        assert data is not None and "不配套" in reason, (data, reason)
        (atlas / "VERSION").write_text("d\nwhen\nwhere\n", encoding="utf-8")
        assert pd.read_manifest(atlas) == ({"digest": "d", "files": {}}, "")


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ok {t.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {t.__name__}: {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if failed else 'PASS'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())


# ---------------------------------------------------------------- 用例 ID 文法单源
#
# 两条断言都是**结构性**判据，不按固定子串找：固定子串只覆盖「逐字复制」，
# 等价改写（`[A-Z\d]`、相邻字符串拼接、f-string 片段、`re.escape`）都绕得过去。
_TAIL_ANCHOR = re.compile(r"\\d\{3\}|\{3\}")


def _case_id_grammar_holders() -> list[str]:
    """持有「含 `E2E-` 且含三位尾号锚」字符串常量的文件（包根相对路径，已排序）。

    按**常量内容**判而不是按固定子串判 —— 否则 `[A-Z0-9]` 写成 `[A-Z\\d]` 这种
    语义等价的一行改写即可绕过「唯一实现」那半条断言。
    """
    holders: set[str] = set()
    for d in ("scripts", "validators", "_support", "extensions"):
        base = PKG_ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                        and "E2E-" in node.value and _TAIL_ANCHOR.search(node.value)):
                    holders.add(p.relative_to(PKG_ROOT).as_posix())
                    break
    return sorted(holders)


def _case_id_actual_consumers() -> list[str]:
    """实际取用单源的文件（AST 检出，不看注释 / docstring 里的提及）。

    检出形态：属性访问 `case_id.GRAMMAR`，或调用 `load_module("case_id")`。
    """
    users: set[str] = set()
    for d in ("scripts", "validators", "_support", "extensions"):
        base = PKG_ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Attribute) and node.attr == "GRAMMAR"
                        and isinstance(node.value, ast.Name) and node.value.id == "case_id"):
                    users.add(p.relative_to(PKG_ROOT).as_posix())
                    break
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == "load_module" and node.args
                        and isinstance(node.args[0], ast.Constant)
                        and node.args[0].value == "case_id"):
                    users.add(p.relative_to(PKG_ROOT).as_posix())
                    break
    return sorted(users)


def test_f45_e2e_case_id_grammar_single_implementation_and_registered_consumers() -> None:
    r"""F45（契约 §5.3）：用例 ID 文法体只允许一处实现（`_support/case_id.py`），
    且取用者集合 ⇔ `CONSUMERS` 登记表。

    ① **唯一实现** —— 任何「含 `E2E-` 且含三位尾号锚」的字符串常量只允许出现在
       `_support/case_id.py`。已咬合：逐字复制 / 字符类等价改写（`[A-Z\d]`）/
       相邻字符串拼接 / 更松的 `\w+` 形态。
    ② **登记面** —— 实际取用者（AST 检出）必须恰好等于 `CONSUMERS`：登记了却没接上、
       接上了却没登记，两个方向都红。

    **已知残留（登记，非静默）**：把文法**拆到多个常量再拼装**（如
    `re.compile("E2E-" + "[A-Z0-9]+-" + r"\d{3}")`）或经 `re.escape` 构造的写法绕过本门 ——
    它按**常量内容**判，不看运行期拼装结果。该形态属刻意构造，且与「按源码文本找正则」这一
    路线的边界一致（同族局限见 `tests/test_canonical_consistency.py` 的否决词钉白名单局限）。
    另注：`scripts/gen_e2e_scripts.py` 与 `scripts/e2e_console.py` 另有**更宽松**的 ID 文本
    匹配（`E2E-\S+` / 表行前缀），它们不实现本文法体、也未经本门 —— 见契约 §5.3 的边界说明。
    """
    ci = load("case_id", "_support/case_id.py")

    holders = _case_id_grammar_holders()
    assert holders == ["_support/case_id.py"], (
        f"文法常量应只存在于 _support/case_id.py；实况={holders}"
        "（新增取用者请经 load_module(\"case_id\") 取用，并登记进 CONSUMERS）"
    )

    actual = _case_id_actual_consumers()
    declared = sorted(ci.CONSUMERS)
    assert actual == declared, (
        f"实际取用者={actual} 与 CONSUMERS 登记表={declared} 不一致"
        "（少登记 ⇒ 补进 CONSUMERS；假登记 ⇒ 去掉或接上单源）"
    )


def test_f47_npm_files_cover_assembly_list() -> None:
    """F45（2026-10-16，issue #17；RFC-20261016-01 D85）：装配面**三张表**必须同步 ——
    `install.sh` 拷贝列表 ⇔ `pkg_digest.ASSEMBLY_COVER_DIRS`（F30 已钉）⇔ **`package.json.files`**
    （本钉补的第三条腿）。

    为何要补：第三张表漏了 `tests` ⇒ npm 分发不含 `tests/`，而 install.sh 第 1 步要拷它、
    pkg_digest 把它算进摘要 ⇒ 经 npm 全局包装配的项目**恒无** `.atlas/tests` ⇒ `atlas_check`
    全量模式的包自检门恒红（采用者侧自己修不了的红，而 `--fast` 一跑就 OK）。

    变异：把 `tests` 从 `package.json.files` 摘掉 ⇒ 本用例红（M-R8）。
    """
    import pytest

    install_py = PKG_ROOT / "install.py"
    pkg_json = PKG_ROOT / "package.json"
    if not install_py.is_file() or not pkg_json.is_file():
        pytest.skip("包内无 install.py / package.json（副本态）——同步钉要求源包态执行")

    m = re.search(r"pkg_dirs = \[(.*?)\]", install_py.read_text(encoding="utf-8"), re.S)
    assert m, "install.py 的 pkg_dirs 清单没找到"
    pkg_dirs = set(re.findall(r'"([^"]+)"', m.group(1)))
    files = set(json.loads(pkg_json.read_text(encoding="utf-8")).get("files") or [])
    missing = sorted(pkg_dirs - files)
    assert not missing, (
        f"install.sh 会拷 {missing}，但 package.json.files 不发布它们 ⇒ 经 npm 装配的项目副本"
        "缺这些目录（issue #17：`.atlas/tests` 恒缺 ⇒ 包自检门恒红，而源包态跑不出来）")


# ---------------------------------------------------------------- release.py：GitHub Release 跟随 tag

def _stub_github(monkeypatch, responses):
    """按调用顺序返回预设 (status, body)，并记录 (method, path, payload)。"""
    calls = []

    def fake_api(method, path, token, payload=None, timeout=30):
        calls.append((method, path, payload))
        return responses[min(len(calls), len(responses)) - 1]

    monkeypatch.setattr(rel, "get_github_token", lambda: "t")
    monkeypatch.setattr(rel, "get_repo_slug", lambda: "o/r")
    monkeypatch.setattr(rel, "github_api", fake_api)
    return calls


def test_release_creates_prerelease_with_changelog_body(monkeypatch) -> None:
    calls = _stub_github(monkeypatch, [(404, {}), (201, {"html_url": "u"})])
    monkeypatch.setattr(rel, "changelog_section", lambda v: "- 变更")

    assert rel.create_github_release("v0.2.0-beta.13", "0.2.0-beta.13") is True
    assert [c[0] for c in calls] == ["GET", "POST"]
    assert calls[0][1] == "/repos/o/r/releases/tags/v0.2.0-beta.13"
    assert calls[1][1] == "/repos/o/r/releases"
    payload = calls[-1][2]
    assert payload["tag_name"] == "v0.2.0-beta.13"
    assert payload["prerelease"] is True
    assert payload["body"] == "- 变更"
    assert payload["generate_release_notes"] is False


def test_release_non_beta_is_not_prerelease(monkeypatch) -> None:
    calls = _stub_github(monkeypatch, [(404, {}), (201, {})])
    monkeypatch.setattr(rel, "changelog_section", lambda v: "")
    monkeypatch.setattr(rel, "get_previous_tag", lambda t: "v0.9.0")

    assert rel.create_github_release("v1.0.0", "1.0.0") is True
    payload = calls[-1][2]
    assert payload["prerelease"] is False
    assert payload["generate_release_notes"] is True
    assert payload["previous_tag_name"] == "v0.9.0"  # 自动 notes 不得以上一个 Release 为基线
    assert "body" not in payload


def test_release_skips_existing_release(monkeypatch) -> None:
    calls = _stub_github(monkeypatch, [(200, {"tag_name": "v0.2.0-beta.13"})])
    assert rel.create_github_release("v0.2.0-beta.13", "0.2.0-beta.13") is True
    assert [c[0] for c in calls] == ["GET"]  # 已存在 ⇒ 不重复创建
    assert calls[0][1] == "/repos/o/r/releases/tags/v0.2.0-beta.13"


def test_release_without_token_skips_without_api_call(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(rel, "get_github_token", lambda: "")
    monkeypatch.setattr(rel, "github_api", lambda *a, **k: calls.append(1) or (0, {}))
    assert rel.create_github_release("v1.0.0", "1.0.0") is False
    assert calls == []


def test_release_api_error_returns_false(monkeypatch) -> None:
    calls = _stub_github(monkeypatch, [(500, {"message": "boom"})])
    assert rel.create_github_release("v1.0.0", "1.0.0") is False
    assert [c[0] for c in calls] == ["GET"]


def test_extract_changelog_section_stops_at_next_heading() -> None:
    text = (
        "# 更新日志\n\n"
        "## [v0.2.0-beta.12] - 2026-10-26\n\n- A\n\n"
        "## [v0.2.0-beta.7] - 2026-10-25\n\n- B\n"
    )
    assert rel.extract_changelog_section(text, "0.2.0-beta.12") == "- A"
    assert rel.extract_changelog_section(text, "9.9.9") == ""


def test_github_latest_release_skips_drafts(monkeypatch) -> None:
    monkeypatch.setattr(rel, "get_github_token", lambda: "t")
    monkeypatch.setattr(rel, "get_repo_slug", lambda: "o/r")
    monkeypatch.setattr(rel, "github_api", lambda *a, **k: (
        200,
        [{"draft": True, "tag_name": "v0.3.0-beta.1"}, {"draft": False, "tag_name": "v0.2.0-beta.13"}],
    ))
    assert rel.get_github_latest_release() == (True, "v0.2.0-beta.13")


def test_release_rejects_invalid_explicit_version() -> None:
    import pytest

    with pytest.raises(SystemExit):
        rel.compute_next_beta_version("0.2.0-beta.14; touch /tmp/pwned")


def test_java_maven_test_inventory_and_command() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pom.xml").write_text("<project></project>\n", encoding="utf-8")
        t = root / "svc" / "src" / "test" / "java" / "com" / "x"
        t.mkdir(parents=True)
        (t / "RefundTest.java").write_text("class RefundTest {}\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        assert data["items"][0]["run_command"] == "mvn test", data
        assert data["items"][0]["type"] == "unit", data


def test_java_gradle_test_inventory_and_wrapper_command() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "build.gradle").write_text("plugins {}\n", encoding="utf-8")
        (root / "gradlew").write_text("#!/bin/sh\n", encoding="utf-8")
        t = root / "svc" / "src" / "test" / "java" / "com" / "x"
        t.mkdir(parents=True)
        (t / "RefundIT.java").write_text("class RefundIT {}\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        assert data["items"][0]["run_command"] == "./gradlew test", data
        assert data["items"][0]["type"] == "integration", data


def test_java_test_with_only_pytest_config_gets_no_command() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        t = root / "svc" / "src" / "test" / "java" / "com" / "x"
        t.mkdir(parents=True)
        (t / "RefundTest.java").write_text("class RefundTest {}\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        assert data["items"][0]["run_command"] is None, data
        assert "后缀族与配置族冲突" in res.stderr, res.stderr


def test_go_test_inventory_and_command() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "go.mod").write_text("module example.com/x\n\ngo 1.22\n", encoding="utf-8")
        d = root / "svc" / "pkg"
        d.mkdir(parents=True)
        (d / "user_test.go").write_text("package pkg\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        assert data["items"][0]["run_command"] == "go test ./...", data
        assert data["items"][0]["type"] == "unit", data


def test_go_test_with_only_pytest_config_gets_no_command() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        d = root / "svc" / "pkg"
        d.mkdir(parents=True)
        (d / "user_test.go").write_text("package pkg\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        assert data["items"][0]["run_command"] is None, data
        assert "后缀族与配置族冲突" in res.stderr, res.stderr


def test_scratch_dir_is_not_scanned_as_test_source() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root)
        (root / "pom.xml").write_text("<project></project>\n", encoding="utf-8")
        keep = root / "svc" / "src" / "test" / "java" / "com" / "x"
        keep.mkdir(parents=True)
        (keep / "RefundTest.java").write_text("class RefundTest {}\n", encoding="utf-8")
        scratch = root / ".scratch" / "src" / "test" / "java" / "com" / "x"
        scratch.mkdir(parents=True)
        (scratch / "RefundTest.java").write_text("class RefundTest {}\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        locs = [i["location"] for i in data["items"]]
        assert len(locs) == 1 and locs[0].startswith("svc/"), locs


def test_atlas_dir_is_not_scanned_as_test_source() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_profile(root, apps="  - name: svc\n    path: .\n    kind: backend\n    role: landing\n")
        (root / "go.mod").write_text("module x\n\ngo 1.22\n", encoding="utf-8")
        (root / "main_test.go").write_text("package main\n", encoding="utf-8")
        fake = root / ".atlas" / "tests"
        fake.mkdir(parents=True)
        (fake / "test_fake.py").write_text("def test_fake(): pass\n", encoding="utf-8")
        res, data = _run_tests_adapter(root)
        assert res.returncode == 0, res.stderr
        locs = [i["location"] for i in data["items"]]
        assert locs == ["main_test.go"], locs
        assert data["items"][0]["run_command"] == "go test ./...", data
