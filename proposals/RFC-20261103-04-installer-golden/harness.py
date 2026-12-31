#!/usr/bin/env python3
"""装配器 golden 快照 harness（RFC-20261103-04 第 3 步）。

**必须放在装配集之外**（proposals/ 不进 `.atlas/`）：harness 自身在 `scripts/` 等
装配集目录里，加一行就会改源包摘要，把要冻结的基线自己冲掉（2026-11-03 实证）。

用途：在 `install.sh` → `install.py` 移植**之前**冻结 bash 装配器的可观察行为，
移植后用同一批场景对 `install.py` 做逐字节比对。**不是 pytest 门**，按需手动跑：

    python3 proposals/RFC-20261103-04-installer-golden/harness.py --record
                                                          # 用当前 bash 安装器录基线
    python3 proposals/RFC-20261103-04-installer-golden/harness.py --check
                                                          # 重跑 bash 并比对（确定性自检）
    python3 proposals/RFC-20261103-04-installer-golden/harness.py --check --installer install.py
                                                          # 移植后：Python 安装器对同一基线

记录内容（每个场景一个 JSON）：
  * 每次调用的参数、退出码、**归一化后**的 stdout+stderr（绝对路径/时间戳/版本号替换为占位符）；
  * 目标树快照 = 相对路径 → 内容 sha256（`.git/` 除外；`.atlas/VERSION` 的时间行与源包路径行归一化）；
  * 空目录清单（目录是否被创建本身也是可观察行为）。

goldens 放在 `proposals/RFC-20261103-04-installer-golden/`（proposals 不随包装配，
不会把快照塞进每个项目的 `.atlas/tests/`）。版本三件（`.atlas/VERSION` 首行、
`.atlas/MANIFEST.json` 的 `digest` 与 `package.json` 哈希、`.atlas/package.json`
的 `version`）已归一化 ⇒ **纯版本发版不再需要重录**；装配器行为或装配载荷变化时
仍用 `--record` 重录，重录 diff 应只反映载荷/行为变化。该 harness 是手动回归工具，
不是长期 CI 门。

2026-11-19（v0.4.0-beta.1）：执行层移除 Trellis 后统一重录；场景不再种 `.trellis`，
也不再传已退役的 `--no-patch` / `--no-trellis`。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# harness 在 proposals/RFC-20261103-04-installer-golden/ 下，仓库根是上两级。
PKG_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GOLDEN = Path(__file__).resolve().parent

# 固定 PATH：git/python3 必须可解析；trellis/cgc 缺席 ⇒ 走安装器的跳过分支（确定性）。
BASE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"
ISO_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
ISO_BYTES_RE = re.compile(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
VER_RE = re.compile(r"v\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?")
STAMP_RE = re.compile(r"装配版本戳（[0-9a-f]{16}）")
# guard-untracked 场景的唯一可变行：副本戳固定 fixture-stamp，源包摘要随 package.json
# 版本与装配内容变化。只在完整行（含原缩进）恰好出现一次且与独立复算值逐字相等时归一。
GUARD_UNTRACKED_LINE_RE = re.compile(
    r"^ {9}本副本（fixture-stamp）与当前源包（(?P<digest>[0-9a-f]{16})）不一致——覆盖自负。$"
)
SOURCE_DIGEST_TOKEN = "<SOURCE_DIGEST>"

MODIFY_PATCH = """diff --git a/a.txt b/a.txt
--- a/a.txt
+++ b/a.txt
@@ -1 +1 @@
-old
+new
"""


class Ctx:
    def __init__(self, tmp: Path, installer: list[str]):
        self.tmp = tmp
        self.installer = installer
        self.pkg = PKG_ROOT
        self.root = tmp / "proj"
        self.root.mkdir(parents=True)
        self.home = tmp / "home"
        self.home.mkdir()
        self.ablation_home = tmp / "ablation"
        self.env = {
            "PATH": BASE_PATH,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "HOME": str(self.home),
            "TMPDIR": str(tmp),
            "ATLAS_ABLATION_HOME": str(self.ablation_home),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_AUTHOR_NAME": "golden",
            "GIT_AUTHOR_EMAIL": "golden@example.invalid",
            # 消毒 PATH 里 /usr/bin/python3（3.9.6）会挡住 install.sh 的新解释器探测
            # （portability 批起要求 ≥3.10，按名首中失败不重试其他路径），机器相关红。
            # 钉 ATLAS_PYTHON = harness 自身解释器：走 install.sh 显式覆盖档，确定性恢复。
            "ATLAS_PYTHON": sys.executable,
            # 防止安装器在源包 worktree / 场景树里落 __pycache__（隔离 worktree 必须保持干净）
            "PYTHONDONTWRITEBYTECODE": "1",
            "GIT_COMMITTER_NAME": "golden",
            "GIT_COMMITTER_EMAIL": "golden@example.invalid",
        }
        self.runs: list[dict] = []

    # ---------------------------------------------------------------- helpers
    def run(self, args: list[str], expect: int | None = None) -> subprocess.CompletedProcess:
        cmd = [*self.installer, *args]
        p = subprocess.run(
            cmd, cwd=str(self.root), env=self.env,
            capture_output=True, text=True, errors="replace",
        )
        output = normalize_text(p.stdout + p.stderr, self)
        self.runs.append({
            "args": [normalize_text(a, self) for a in args],
            "exit": p.returncode,
            "output": output.splitlines(),
        })
        if expect is not None:
            assert p.returncode == expect, (
                f"{self.root.name}: expected exit {expect}, got {p.returncode}\n{output}")
        return p

    def git(self, *args: str) -> None:
        p = subprocess.run(["git", *args], cwd=str(self.root), env=self.env,
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr

    def git_init(self, add: list[str]) -> None:
        self.git("init", "-q")
        self.git("add", *add)
        self.git("commit", "-qm", "init")


def normalize_text(text: str, ctx: Ctx) -> str:
    # 干跑输出含启动安装器的解释器绝对路径，临时虚拟环境每次都会变化。
    text = text.replace(sys.executable, "<PYTHON>")
    # 先长路径后短路径：root 在 tmp 内，pkg 可能是 tmp 下的副本。
    # macOS 的 TMPDIR 带 /private 前缀（bash `pwd -P` 会解析出来），两种形态都要替换。
    # 先替换最长形态（/private 前缀的 realpath），再替换短形态，避免部分替换留尾巴。
    for path, token in ((ctx.root, "<ROOT>"), (ctx.pkg, "<PKG>"), (ctx.tmp, "<TMP>")):
        for variant in dict.fromkeys([os.path.realpath(path), str(path)]):
            text = text.replace(variant, token)
    text = ISO_RE.sub("<TIMESTAMP>", text)
    text = VER_RE.sub("<VERSION>", text)
    text = STAMP_RE.sub("装配版本戳（<DIGEST>）", text)
    return text


def _load_pkg_digest_module(pkg: Path):
    path = Path(pkg) / "scripts" / "pkg_digest.py"
    if not path.is_file():
        raise RuntimeError(f"guard-untracked: 无法独立复算源包摘要，缺 {path}")
    old_dwb = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("_atlas_harness_pkg_digest", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"guard-untracked: 无法加载 scripts/pkg_digest.py（{path}）")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = old_dwb


def source_digest_for_guard_untracked(pkg: Path) -> str:
    """用 ctx.pkg 自带的 scripts/pkg_digest.py::digest 独立复算源包摘要。"""
    mod = _load_pkg_digest_module(pkg)
    try:
        digest = mod.digest(Path(pkg))
    except Exception as exc:  # noqa: BLE001 —— 环境/装配错误必须响亮中止
        raise RuntimeError(f"guard-untracked: 独立复算源包摘要失败：{exc}") from exc
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{16}", digest):
        raise RuntimeError(f"guard-untracked: 独立复算的源包摘要格式非法：{digest!r}")
    return digest


def normalize_guard_untracked_run(runs: list[dict], expected_digest: str) -> None:
    """校验并归一转 guard-untracked 的源包摘要提示行。

    只接受恰好一行完整文本（含 9 空格原缩进），且括号内摘要与独立复算值逐字相等；
    缺行、重复、值不符、格式/上下文变化都直接失败。仅替换该行摘要为标记。
    """
    matches: list[tuple[int, int, re.Match[str]]] = []
    for ri, run in enumerate(runs):
        if not isinstance(run, dict) or not isinstance(run.get("output"), list):
            raise RuntimeError(f"guard-untracked: run[{ri}].output 结构非法")
        for li, line in enumerate(run["output"]):
            if not isinstance(line, str):
                raise RuntimeError(f"guard-untracked: run[{ri}].output[{li}] 非字符串")
            m = GUARD_UNTRACKED_LINE_RE.fullmatch(line)
            if m is not None:
                matches.append((ri, li, m))
    if not matches:
        raise RuntimeError(
            "guard-untracked: 缺少完整且含原缩进的源包摘要提示行"
            "（期望恰一行「         本副本（fixture-stamp）与当前源包（16 位小写十六进制）不一致——覆盖自负。」）"
        )
    if len(matches) > 1:
        raise RuntimeError(
            f"guard-untracked: 源包摘要提示行重复出现 {len(matches)} 次（期望恰好一行）"
        )
    if not isinstance(expected_digest, str) or not re.fullmatch(r"[0-9a-f]{16}", expected_digest):
        raise RuntimeError(f"guard-untracked: 独立复算的源包摘要格式非法：{expected_digest!r}")
    ri, li, m = matches[0]
    captured = m.group("digest")
    if captured != expected_digest:
        raise RuntimeError(
            f"guard-untracked: 捕获源包摘要 {captured} 与 scripts/pkg_digest.py::digest "
            f"独立复算 {expected_digest} 不一致"
        )
    line = runs[ri]["output"][li]
    runs[ri]["output"][li] = (
        line[: m.start("digest")] + SOURCE_DIGEST_TOKEN + line[m.end("digest") :]
    )


def _bytes_without_env(data: bytes, ctx: Ctx) -> bytes:
    for path, token in ((ctx.root, b"<ROOT>"), (ctx.pkg, b"<PKG>"), (ctx.tmp, b"<TMP>")):
        for variant in dict.fromkeys([os.path.realpath(path), str(path)]):
            data = data.replace(variant.encode(), token)
    return data


def snapshot(ctx: Ctx) -> dict:
    files: dict[str, str] = {}
    dirs: list[str] = []
    for p in sorted(ctx.root.rglob("*")):
        rel = p.relative_to(ctx.root).as_posix()
        if rel == ".git" or rel.startswith(".git/"):
            continue
        if "__pycache__" in rel.split("/"):
            continue  # 解释器产物，不是装配器的输出；有无取决于环境，不进快照
        if p.is_dir():
            dirs.append(rel)
            continue
        if p.is_symlink():
            files[rel] = "link:" + os.readlink(p)
            continue
        data = p.read_bytes()
        if rel == ".atlas/VERSION":
            # 行 1 = 源包摘要（随 package.json 版本变）；行 2 = 时间；行 3 = 源包绝对路径。
            lines = data.decode("utf-8").splitlines()
            if len(lines) >= 3:
                lines[0] = "<DIGEST>"
                lines[1] = "<TIMESTAMP>"
                lines[2] = "<PKG>"
            data = ("\n".join(lines) + "\n").encode("utf-8")
        elif rel == ".atlas/MANIFEST.json":
            # digest 与 package.json 的 sha256 都随版本号变；只归这两处，其余逐字节。
            manifest = json.loads(data.decode("utf-8"))
            manifest["digest"] = "<DIGEST>"
            files = manifest.get("files")
            if isinstance(files, dict) and "package.json" in files:
                files["package.json"] = "<PACKAGE_JSON>"
            data = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1)
                    + "\n").encode("utf-8")
        elif rel == ".atlas/package.json":
            pkg = json.loads(data.decode("utf-8"))
            if isinstance(pkg, dict) and "version" in pkg:
                pkg["version"] = "<VERSION>"
            data = (json.dumps(pkg, ensure_ascii=False, sort_keys=True, indent=1)
                    + "\n").encode("utf-8")
        elif rel == ".atlas/ABLATION":
            # begin 写的项目内标记含 started 时间戳。
            data = ISO_BYTES_RE.sub(b"<TIMESTAMP>", data)
        files[rel] = hashlib.sha256(_bytes_without_env(data, ctx)).hexdigest()
    return {"files": files, "dirs": dirs}


# ---------------------------------------------------------------- scenarios
# 每个场景在独立的临时项目里跑；断言退出码 = 冻结契约的一部分。

def sc_fresh(ctx: Ctx) -> None:
    """首次装配：空项目；默认 flags（skills/骨架/落戳/自检全走）。"""
    ctx.run(["--target", str(ctx.root), "--assets-root", "docs"], expect=0)


def sc_update(ctx: Ctx) -> None:
    """已装配项目的 --update 刷新。"""
    sc_fresh(ctx)
    ctx.run(["--update", "--target", str(ctx.root)], expect=0)


def sc_dry_run_fresh(ctx: Ctx) -> None:
    """F54：全新 target 干跑零落盘（.atlas/ 与 atlas.config.yaml 都不出现）。"""
    ctx.run(["--force", "--dry-run", "--target", str(ctx.root)], expect=0)


def _seed_assembled_tracked(ctx: Ctx) -> None:
    (ctx.root / ".atlas" / "scripts").mkdir(parents=True)
    (ctx.root / ".atlas" / "VERSION").write_text("fixture-stamp\nwhen\nnowhere\n", encoding="utf-8")
    (ctx.root / "AGENTS.md").write_text("# agents\n", encoding="utf-8")
    ctx.git_init(["AGENTS.md", ".atlas/VERSION"])


def sc_guard_dirty(ctx: Ctx) -> None:
    """F34/F55：已跟踪触点脏 ⇒ 拒（exit 1）；--force 越过（exit 0）并整包刷新。"""
    _seed_assembled_tracked(ctx)
    (ctx.root / "AGENTS.md").write_text("# agents\n# dirty local edit\n", encoding="utf-8")
    common = ["--update", "--target", str(ctx.root), "--no-skill", "--no-wiring"]
    ctx.run(common, expect=1)
    ctx.run([*common, "--force"], expect=0)


def sc_guard_untracked(ctx: Ctx) -> None:
    """F55：.atlas/ 整目录未跟踪 ⇒ WARN 放行（exit 0），双摘要可见。"""
    (ctx.root / ".atlas" / "scripts").mkdir(parents=True)
    (ctx.root / ".atlas" / "VERSION").write_text("fixture-stamp\nwhen\nnowhere\n", encoding="utf-8")
    (ctx.root / "AGENTS.md").write_text("# agents\n", encoding="utf-8")
    ctx.git_init(["AGENTS.md"])  # 有意不 add .atlas/
    ctx.run(["--update", "--target", str(ctx.root), "--no-skill", "--no-wiring"],
            expect=0)
    normalize_guard_untracked_run(ctx.runs, source_digest_for_guard_untracked(ctx.pkg))


def sc_ablation_active(ctx: Ctx) -> None:
    """P3-b：active 消融期间 --update 拒（exit 2）。"""
    (ctx.root / ".atlas").mkdir()
    (ctx.root / "a.txt").write_text("old\n", encoding="utf-8")
    ctx.git_init(["a.txt"])
    patch = ctx.tmp / "p.patch"
    patch.write_text(MODIFY_PATCH, encoding="utf-8")
    p = subprocess.run(
        [sys.executable, str(PKG_ROOT / "scripts" / "ablation.py"), "begin",
         "--id", "golden", "--root", str(ctx.root), "--patch", str(patch), "--scope", "golden"],
        env=ctx.env, capture_output=True, text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    ctx.run(["--update", "--target", str(ctx.root), "--no-skill", "--no-wiring"],
            expect=2)


def sc_invalid_config(ctx: Ctx) -> None:
    """布局配置非法 ⇒ exit 2 且不写。"""
    (ctx.root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n  bogus: x\n", encoding="utf-8")
    ctx.run(["--target", str(ctx.root)], expect=2)


def sc_missing_layout(ctx: Ctx) -> None:
    """源包缺 _support/layout.py ⇒ 前置失败（exit 1），不进入拷贝。"""
    pkg = ctx.tmp / "pkgcopy"
    shutil.copytree(
        PKG_ROOT, pkg,
        ignore=shutil.ignore_patterns(
            "node_modules", ".git", ".atlas", ".pytest_cache", "__pycache__",
            "docs", "research", "proposals", "duty-review", ".github",
        ),
    )
    (pkg / "_support" / "layout.py").unlink()
    ctx.pkg = pkg
    # 沿用当前安装器自身的解释器与文件名（bash→install.sh / python→install.py）
    ctx.installer = [ctx.installer[0], str(pkg / Path(ctx.installer[1]).name)]
    ctx.run(["--target", str(ctx.root), "--assets-root", "docs"], expect=1)


SCENARIOS = {
    "fresh": sc_fresh,
    "update": sc_update,
    "dry-run-fresh": sc_dry_run_fresh,
    "guard-dirty": sc_guard_dirty,
    "guard-untracked": sc_guard_untracked,
    "ablation-active": sc_ablation_active,
    "invalid-config": sc_invalid_config,
    "missing-layout": sc_missing_layout,
}


def resolve_installer(raw: str | None) -> list[str]:
    if not raw:
        return ["bash", str(PKG_ROOT / "install.sh")]
    path = Path(raw)
    if not path.is_absolute():
        path = PKG_ROOT / path
    if path.suffix == ".py":
        return [sys.executable, str(path)]
    return ["bash", str(path)]


def run_scenario(name: str, fn, installer: list[str]) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"atlas-golden-{name}-") as td:
        ctx = Ctx(Path(td), list(installer))
        fn(ctx)
        return {
            "scenario": name,
            "installer": [Path(installer[0]).name, normalize_text(" ".join(ctx.installer[1:]), ctx)],
            "runs": ctx.runs,
            "tree": snapshot(ctx),
        }


def compare_split(expected: dict, actual: dict) -> dict[str, list[str]]:
    """按面拆分的比对（DEF-20261216-02）：`{"behavior": [...], "payload": [...]}`。

    **两面严重度不同**，混在一个列表里会让调用方无法分别放行：
    - `behavior` = `runs` 面（退出码 / 输出行）——安装器**行为回归**，永远不该
      用重录盖掉；
    - `payload` = `tree` 面（文件内容 / 缺失 / 多出 / 目录）——装配**载荷**变化，
      真实载荷更新时重录是合法的。

    `compare()` 保持原契约（返回合并列表），内部改为调本函数——既有调用方零改动。
    """
    behavior: list[str] = []
    payload: list[str] = []
    if expected.get("runs") != actual.get("runs"):
        er, ar = expected.get("runs", []), actual.get("runs", [])
        for i in range(max(len(er), len(ar))):
            e = er[i] if i < len(er) else None
            a = ar[i] if i < len(ar) else None
            if e == a:
                continue
            if e is None or a is None:
                behavior.append(f"run[{i}]: 只在{'实际' if e is None else '基线'}中存在")
                continue
            if e["exit"] != a["exit"]:
                behavior.append(f"run[{i}] exit: {e['exit']} != {a['exit']}")
            el, al = e["output"], a["output"]
            for j in range(max(len(el), len(al))):
                ev = el[j] if j < len(el) else "<无>"
                av = al[j] if j < len(al) else "<无>"
                if ev != av:
                    behavior.append(f"run[{i}] output 第 {j + 1} 行:\n  基线: {ev}\n  实际: {av}")
                    break
    et, at = expected.get("tree", {}), actual.get("tree", {})
    ef, af = et.get("files", {}), at.get("files", {})
    for rel in sorted(set(ef) | set(af)):
        if rel not in af:
            payload.append(f"文件缺失: {rel}")
        elif rel not in ef:
            payload.append(f"多出文件: {rel}")
        elif ef[rel] != af[rel]:
            payload.append(f"内容不同: {rel}")
        if len(payload) >= 30:
            payload.append("……（载荷差异过多，截断）")
            break
    if et.get("dirs") != at.get("dirs"):
        only_e = sorted(set(et.get("dirs", [])) - set(at.get("dirs", [])))
        only_a = sorted(set(at.get("dirs", [])) - set(et.get("dirs", [])))
        if only_e:
            payload.append(f"缺目录: {only_e[:10]}")
        if only_a:
            payload.append(f"多目录: {only_a[:10]}")
    return {"behavior": behavior, "payload": payload}


def compare(expected: dict, actual: dict) -> list[str]:
    split = compare_split(expected, actual)
    diffs = split["behavior"] + split["payload"]
    if len(diffs) >= 30:
        diffs = diffs[:30] + ["……（差异过多，截断）"]
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--record", action="store_true", help="用当前安装器录制/覆盖基线")
    g.add_argument("--check", action="store_true", help="重跑并与基线比对（两面合并）")
    g.add_argument("--check-behavior", action="store_true",
                   help="只判行为面（runs：退出码 / 输出行）；载荷面变动不计")
    g.add_argument("--check-payload", action="store_true",
                   help="只判载荷面（tree：文件内容 / 缺失 / 多出 / 目录）；行为面变动不计")
    g.add_argument("--list", action="store_true", help="列出场景")
    ap.add_argument("--only", action="append", default=[], help="只跑指定场景（可重复）")
    ap.add_argument("--installer", default=None, help="安装器路径（.py 用当前解释器，其余用 bash）")
    ap.add_argument("--golden-dir", default=str(DEFAULT_GOLDEN))
    args = ap.parse_args()

    if args.list:
        for name in SCENARIOS:
            print(name)
        return 0

    # 分面模式（DEF-20261216-02）：两面严重度不同，按面判定才能分别放行。
    # 载荷面常因真实载荷更新而合法重录；行为面变动 = 安装器回归，永远不该重录盖掉。
    facet = "behavior" if args.check_behavior else ("payload" if args.check_payload else None)

    golden = Path(args.golden_dir)
    installer = resolve_installer(args.installer)
    names = args.only or list(SCENARIOS)
    unknown = [n for n in names if n not in SCENARIOS]
    if unknown:
        print(f"未知场景: {unknown}", file=sys.stderr)
        return 2

    if args.record:
        golden.mkdir(parents=True, exist_ok=True)
    failed = 0
    for name in names:
        actual = run_scenario(name, SCENARIOS[name], installer)
        path = golden / f"{name}.json"
        if args.record:
            path.write_text(json.dumps(actual, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
            print(f"recorded {name} ({len(actual['tree']['files'])} files, "
                  f"{len(actual['runs'])} runs)")
            continue
        if not path.is_file():
            print(f"MISSING {name}: 基线不存在（先 --record）", file=sys.stderr)
            failed += 1
            continue
        baseline = json.loads(path.read_text(encoding="utf-8"))
        if facet:
            diffs = compare_split(baseline, actual)[facet]
        else:
            diffs = compare(baseline, actual)
        if diffs:
            failed += 1
            label = f"（{facet} 面）" if facet else ""
            print(f"FAIL {name}{label}:")
            for d in diffs:
                print(f"  - {d}")
        else:
            label = f"（{facet} 面）" if facet else ""
            print(f"PASS {name}{label}")
    if (args.check or facet) and not failed:
        label = f"（{facet} 面）" if facet else ""
        print(f"\n全部场景与基线一致{label}（{len(names)} 个）")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
