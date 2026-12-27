#!/usr/bin/env python3
"""atlas installer —— 把 atlas 包装配到目标项目（RFC-20261103-04 第 4 步）。

用法：
  bash install.sh [--target <项目根>] [--update] [--force] [--dry-run] [--no-skill] [--no-wiring]
                  [--assets-root <dir>] [--adr-dir <dir>]
                  [--profile=audit|adopt|strict]
  --profile 是旗标宏：audit = `--no-wiring`；adopt = `--no-wiring`；
  strict = 无附加旗标。显式旗标优先，不新增装配分支。
（install.sh 已退化为薄 wrapper，本文件是装配单源；`python3 install.py` 等价。）

装配行为：
  1. 整包装配到 <目标>/.atlas/（shared / rings / apply / templates / adapters /
     validators / patches / _support / extensions；RFC-20261114-01 起不含出厂测试目录 tests/，
     出厂测试回归源包验收面）。.atlas/ 属包产物：白名单子目录默认刷新，
     `.atlas/runs/`（运行态：E2E 汇总 / check 事件 / write-claims）保留不删；
     历史装配残留的 .atlas/tests 经 MANIFEST 基线闸后清理。
  2. 每个 skills/atlas-*/ 以整目录副本装到各平台 skill 目录（SKILL.md 为自包含
     正本，非瘦桩；副本随 --update 逐文件刷新，正本/副本漂移以源仓为准回写）。
  3. 平台文件先证归属再落盘（RFC-20261226-01 §2.1）：实际落点与逐文件摘要登记在
     `.atlas/MANIFEST.json` 的 `platform` 段；按文件同步，不按前缀删目录。
       - 可写：登记旧值与盘上一致，或内容已等于来包（幂等恢复）；
       - 指名停止、零写入（干跑同判）：无主同名（与来包不同且无匹配旧值）、
         已登记但本地改过（`--force` 可覆盖，仅限这一类）、路径含链接 / 类型不符、
         平台清单形态或路径非法；
       - 自动清退只限「已登记且仍匹配旧值」的文件，额外文件、自建目录、未选平台保留；
       - 旧安装凭旧清单 `files["skills/…"]` 的旧值升级；agent 没有旧值：与来包逐字节
         相同即无需操作，不同则同样是无主同名冲突，由维护者自行备份移走后重跑；
       - `--no-skill` 与未选平台不丢此前平台基线；中途失败按实况重落基线，重跑续装。
  4. 建资产根骨架（默认 product/；已有内容永不覆盖）与执行层骨架
     （`.atlas/tasks`、`.atlas/spec/structure`、`.atlas/spec/conventions`）。
  5. 项目接线：AGENTS.md 的 atlas 指针段、extractor 测试配置、`.gitignore`、
     pi 宿主扩展（幂等，用 --no-wiring 跳过）。属 global-rules §7 确认门动作，
     由本次显式安装触发。

模式：
  --update: 刷新已有项目的 .atlas/ 资产与平台 Skills 副本（要求目标已初始化 .atlas/）。
     清单守卫（v1 清单 + 来包 ≥ 0.4.0 ⇒ 拒绝刷新）在 --dry-run 下同样执行：
     dry-run 只保证零落盘，不保证零拒绝。
  --assets-root / --adr-dir: 首次安装选择项目级资产根（默认 product/）与可选 ADR 根；
     写入项目根 atlas.config.yaml（git 跟踪）。--update 只读配置，不重新选择。
  --update 的触点守卫：只认安装器实际会覆盖/清理的装配触点（`AGENTS.md`、
  `.atlas` 白名单包目录、随包根文件、历史 `.atlas/tests`）；项目保留资产
  （`tasks` / `spec` / `runs` / `config.yaml` 等）装配置补缺失不覆盖 ⇒ 允许
  未提交改动。已跟踪触点脏 ⇒ 拒（--force 越过）；触点整目录未跟踪（如 .atlas/
  不入库）⇒ WARN 放行、不消费 --force（覆盖自负，先回灌更稳）。守卫在 --dry-run
  下同样执行：预览报同样的阻塞原因、零落盘（只保证零落盘，不保证零拒绝）。
  平台文件面的归属判定不参考 git 状态：工作树干净不等于已获授权，`--force` 也只覆盖
  已登记（路径归属可证）的普通文件，不覆盖无主同名文件、链接与类型不符项。

幂等：.atlas/ 与 skill 副本默认刷新（属包下发物，用 --no-skill 跳过 skill）；
      资产根下的既有内容永不覆盖；AGENTS.md 指针段与接线触点就地更新、重跑即恢复。

移植口径：装配逻辑单源在本文件；历史 golden 基线
`proposals/RFC-20261103-04-installer-golden/` 是手动回归工具（版本三件已归一化，
纯版本发版不重录；装配器行为/载荷变化后按需 `--record`）。叶子脚本
（`_support/layout.py` / `patches/*/apply-patches.py` / `scripts/pkg_digest.py` /
`scripts/ablation.py`）继续复用，不是第二实现。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

# Windows 控制台缺省 GBK/cp936：装配输出是中文，非 UTF-8 locale 下 PIPE 捕获会
# UnicodeEncodeError（RFC-20261103-04 评审 P1-2）。3.7+ 可 reconfigure。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001 —— 老解释器/非常规流兜底
        pass

# 子进程叶子直接写 fd1，Python 侧 print 是块缓冲 ⇒ 不关字节码缓存还会有两个错位源：
# ① 子进程输出抢在宿主 print 之前（line_buffering 解决）；② 包内 __pycache__ 被 cp 进目标
# （dont_write_bytecode 解决；快照侧也剔除 __pycache__ 双保险）。
sys.dont_write_bytecode = True

PKG = Path(__file__).resolve().parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))
from _support import change_set  # noqa: E402
from _support.win_compat import join_command  # noqa: E402

TARGET = ""
IS_UPDATE = False
FORCE = False
DRY_RUN = False
INSTALL_SKILL = True
INSTALL_WIRING = True
ASSETS_ROOT_ARG = ""
ADR_DIR_ARG = ""

FAIL = 0

# --update 实际会整包覆盖的 `.atlas` 白名单包目录（目标根相对；与 [1/4] 共用单源）。
# 脏树守卫只认下方集合内的路径：`tasks` / `spec` / `runs` / `config.yaml` 等项目保留资产
# 安装器只补缺失、不覆盖，允许带未提交改动（issue #116）。
pkg_dirs = ["shared", "rings", "apply", "scripts", "templates",
            "adapters", "validators", "patches", "_support", "extensions"]
# 随包覆盖的 `.atlas` 根级文件（LICENSE / NOTICE / package.json / VERSION / MANIFEST）。
ASSEMBLY_ROOT_FILES = ("LICENSE", "NOTICE", "package.json", "VERSION", "MANIFEST.json")
# 历史装配残留目录（RFC-20261114-01：--update 会在基线闸后清理）。
ASSEMBLY_CLEANUP_DIRS = ("tests",)
# 平台副本不装的运行态 / 缓存名（与 cp_r 的忽略集同口径）。
PLATFORM_SKIP_NAMES = frozenset({".DS_Store", "__pycache__", ".pytest_cache"})


def is_assembly_touchpoint(rel_path: str) -> bool:
    """路径是否属于 --update 实际会覆盖/清理的装配触点（目标根相对，POSIX 分隔）。

    `.atlas` 整目录折叠（porcelain `?? .atlas/`）视为触点（无法逐文件区分，走 WARN 桶）；
    其余 `.atlas/` 路径只看白名单包目录、随包根级文件与历史清理目录 —— 其它子路径
    属项目保留资产，装配器不覆盖，允许脏。
    """
    path = rel_path.rstrip("/")
    if path in ("AGENTS.md", ".atlas"):
        return True
    if not path.startswith(".atlas/"):
        return False
    sub = path[len(".atlas/"):]
    if sub in ASSEMBLY_ROOT_FILES:
        return True
    head = sub.split("/", 1)[0]
    return head in pkg_dirs or head in ASSEMBLY_CLEANUP_DIRS


def say(*parts: str) -> None:
    print(" ".join(parts))


def die(code: int) -> None:
    sys.exit(code)


def atlas_entries(target: str) -> list[str] | None:
    try:
        return os.listdir(Path(target) / ".atlas")
    except OSError:
        return None


def atlas_has_project_content(target: str) -> bool:
    """`.atlas` 里是否存在 `runs/` 之外的条目（M333）。

    `atlas_check --fast` 会建 `.atlas/runs/`；只看目录存在会把 debris 当已装配
    （卡 init），只认 VERSION/validators 又会把中断装配/clone 当未装配（卡 update）。
    空 `.atlas` 不算项目内容：交给后续 P3-b 消融守卫判断（active 事务仍 exit 2）。
    """
    entries = atlas_entries(target)
    return bool(entries) and any(name != "runs" for name in entries)


def run(desc: str, action=None) -> None:
    """bash run() 的对位：干跑只打印命令形态，真跑执行；失败按 set -e 语义退出 1。"""
    if DRY_RUN:
        say("  [dry-run] " + desc)
        return
    if action is not None:
        try:
            action()
        except OSError as exc:
            print(f"  [FAIL] {desc}: {exc}", file=sys.stderr)
            die(1)


def rm_rf(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)


def cp_r(src: Path, dst: Path,
         exclude_root_names: set[str] | frozenset[str] = frozenset()) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    base_ignore = shutil.ignore_patterns(".DS_Store", "__pycache__", ".pytest_cache")
    if not exclude_root_names:
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=base_ignore)
        return
    src_resolved = src.resolve()
    excluded = set(exclude_root_names)

    def _ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        if Path(directory).resolve() == src_resolved:
            ignored |= (set(names) & excluded)
        return ignored

    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=_ignore)


def _load_pkg_digest_module():
    """按路径加载同源 scripts/pkg_digest.py（避免依赖全局 sys.path 或误命旧 sys.modules）。"""
    digest_path = PKG / "scripts" / "pkg_digest.py"
    spec = importlib.util.spec_from_file_location("_atlas_install_pkg_digest", digest_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 pkg_digest：{digest_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cp_f(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def mkdir_p(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def py_env() -> dict:
    """叶子脚本的子进程环境：注入 PYTHONUTF8=1（评审 P1-2，非 UTF-8 locale 防 UnicodeEncodeError）。"""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    return env


def run_py(script_args: list[str], *, capture: bool = False, discard_out: bool = False):
    """跑一个包内 Python 叶子；capture=捕获 stdout（stderr 透传），discard_out=丢弃 stdout。"""
    return subprocess.run(
        [sys.executable, *script_args],
        env=py_env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE if capture else (subprocess.DEVNULL if discard_out else None),
    )


def compute_src_digest(src: Path) -> str:
    """源包装配集摘要（F55 双摘要用；算法单点 = scripts/pkg_digest.py）。

    bash 版经 python3 heredoc 调用、失败输出空；这里同语义（摘要不可核 ⇒ 调用侧说清）。
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "pkg_digest_golden", src / "scripts" / "pkg_digest.py")
    if spec is None or spec.loader is None:
        return ""
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        return mod.digest(src)
    except Exception:  # noqa: BLE001 —— python 缺席同族的失败面（EmptyAssembly / 缺文件）
        return ""


# ---------------------------------------------------------------- 前置检查

LAYOUT_KEYS_UPDATE = ["stack_profile", "facts", "e2e", "e2e_cases", "e2e_scripts",
                      "e2e_index", "e2e_reviews", "console_ledger"]


def layout_print(key: str) -> str:
    r = run_py([str(PKG / "_support" / "layout.py"), "--root", TARGET, "--print", key],
               capture=True)
    if r.returncode != 0:
        die(2)
    return (r.stdout or "").strip()


def layout_validate_quiet() -> bool:
    r = run_py([str(PKG / "_support" / "layout.py"), "--root", TARGET, "--validate"],
               discard_out=True)
    return r.returncode == 0


def layout_validate_visible() -> None:
    run_py([str(PKG / "_support" / "layout.py"), "--root", TARGET, "--validate"])


def _semver_key(raw: str):
    """(major, minor, patch), 是否预发布；不可解析 ⇒ None。"""
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$",
                 (raw or "").strip())
    if m is None:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))), bool(m.group(4))


def _manifest_parser():
    """统一到 `_support/solution.py::parse_manifest_text`（引号 / 行尾注释口径一致）。"""
    path = PKG / "_support" / "solution.py"
    spec = importlib.util.spec_from_file_location("_atlas_install_solution_parser", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _manifest_schema_version(target: str) -> str | None:
    """读清单 `version:`；无清单 ⇒ None；存在但不可解析 ⇒ `""`（按未知形态处理）。"""
    path = os.path.join(target, "atlas.solution.yaml")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    try:
        data = _manifest_parser().parse_manifest_text(text)
    except ValueError:
        return ""
    raw = data.get("version")
    return "" if raw is None else str(raw)


def solution_update_guard(target: str) -> tuple[bool, str]:
    """RFC-20261111-03 §5.2.7：仓内 v1 清单 + 来包 ≥ 0.4.0 ⇒ 拒绝刷新 `.atlas`。

    0.4.0 加载期对 v1 清单硬拒（`manifest_schema_unsupported`，exit 2）；若先覆盖
    `.atlas`，仓里就只剩拒绝执行的新工具，`migrate` 也跑不起来。v2 放行；清单
    `version` 无法识别时同样拒绝（无从判断是否需要先迁移）。
    """
    version = _manifest_schema_version(target)
    if version is None:
        return False, ""
    if version not in ("1", "2"):
        return True, (
            f"错误：无法识别 {target}/atlas.solution.yaml 的 version={version or '(缺失)'!r}；\n"
            "      无条件刷新 .atlas 后可能无法加载清单。请先人工确认清单形态。")
    if version == "2":
        return False, ""
    try:
        with open(os.path.join(str(PKG), "package.json"), encoding="utf-8") as fh:
            _pkg_version = str(json.load(fh)["version"])
    except (OSError, ValueError, KeyError):
        return False, ""
    key = _semver_key(_pkg_version)
    if key is None:
        return False, ""
    base, prerelease = key
    at_least_040 = base > (0, 4, 0) or (base == (0, 4, 0) and not prerelease)
    if not at_least_040:
        return False, ""
    return True, (
        f"错误：仓内 {target}/atlas.solution.yaml 仍是 v1，而来包是 {_pkg_version}（≥ 0.4.0）。\n"
        "      0.4.0 加载期会对 v1 清单 exit 2（manifest_schema_unsupported）；\n"
        "      刷新会先覆盖 .atlas，迁移命令随即也跑不起来。\n"
        "      请先用 0.3.x 执行：atlas solution migrate --to 2\n"
        "      然后提交清单 → atlas solution lock --update → 提交锁 → 再加 --update 重跑。")


def check(label: str, path: str) -> None:
    global FAIL
    if DRY_RUN:
        say(f"  [dry-run] check {label}")
        return
    if os.path.exists(path):
        say(f"  [OK]   {label}")
    else:
        say(f"  [FAIL] {label} ({path})")
        FAIL = 1


# ---------------------------------------------------------------- 平台写回（RFC-20261226-01 §2.1）

class PlatformChanged(OSError):
    """替换前复核未过：目标文件的盘上状态与计划时不一致，未覆盖。"""


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_link(st: os.stat_result) -> bool:
    """符号链接，以及 Windows 上的重解析点（junction）：写入与删除都不得穿过它们。"""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_reparse_tag", 0))


def _disk_state(path: Path) -> tuple[str, str]:
    """文件现状：(`absent` | `file` | `link` | `dir` | `other`, 内容摘要)。不跟随链接。"""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return "absent", ""
    if _is_link(st):
        return "link", ""
    if stat.S_ISDIR(st.st_mode):
        return "dir", ""
    if not stat.S_ISREG(st.st_mode):
        return "other", ""
    return "file", _file_sha(path)


def _is_agent_rel(rel: str, agent_bases: list[str]) -> bool:
    """`rel` 是否是 agent 配置落点：`<agent 目录>/<名>` 恰一级（`.agents/` 与 `.agents/skills/` 前缀重叠，不能只看前缀）。"""
    return any(rel.startswith(b + "/") and rel.count("/") == b.count("/") + 1 for b in agent_bases)


def _chain_problem(root: Path, rel: str) -> tuple[str, str]:
    """`root` 下 `rel` 的各级父目录不得是链接或非目录。返回 (问题路径, 说明)；无问题 ⇒ ("", "")。"""
    cur = root
    for part in rel.split("/")[:-1]:
        cur = cur / part
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            return "", ""
        if _is_link(st):
            return cur.relative_to(root).as_posix(), "是链接"
        if not stat.S_ISDIR(st.st_mode):
            return cur.relative_to(root).as_posix(), "不是目录"
    return "", ""


def _preflight_target_conflicts(target: Path, file_targets: list[str]) -> list[str]:
    """文件目标须为普通文件，其父路径须为目录；缺失项按本次写入计划判型。"""
    files = {Path(rel) for rel in file_targets}
    # 写入计划跨平台可用：文件不得同时充当目录，含仅大小写不同的拼写。
    file_keys = {rel.as_posix().casefold() for rel in files}
    dirs = {parent for rel in files for parent in rel.parents if parent != Path(".")}
    conflicts = []
    for rel in sorted(dirs):
        path = target / rel
        if rel.as_posix().casefold() in file_keys:
            conflicts.append(f"{rel.as_posix()}（文件目标与父目录冲突）")
        elif os.path.lexists(path) and not path.is_dir():
            conflicts.append(f"{rel.as_posix()}（目录目标或父路径被非目录占用）")
    for rel in sorted(files - dirs):
        path = target / rel
        if os.path.lexists(path) and not path.is_file():
            conflicts.append(f"{rel.as_posix()}（文件目标被目录或其他非普通文件占用）")
    return conflicts


def platform_plan(target: Path, atlas_dest: Path, pkg: Path, pd, skills: list[Path],
                  platform_dirs: list[str], agent_bases: list[str], *,
                  install_skill: bool, force: bool) -> dict:
    """平台写回计划：先证归属，再定每个平台文件是写、换、留还是退。

    归属证据只有清单里的旧值：`MANIFEST.platform` 登记过该路径（路径归属可证），或旧版
    清单 `files["skills/<名>/…"]` 与盘上内容相同（升级依据，仅 VERSION 配套时成立）。
    内容等于来包 ⇒ 幂等恢复；此外与来包不同的同名文件都是无主冲突。`atlas-*` 名字前缀、
    git 是否干净都不算证据。

    返回的 dict：
      damaged      平台清单形态 / 路径非法说明；非空 ⇒ 调用方零写入停止
      untrusted    清单可读但不配套（半态）的说明；非空 ⇒ 旧值不作依据、原样携带
      carry        本次结束后应登记的平台段（未选平台与 --no-skill 的登记原样在内）
      incoming     {目标相对路径: 来包摘要}
      writes       [(目标相对路径, 源文件, 计划时盘上摘要)]，摘要 "" = 计划时缺席
      removes      [目标相对路径]：已登记、仍匹配旧值、来包已无 ⇒ 清退
      conflicts    [(类别, 目标相对路径, 说明)]：无主同名 / 本地已改 / 链接 / 类型不符
      overridden   [目标相对路径]：--force 覆盖的「本地已改」文件（已登记）
      notes        [说明行]：保留下来并退出登记的退役文件
      unregistered [平台相对目录]：来包已无、平台清单未登记的 atlas-* 目录（不动，只提示）
    """
    root = Path(target)
    plan = {"damaged": [], "untrusted": "", "carry": {}, "incoming": {}, "writes": [],
            "removes": [], "conflicts": [], "overridden": [], "notes": [], "unregistered": []}
    data, why = pd.read_manifest(atlas_dest)
    trusted = data is not None and not why
    section = data.get("platform", {}) if data is not None else {}
    plan["damaged"] = pd.platform_section_errors(
        section, pd.PLATFORM_SKILL_DIRS, pd.PLATFORM_AGENT_BASES)
    if plan["damaged"]:
        return plan
    if data is not None and why and section:
        plan["untrusted"] = why
    carry = dict(section)
    legacy = data["files"] if trusted else {}

    def registered(rel: str) -> str | None:
        return section.get(rel) if trusted else None

    def legacy_value(rel: str) -> str | None:
        if not trusted:
            return None
        for d in platform_dirs:
            if rel.startswith(d + "/") and rel.count("/") >= d.count("/") + 2:
                return legacy.get("skills/" + rel[len(d) + 1:])
        return None

    incoming: dict[str, Path] = {}
    if install_skill:
        for skill in skills:
            members = [f for f in sorted(skill.rglob("*"))
                       if f.is_file() and not (set(f.relative_to(skill).parts) & PLATFORM_SKIP_NAMES)]
            for d in platform_dirs:
                for f in members:
                    incoming[f"{d}/{skill.name}/{f.relative_to(skill).as_posix()}"] = f
        agents_root = pkg / "agents"
        if agents_root.is_dir():
            for agent in sorted(agents_root.glob("*.md")):
                if agent.is_file():
                    for b in agent_bases:
                        incoming[f"{b}/{agent.name}"] = agent
    plan["incoming"] = {rel: _file_sha(src) for rel, src in incoming.items()}

    for rel, src in incoming.items():
        new = plan["incoming"][rel]
        reg = registered(rel)
        old = reg if reg is not None else legacy_value(rel)
        where, what = _chain_problem(root, rel)
        if where:
            plan["conflicts"].append(("链接" if what == "是链接" else "类型不符", where,
                                      f"路径组件{what}，拒绝经其写入"))
            continue
        kind, disk = _disk_state(root / rel)
        if kind == "link":
            plan["conflicts"].append(("链接", rel, "是链接，拒绝覆盖"))
        elif kind not in ("absent", "file"):
            plan["conflicts"].append(("类型不符", rel, "不是普通文件"))
        elif kind == "file" and disk == new:
            carry[rel] = new  # 等于来包内容：幂等恢复并登记
        elif kind == "file" and reg is not None and disk != reg:
            if force:
                plan["overridden"].append(rel)
                plan["writes"].append((rel, src, disk))
            else:
                plan["conflicts"].append(("本地已改", rel, "与登记旧值不同；确认覆盖请加 --force"))
        elif kind == "file" and old is not None and disk == old:
            plan["writes"].append((rel, src, disk))  # 旧值匹配：归属可证
        elif kind == "file":
            plan["conflicts"].append(("无主同名", rel, "与来包内容不同，且无匹配的旧值"))
        else:
            plan["writes"].append((rel, src, ""))

    skill_prefixes = tuple(f"{d}/" for d in platform_dirs)
    if trusted and install_skill:
        for rel, old in sorted(section.items()):
            if rel in incoming or not (rel.startswith(skill_prefixes) or _is_agent_rel(rel, agent_bases)):
                continue  # 未选平台的登记原样携带
            where, what = _chain_problem(root, rel)
            kind, disk = _disk_state(root / rel) if not where else ("link", "")
            if kind == "absent":
                carry.pop(rel, None)
            elif kind == "file" and disk == old:
                plan["removes"].append(rel)
            else:
                carry.pop(rel, None)
                why_keep = f"路径组件{what}" if where else "与登记旧值不同或不是普通文件"
                plan["notes"].append(f"保留 {rel}（来包已无此文件；{why_keep}，未清退，已退出登记）")
        for d in platform_dirs:
            base = root / d
            if not base.is_dir():
                continue
            for child in sorted(base.glob("atlas-*")):
                if not child.is_dir() or _is_link(os.lstat(child)):
                    continue
                prefix = f"{d}/{child.name}/"
                if not any(r.startswith(prefix) for r in incoming) and \
                        not any(r.startswith(prefix) for r in section):
                    plan["unregistered"].append(prefix.rstrip("/"))
    plan["carry"] = carry
    return plan


def _prune_empty_dirs(root: Path, rel: str, depth: int) -> None:
    """清退后修剪被清空的自有目录：从文件所在目录逐级向上到平台前缀目录为止（平台根不删）。"""
    stop = root.joinpath(*rel.split("/")[:depth])
    d = (root / rel).parent
    while d != stop:
        try:
            os.rmdir(d)  # 非空 ⇒ OSError ⇒ 停止上溯
        except OSError:
            return
        d = d.parent


def _platform_apply(plan: dict, root: Path, rels: list[str], prefixes: tuple[str, ...]) -> None:
    """按计划写入 / 清退给定平台文件，并同步 `plan["carry"]`（中途失败时 carry 即实况）。"""
    writes = {rel: (src, disk) for rel, src, disk in plan["writes"]}
    for rel in rels:
        if rel in writes:
            src, disk = writes[rel]
            where, what = _chain_problem(root, rel)
            if where:
                raise PlatformChanged(f"{where}：路径组件{what}，未写入")
            dst = root / rel
            # 替换前复核：先落临时件，再核盘上状态仍与计划时一致，最后原子换入。
            dst.parent.mkdir(parents=True, exist_ok=True)
            # 固定后缀可能命中宿主已有的文件或链接，只使用本次独占创建的临时件。
            with tempfile.NamedTemporaryFile(dir=dst.parent, suffix=".atlas-tmp", delete=False) as f:
                tmp = Path(f.name)
            try:
                shutil.copy2(src, tmp)
                kind, now = _disk_state(dst)
                if not ((kind == "absent" and not disk) or (kind == "file" and now == disk)):
                    raise PlatformChanged(f"{rel}：计划后盘上状态已变（{kind}），未覆盖")
                os.replace(tmp, dst)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            plan["carry"][rel] = plan["incoming"][rel]
        elif rel in plan["removes"]:
            # 清退前同判：仍是计划时那个「已登记且匹配旧值」的普通文件，且路径链无链接。
            kind, now = _disk_state(root / rel)
            where, what = _chain_problem(root, rel)
            if where or kind != "file" or now != plan["carry"].get(rel):
                raise PlatformChanged(f"{rel}：计划后盘上状态已变（{kind}），未清退")
            (root / rel).unlink()
            plan["carry"].pop(rel, None)
            depth = next(len(p.split("/")) for p in prefixes if rel.startswith(p + "/"))
            _prune_empty_dirs(root, rel, depth)


def main() -> None:
    global TARGET, IS_UPDATE, FORCE, DRY_RUN, INSTALL_SKILL, INSTALL_WIRING
    global ASSETS_ROOT_ARG, ADR_DIR_ARG, FAIL

    profile_name = ""

    def apply_profile(name: str) -> None:
        """Profile 只是旗标宏；显式旗标仍可覆盖同名布尔（均为关闭型，无正向旗标）。"""
        nonlocal profile_name
        global INSTALL_WIRING
        if name in ("audit", "adopt"):
            INSTALL_WIRING = False
        elif name == "strict":
            pass
        else:
            print(f"未知 profile: {name}（可选：audit / adopt / strict）", file=sys.stderr)
            die(2)
        profile_name = name

    argv = sys.argv[1:]
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--target":
            TARGET = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
        elif a == "--update":
            IS_UPDATE = True
            i += 1
        elif a == "--force":
            FORCE = True
            i += 1
        elif a == "--dry-run":
            DRY_RUN = True
            i += 1
        elif a == "--no-skill":
            INSTALL_SKILL = False
            i += 1
        elif a == "--no-wiring":
            INSTALL_WIRING = False
            i += 1
        elif a == "--profile":
            apply_profile(argv[i + 1] if i + 1 < len(argv) else "")
            i += 2
        elif a.startswith("--profile="):
            apply_profile(a.split("=", 1)[1])
            i += 1
        elif a == "--assets-root":
            ASSETS_ROOT_ARG = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
        elif a == "--adr-dir":
            ADR_DIR_ARG = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
        elif a in ("-h", "--help"):
            print(__doc__.rstrip())
            return
        else:
            print(f"未知参数: {a}", file=sys.stderr)
            die(2)

    if not TARGET:
        TARGET = os.getcwd()
    TARGET = os.path.abspath(TARGET)

    SCRIPT_DIR = str(PKG)

    # 当前源包内容摘要（F55 守卫双摘要可见化用）。
    def src_digest() -> str:
        return compute_src_digest(PKG)

    if IS_UPDATE:
        say("atlas updater (刷新工程线束)")
    else:
        say("atlas installer")
    say(f"  包目录 : {SCRIPT_DIR}")
    say(f"  目标项目: {TARGET}")
    if profile_name:
        expanded = {
            "audit": "--no-wiring",
            "adopt": "--no-wiring",
            "strict": "（无附加旗标）",
        }[profile_name]
        say(f"  [profile] {profile_name} => {expanded}")
    say("")

    entries = atlas_entries(TARGET)
    if IS_UPDATE and (entries is None or (entries and not atlas_has_project_content(TARGET))):
        say(f"错误：目标项目尚未装配 atlas（{TARGET}/.atlas 不存在或只有运行记录），无法执行 update。")
        say("      如需首次装配，请执行: atlas init")
        die(1)

    # RFC-20261111-03 §5.2.7：v1 清单 + 来包 ≥0.4.0 时拒绝刷新（先迁移再升级）。
    if IS_UPDATE:
        refuse, reason = solution_update_guard(TARGET)
        if refuse:
            say(reason)
            die(1)

    # 摘要 / 清单单源（装配基线、平台归属判据都依赖它）：不可用 ⇒ 在任何写入之前停止。
    try:
        pd = _load_pkg_digest_module()
    except Exception as _exc:  # noqa: BLE001
        say(f"错误：无法加载 scripts/pkg_digest.py（{_exc}）：装配基线与平台归属判据不可用，未写入任何文件。")
        die(1)

    # 探测目标项目实际使用的平台目录
    platform_dirs: list[str] = [rel for rel in pd.PLATFORM_SKILL_DIRS
                                if os.path.isdir(os.path.join(TARGET, rel))]
    if not platform_dirs:
        say("警告：未探测到任何平台 skill 目录，默认创建 .agents/skills/。")
        platform_dirs = [".agents/skills"]
    # agent 配置落点：`.agents` 恒装；另两处只在该平台目录已存在时装。
    agent_bases: list[str] = [
        b for b in pd.PLATFORM_AGENT_BASES
        if b == ".agents" or os.path.isdir(os.path.join(TARGET, os.path.dirname(b)))]
    skill_srcs = (sorted(p for p in (PKG / "skills").iterdir() if p.is_dir())
                  if (PKG / "skills").is_dir() else [])

    # 平台写回计划：先校验清单形态、路径与目标归属，再进入任何写入（干跑同判、零写入）。
    plan = platform_plan(Path(TARGET), Path(TARGET, ".atlas"), PKG, pd, skill_srcs, platform_dirs,
                         agent_bases, install_skill=INSTALL_SKILL, force=FORCE)

    # ---------------------------------------------------------------- 布局配置

    config_file = os.path.join(TARGET, "atlas.config.yaml")
    layout_py = os.path.join(SCRIPT_DIR, "_support", "layout.py")
    if not os.path.isfile(layout_py):
        say("错误：源包缺少 _support/layout.py，无法解析项目级资产根。")
        die(1)

    assets_root = ""
    adr_dir_rel = ""

    create_config = not IS_UPDATE and not os.path.isfile(config_file)
    if IS_UPDATE:
        if not layout_validate_quiet():
            say(f"错误：布局配置非法（{config_file}）；先修正再 update。")
            layout_validate_visible()
            die(2)
        assets_root = layout_print("assets_root")
        adr_dir_rel = layout_print("adr")
        if ASSETS_ROOT_ARG and ASSETS_ROOT_ARG != assets_root:
            say(f"错误：--assets-root={ASSETS_ROOT_ARG} 与现有配置（{assets_root}）不一致；update 不换根。")
            die(2)
        if ADR_DIR_ARG and ADR_DIR_ARG != adr_dir_rel:
            say(f"错误：--adr-dir={ADR_DIR_ARG} 与现有配置（{adr_dir_rel}）不一致；update 不换根。")
            die(2)
    elif not create_config:
        if not layout_validate_quiet():
            say(f"错误：布局配置非法（{config_file}）。")
            layout_validate_visible()
            die(2)
        assets_root = layout_print("assets_root")
        adr_dir_rel = layout_print("adr")
        if ASSETS_ROOT_ARG and ASSETS_ROOT_ARG != assets_root:
            say(f"错误：--assets-root={ASSETS_ROOT_ARG} 与现有配置（{assets_root}）不一致。")
            die(2)
        if ADR_DIR_ARG and ADR_DIR_ARG != adr_dir_rel:
            say(f"错误：--adr-dir={ADR_DIR_ARG} 与现有配置（{adr_dir_rel}）不一致。")
            die(2)
    else:
        new_assets_root = (ASSETS_ROOT_ARG or "product").strip()
        new_adr_dir = ADR_DIR_ARG
        r = run_py([layout_py, "--root", TARGET, "--validate-value",
                    "assets_root", new_assets_root], discard_out=True)
        if r.returncode != 0:
            die(2)
        r = run_py([layout_py, "--root", TARGET, "--validate-value", "adr",
                    new_adr_dir or f"{new_assets_root.strip()}/adr"], discard_out=True)
        if r.returncode != 0:
            die(2)
        if new_assets_root != "product":
            for p in ("stack-profile.yaml", "facts", "prd", "e2e", "adr",
                      "design.md", "reviews", "atlas-reports"):
                if os.path.exists(os.path.join(TARGET, "product", p)):
                    say(f"错误：所选资产根 {new_assets_root} 不是默认 product，但 product/{p} 已存在（双根风险）。")
                    say(f"      先手工迁移既有资产到 {new_assets_root}/，或明确改用 --assets-root product。")
                    die(2)

    # 预览和实跑共用本次实际接线计划。错误必须在写配置或覆盖旧副本前暴露。
    wiring_files: set[str] = set()
    wiring_script = PKG / "patches/project-wiring/apply-wiring.py"
    if INSTALL_WIRING and wiring_script.is_file():
        preview = run_py([str(wiring_script), "--target", TARGET, "--dry-run", "--json"],
                         capture=True)
        if preview.returncode:
            say(f"错误：项目接线预检失败，未写入。{preview.stdout.strip()}")
            die(preview.returncode)
        wiring_files = {row["file"] for row in json.loads(preview.stdout)["results"]
                        if row["status"] in ("applied", "removed") and row["file"]}

    host_files = wiring_files | set(plan["incoming"]) | set(plan["removes"])

    # ── 触点脏树守卫（F34 / F55 两语义；--dry-run 同口径报告）──
    if IS_UPDATE and shutil.which("git"):
        git_dir = subprocess.run(
            ["git", "-C", TARGET, "rev-parse", "--show-prefix"],
            capture_output=True, text=True, encoding="utf-8",
        )
        if git_dir.returncode == 0:
            dirty_touch = ""
            untracked_touch = ""
            prefix = git_dir.stdout.rstrip("\r\n")
            try:
                entries = change_set.status_entries(Path(TARGET), strict=True)
            except change_set.ScopeError as exc:
                say(f"错误：无法确认装配触点是否有本地改动：{exc}")
                die(1)
            for status, repo_path in entries:
                if not repo_path.startswith(prefix):
                    continue
                raw_path = repo_path[len(prefix):]
                if not (is_assembly_touchpoint(raw_path) or raw_path in host_files):
                    continue
                if status == "??":
                    untracked_touch += f" {raw_path}"
                else:
                    dirty_touch += f" {raw_path}"
            if dirty_touch:
                if FORCE:
                    say(f"（--force：感知到装配触点未提交改动：{dirty_touch} —— 整包覆盖自负）")
                    if untracked_touch:
                        say(f"（另有未跟踪项：{untracked_touch} —— git 对其无改动基线，覆盖自负）")
                else:
                    say(f"错误：装配触点存在未提交改动（{dirty_touch}）；--update 的整包覆盖会冲掉")
                    say("      副本侧未回灌的线束改动（含 .atlas/ 与指针文件）。")
                    say("      - 先提交或 stash 后重跑")
                    say("      - 明知覆盖、仍要继续：加 --force")
                    die(1)
            elif untracked_touch:
                copy_stamp = ""
                version_file = os.path.join(TARGET, ".atlas", "VERSION")
                if os.path.isfile(version_file):
                    with open(version_file, encoding="utf-8", errors="replace") as fh:
                        copy_stamp = fh.readline().rstrip("\n")
                src = src_digest()
                say(f"  [WARN] 装配触点存在未跟踪项：{untracked_touch}——git 对未跟踪触点无改动基线可保护，")
                if copy_stamp and src:
                    if copy_stamp == src:
                        say(f"         本副本与当前源包一致（{copy_stamp}，无年轮差）；整包刷新照常进行。")
                    else:
                        say(f"         本副本（{copy_stamp}）与当前源包（{src}）不一致——覆盖自负。")
                else:
                    say("         摘要不可核（副本无 .atlas/VERSION 或源包摘要不可算）——覆盖自负。")
                say("         副本侧若有未回灌的本地改动，覆盖即丢失：先取差异回灌")
                say("         （比对副本与源包目录）再刷新更稳。")

    if plan["damaged"]:
        say(f"错误：.atlas/MANIFEST.json 的平台清单形态或路径非法（{len(plan['damaged'])} 项），"
            "未写入任何文件：")
        for item in plan["damaged"][:10]:
            say(f"       - {item}")
        say("人工处理：platform 段的键须是平台落点相对路径（.agents、.claude、.codex 之下），"
            "值须是 sha256；")
        say("          核对并移除非法条目后重跑，或删除 .atlas/MANIFEST.json 与 .atlas/VERSION 后重装")
        say("          （平台文件按无旧值处理：等于来包的幂等恢复，不同的指名停止）。")
        die(2)
    if plan["conflicts"]:
        kinds: list[str] = []
        for kind, _, _ in plan["conflicts"]:
            if kind not in kinds:
                kinds.append(kind)
        say(f"错误：平台文件归属无法证明（{'、'.join(kinds)}，共 {len(plan['conflicts'])} 项），"
            "未写入任何文件：")
        for kind, rel, detail in plan["conflicts"][:30]:
            say(f"       - {kind}：{rel}（{detail}）")
        if len(plan["conflicts"]) > 30:
            say(f"       - …共 {len(plan['conflicts'])} 项")
        guidance = {
            "无主同名": "与来包逐文件比对（skills/<名>/…、agents/<名>），确认取舍后自行备份移走或删除，再重跑",
            "本地已改": "先回灌或备份；确认覆盖则加 --force（只覆盖已登记的普通文件）",
            "链接": "移除链接或改回普通文件、普通目录后重跑",
            "类型不符": "移除链接或改回普通文件、普通目录后重跑",
        }
        say("人工处理：")
        shown: list[str] = []
        for kind in kinds:
            if guidance[kind] not in shown:
                shown.append(guidance[kind])
                say(f"       - {kind}：{guidance[kind]}")
        die(2)
    if plan["untrusted"]:
        say(f"  [WARN] 平台清单不作归属依据（{plan['untrusted']}）："
            "只按来包内容幂等比对、不清退，清单原样保留。")
    if plan["overridden"]:
        say(f"  [WARN] --force：覆盖本地已改的平台文件 {len(plan['overridden'])} 项（覆盖自负）：")
        for rel in plan["overridden"][:20]:
            say(f"         - 本地已改 {rel}")

    if create_config:
        stack_profile_rel = f"{new_assets_root}/stack-profile.yaml"
        e2e_cases_rel = f"{new_assets_root}/e2e/cases"
    else:
        rels = {key: layout_print(key) for key in LAYOUT_KEYS_UPDATE}
        stack_profile_rel = rels["stack_profile"]
        e2e_cases_rel = rels["e2e_cases"]

    skeleton = [
        e2e_cases_rel,
        ".atlas/tasks",
        ".atlas/spec/structure/domains",
        ".atlas/spec/structure/global",
        ".atlas/spec/conventions",
    ]
    file_targets = ["atlas.config.yaml", stack_profile_rel, ".atlas/config.yaml",
                    *wiring_files, *plan["incoming"]]
    file_targets += [f".atlas/{name}" for name in ASSEMBLY_ROOT_FILES]
    # 每个骨架目录都要落 .gitkeep，按文件目标向上检查即可覆盖骨架及全部父目录。
    file_targets += [f"{d}/.gitkeep" for d in skeleton]
    conflicts = _preflight_target_conflicts(Path(TARGET), file_targets)
    if conflicts:
        say(f"错误：目标路径冲突（{len(conflicts)} 项），未写入任何文件：")
        for item in conflicts:
            say(f"       - {item}")
        say("人工处理：备份移走占用项或修正布局后重跑。")
        die(2)

    # 先让预览与实跑报告相同的路径冲突，再对实跑应用旧副本覆盖保护。
    if (not DRY_RUN and atlas_has_project_content(TARGET)
            and os.environ.get("ATLAS_ALLOW_OVERWRITE", "0") != "1" and not IS_UPDATE):
        say(f"错误：目标已装配过 atlas（{TARGET}/.atlas 存在 runs 之外的装配内容），本次运行会整包覆盖。")
        say("      副本侧可能有未回灌的本地改动；覆盖会回退副本侧已落地改动。")
        say("      - 明知回退、仍要覆盖：ATLAS_ALLOW_OVERWRITE=1 重新运行")
        say("      - 给新项目开户：换一个没有 .atlas/ 的 --target")
        say("      - 只想预览改动：加 --dry-run")
        die(1)

    if create_config:
        if DRY_RUN:
            say(f"      [dry-run] + atlas.config.yaml（assets_root: {new_assets_root}）")
            if new_adr_dir:
                say(f"                      adr: {new_adr_dir}")
            assets_root = new_assets_root
            adr_dir_rel = new_adr_dir or f"{assets_root}/adr"
        else:
            write_args = ["--root", TARGET, "--write", "--assets-root", new_assets_root]
            if new_adr_dir:
                write_args += ["--adr", new_adr_dir]
            r = run_py([layout_py, *write_args], discard_out=True)
            if r.returncode != 0:
                die(2)
            say(f"      + atlas.config.yaml（assets_root: {new_assets_root}）")
            if new_adr_dir:
                say(f"                      adr: {new_adr_dir}")
            assets_root = layout_print("assets_root")
            adr_dir_rel = layout_print("adr")

    stack_profile = os.path.join(TARGET, stack_profile_rel)
    e2e_cases_dir = os.path.join(TARGET, e2e_cases_rel)
    say(f"  资产根   : {assets_root}")
    say(f"  ADR 根   : {adr_dir_rel}")
    say("")

    # P3-b：active 消融期间拒绝 --update 覆盖 .atlas/（--force + ATLAS_ALLOW_ABLATION_OVERWRITE=1 越过）
    if IS_UPDATE:
        r = subprocess.run(
            [sys.executable, os.path.join(SCRIPT_DIR, "scripts", "ablation.py"),
             "status", "--root", TARGET, "--exit-active", "--quiet"],
            env=py_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if (r.returncode == 10
                and (not FORCE or os.environ.get("ATLAS_ALLOW_ABLATION_OVERWRITE", "0") != "1")):
            say("错误：目标存在未关闭的消融事务（ablation active）；先运行 ablation restore；")
            say("      确需覆盖：--force + ATLAS_ALLOW_ABLATION_OVERWRITE=1（会放弃消融现场）。")
            die(2)

    # ---------------------------------------------------------------- 1. 整包 → .atlas/

    atlas_dest = os.path.join(TARGET, ".atlas")

    # RFC-20261205-03 P1：升级前副本漂移前置清单——必须先于 [1/4] 的 rm -rf。
    # 比的是「副本现状 vs 副本自带 MANIFEST 基线」；未手改的旧副本零漂移 ⇒ 照常升级。
    if IS_UPDATE:
        try:
            _pd_mod = _load_pkg_digest_module()
            _copy_drift = _pd_mod.copy_drift
            _is_excluded_rel = _pd_mod.is_excluded_assembly_rel
        except Exception as _exc:  # noqa: BLE001 —— 检查是安全增强，工具不可用 ⇒ WARN 跳过
            _copy_drift = None
            _is_excluded_rel = lambda _rel: False  # noqa: E731
            say(f"  [WARN] 副本漂移检查不可用（pkg_digest 导入失败：{_exc}），跳过。")
        if _copy_drift is not None:
            drift = _copy_drift(Path(atlas_dest), Path(atlas_dest, "MANIFEST.json"), pkg_dirs)
            if drift["state"] == "unverifiable":
                say(f"  [WARN] 副本漂移无法核验：{drift['reason']}——覆盖自负。")
            else:
                rows = ([("~", p) for p in drift["modified"]]
                        + [("+", p) for p in drift["added"]]
                        + [("-", p) for p in drift["deleted"]])
                if rows:
                    say(f"  [WARN] 副本相对装配基线有漂移（{len(rows)} 项）：")
                    for mark, rel in rows[:20]:
                        say(f"         {mark} .atlas/{rel}")
                    if len(rows) > 20:
                        say(f"         …共 {len(rows)} 项")
                    if any(_is_excluded_rel(rel) for _, rel in rows):
                        say("         注：以上含已退役装配的源仓专属脚本，不走 backflow.py；确认放弃后加 --force。")
                    if FORCE:
                        say("  [WARN] --force：放弃漂移保护，继续覆盖（副本侧改动将丢失）。")
                    else:
                        say("         升级会整包覆盖这些改动；先回灌/提交，或加 --force 覆盖自负。")
                        die(2)

    # RFC-20261114-01：装配集不含出厂测试目录；历史装配残留清理（读**旧** MANIFEST 基线闸，
    # 必须在新基线落盘之前——新 MANIFEST 已无 tests 条目，事后无从对账）。
    # 基线闸在 dry-run 下同样执行（零落盘不保证零拒绝口径）。
    sys.path.insert(0, os.path.join(SCRIPT_DIR, "scripts"))
    try:
        from pkg_digest import cleanup_factory_tests as _cleanup_factory_tests, \
            factory_tests_residual as _factory_tests_residual  # noqa: E402
    except Exception as _exc:  # noqa: BLE001 —— 清理是安全增强，工具不可用 ⇒ WARN 保留现场
        _cleanup_factory_tests = _factory_tests_residual = None
        say(f"  [WARN] 出厂残留清理工具不可用（{ _exc }），跳过 .atlas/tests 清理。")
    if _factory_tests_residual is not None:
        _foreign = _factory_tests_residual(Path(atlas_dest), Path(atlas_dest, "MANIFEST.json"))
        if _foreign:
            say("错误：.atlas/tests 存在出厂基线之外的内容，拒绝清理（--force 越过）：")
            for _rel in _foreign[:10]:
                say(f"       - {_rel}")
            if len(_foreign) > 10:
                say(f"       - …共 {len(_foreign)} 项")
            if not FORCE:
                die(2)
            say("  [WARN] --force：放弃清理保护，删除全部 .atlas/tests（覆盖自负）。")

    say("[1/4] 装配 atlas 包到 .atlas/")
    _excluded_scripts: frozenset[str] = frozenset()
    if os.path.isdir(os.path.join(SCRIPT_DIR, "scripts")):
        try:
            _excluded_scripts = frozenset(_load_pkg_digest_module().NON_ASSEMBLED_SCRIPTS)
        except Exception as _exc:  # noqa: BLE001
            say(f"  [FAIL] 无法加载 scripts/pkg_digest.py 的非装配脚本清单：{_exc}")
            die(1)
    for d in pkg_dirs:
        run(f"rm -rf {atlas_dest}/{d}",
            action=lambda d=d: rm_rf(Path(atlas_dest) / d))
    run(f"rm -f {atlas_dest}/LICENSE",
        action=lambda: Path(atlas_dest, "LICENSE").unlink(missing_ok=True))
    run(f"mkdir -p {atlas_dest}", action=lambda: mkdir_p(Path(atlas_dest)))
    for d in pkg_dirs:
        if os.path.isdir(os.path.join(SCRIPT_DIR, d)):
            _excl = _excluded_scripts if d == "scripts" else frozenset()
            run(f"cp -R {SCRIPT_DIR}/{d} {atlas_dest}/{d}",
                action=lambda d=d, excl=_excl: cp_r(
                    Path(SCRIPT_DIR) / d, Path(atlas_dest) / d, exclude_root_names=excl))
            say(f"      -> .atlas/{d}")

    if _cleanup_factory_tests is not None:
        run("rm -rf <dest>/.atlas/tests（历史装配残留清理，RFC-20261114-01）",
            action=lambda: _cleanup_factory_tests(Path(atlas_dest)))

    if os.path.isfile(os.path.join(SCRIPT_DIR, "LICENSE")):
        run(f"cp {SCRIPT_DIR}/LICENSE {atlas_dest}/LICENSE",
            action=lambda: cp_f(Path(SCRIPT_DIR, "LICENSE"), Path(atlas_dest, "LICENSE")))

    # Apache-2.0 §4(d)：分发含 NOTICE 的作品时须随附 NOTICE（.atlas/ 是分发给采纳方的副本）。
    if os.path.isfile(os.path.join(SCRIPT_DIR, "NOTICE")):
        run(f"cp {SCRIPT_DIR}/NOTICE {atlas_dest}/NOTICE",
            action=lambda: cp_f(Path(SCRIPT_DIR, "NOTICE"), Path(atlas_dest, "NOTICE")))

    # RFC-20261111-03 §5.3：`reader_version` 第二级读装配副本的 `.atlas/package.json`
    # （工具自身版本；被检查仓的 `package.json` 不参与分级）。
    pkg_json = os.path.join(SCRIPT_DIR, "package.json")
    if os.path.isfile(pkg_json):
        run(f"cp {pkg_json} {atlas_dest}/package.json",
            action=lambda: cp_f(Path(pkg_json), Path(atlas_dest, "package.json")))
        say("      -> .atlas/package.json（工具版本来源）")

    # ---------------------------------------------------------------- 2/3. skill 副本与清理

    root = Path(TARGET)

    def _pnote(text: str) -> None:
        say("      " + ("[dry-run] " if DRY_RUN else "") + text)

    def _dry_summary(prefix: str) -> None:
        """干跑预览：一个落点前缀下将新增 / 替换 / 已一致的文件数。"""
        writes = [disk for rel, _, disk in plan["writes"] if rel.startswith(prefix)]
        adds = sum(1 for disk in writes if not disk)
        total = sum(1 for rel in plan["incoming"] if rel.startswith(prefix))
        say(f"      [dry-run] {prefix.rstrip('/')}：新增 {adds} / 替换 {len(writes) - adds}"
            f" / 一致 {total - len(writes)}")

    def _apply(rels: list[str]) -> None:
        """真跑才执行；中途失败 ⇒ 基线按实况重落 + 人工处理指引 + exit 1。"""
        if DRY_RUN:
            return
        try:
            _platform_apply(plan, root, rels, tuple(platform_dirs) + tuple(agent_bases))
        except OSError as exc:
            left = [rel for rel, _, _ in plan["writes"]
                    if plan["carry"].get(rel) != plan["incoming"][rel]]
            left += [rel for rel in plan["removes"] if rel in plan["carry"]]
            pd.stamp_file(Path(SCRIPT_DIR), Path(atlas_dest, "VERSION"), platform=plan["carry"])
            say(f"错误：平台文件写入中断（{exc}）；未完成 {len(left)} 项，已完成的已按实况登记：")
            for rel in left[:20]:
                say(f"       - {rel}")
            say("       .atlas 已刷新；重跑同一命令即可续装未完成项，若仍失败请人工处理上述文件。")
            die(1)

    if INSTALL_SKILL:
        say("[2/4] 装配 skill 副本")
        skill_writes: list[str] = []
        if not skill_srcs:
            say("      未发现 skills/*，跳过。")
        else:
            for skill_src in skill_srcs:
                name = skill_src.name
                if DRY_RUN:
                    for rel in platform_dirs:
                        _dry_summary(f"{rel}/{name}/")
                say(f"      -> {name}（{len(platform_dirs)} 个平台）")
            for rel, _, disk in plan["writes"]:
                if not _is_agent_rel(rel, agent_bases):
                    skill_writes.append(rel)
                    if disk:
                        _pnote(f"~ {rel}（已证归属，替换）")
        _apply(skill_writes)

        say("[2/4] 清理历史与退役 skill")
        for rel in plan["removes"]:
            _pnote(f"- 移除 {rel}（来包已无此文件，旧值匹配）")
        _apply(list(plan["removes"]))
        for note in plan["notes"]:
            say(f"      {note}")
        for d in plan["unregistered"]:
            say(f"      = 保留 {d}/（来包已无此 skill，平台清单未登记，未清退；确认弃用请手动删除）")

        # agent 配置（如 atlas-reviewer）
        if os.path.isdir(os.path.join(SCRIPT_DIR, "agents")):
            agent_writes: list[str] = []
            for agent_src in sorted((PKG / "agents").glob("*.md")):
                if not agent_src.is_file():
                    continue
                if DRY_RUN:
                    for agent_base in agent_bases:
                        _dry_summary(f"{agent_base}/{agent_src.name}")
                say(f"      -> agent {agent_src.name}")
            for rel, _, disk in plan["writes"]:
                if _is_agent_rel(rel, agent_bases):
                    agent_writes.append(rel)
                    if disk:
                        _pnote(f"~ {rel}（已证归属，替换）")
            _apply(agent_writes)
    else:
        say("[2/4] 跳过 skill（--no-skill）")
        say("[2/4] 跳过 skill 清理（--no-skill）")

    # ---------------------------------------------------------------- 4. 骨架

    say("[3/4] 建立骨架")
    for d in skeleton:
        run(f"mkdir -p {TARGET}/{d}", action=lambda d=d: mkdir_p(Path(TARGET) / d))
        gitkeep = os.path.join(TARGET, d, ".gitkeep")
        if not os.path.isfile(gitkeep):
            run(f"touch {gitkeep}", action=lambda g=gitkeep: Path(g).touch())

    # 项目配置模板：结构面常驻本地面申报（RFC-20261126-01）。
    # create-if-missing：--update 与重装保留已有编辑（用户面配置，非包产物——
    # 不在整包刷新白名单内，rm -rf 只清 pkg_dirs）。
    config_yaml = os.path.join(atlas_dest, "config.yaml")
    if os.path.isfile(config_yaml):
        say("      = .atlas/config.yaml 已存在，保留")
    elif DRY_RUN:
        say("      [dry-run] + .atlas/config.yaml（项目配置模板）")
    else:
        run("write .atlas/config.yaml（项目配置模板）",
            action=lambda: Path(config_yaml).write_text(
                "# Atlas 项目配置（install 建模板，--update 保留本文件的已有编辑）\n"
                "# structure.local_dirty_paths：常驻不打算提交的本地面申报（RFC-20261126-01；\n"
                "# finish 新鲜度门与 refresh_structure 基线自进两门同吃；判据单源 =\n"
                "# scripts/refresh_structure.py::load_local_dirty_paths。目录条目以 / 结尾按\n"
                "# 前缀匹配，其余按路径精确匹配；申报消费留痕可审）：\n"
                "# structure:\n"
                "#   local_dirty_paths:\n"
                "#     - scratch/\n"
                "#     - notes.md\n",
                encoding="utf-8"))
        say("      -> .atlas/config.yaml（项目配置模板）")

    if os.path.isfile(stack_profile):
        say(f"      = {stack_profile_rel} 已存在，保留")
    elif DRY_RUN:
        say(f"      [dry-run] + {stack_profile_rel}（由模板按资产根渲染）")
    else:
        mkdir_p(Path(stack_profile).parent)
        r = subprocess.run(
            [sys.executable, "-",
             os.path.join(SCRIPT_DIR, "templates", "stack-profile.yaml"),
             stack_profile, assets_root],
            env=py_env(), text=True, encoding="utf-8", input=(
                "import sys\n"
                "src, dst, assets_root = sys.argv[1], sys.argv[2], sys.argv[3]\n"
                "text = open(src, encoding=\"utf-8\").read().replace(\"{{ASSETS_ROOT}}\", assets_root)\n"
                "open(dst, \"w\", encoding=\"utf-8\", newline=\"\").write(text)\n"
            ),
        )
        if r.returncode != 0:
            die(r.returncode or 1)
        say(f"      + {stack_profile_rel}（草稿，需人工确认）")

    # ---------------------------------------------------------------- 6. 项目接线

    wiring_dir = os.path.join(atlas_dest, "patches", "project-wiring")
    if (not os.path.isfile(os.path.join(wiring_dir, "apply-wiring.py"))
            and os.path.isfile(os.path.join(SCRIPT_DIR, "patches", "project-wiring",
                                            "apply-wiring.py"))):
        wiring_dir = os.path.join(SCRIPT_DIR, "patches", "project-wiring")
    if INSTALL_WIRING:
        say("[4/4] 项目接线（AGENTS.md 指针 + 测试配置 + .gitignore + pi 扩展）")
        if os.path.isfile(os.path.join(wiring_dir, "apply-wiring.py")):
            if DRY_RUN:
                run(join_command([sys.executable, os.path.join(wiring_dir, "apply-wiring.py"),
                                  "--target", TARGET]))
            else:
                r = subprocess.run(
                    [sys.executable, os.path.join(wiring_dir, "apply-wiring.py"),
                     "--target", TARGET, "--apply"],
                    env=py_env(),
                )
                if r.returncode == 0:
                    say("      -> AGENTS.md（atlas 指针段）+ 测试配置 / .gitignore / pi 扩展")
                else:
                    say("错误：项目接线失败，未更新装配版本戳。")
                    die(r.returncode)
        else:
            say("      未发现 patches/project-wiring/apply-wiring.py，跳过。")
    else:
        say("[4/4] 跳过项目接线（--no-wiring）")

    # ---------------------------------------------------------------- 自检

    say("")
    say("自检")

    def c(label: str, path: str) -> None:
        check(label, path)

    c("共享契约", f"{atlas_dest}/shared/global-rules.md")
    c("许可声明", f"{atlas_dest}/NOTICE")
    c("stack-profile 契约", f"{atlas_dest}/shared/stack-profile.md")
    c("后置项账本 schema", f"{atlas_dest}/shared/schemas/deferred.json")
    c("E2E 外部执行报告 schema", f"{atlas_dest}/shared/schemas/e2e-external-report.json")
    c("单一真相源契约", f"{atlas_dest}/shared/single-source.md")
    c("布局契约", f"{atlas_dest}/shared/layout.md")
    c("门登记表", f"{atlas_dest}/shared/gates.md")
    c("收口清单", f"{atlas_dest}/shared/closeout.md")
    c("独立审查骨架契约", f"{atlas_dest}/shared/independent-review.md")
    c("structure 环契约", f"{atlas_dest}/rings/structure/reference.md")
    c("产品事实环契约", f"{atlas_dest}/rings/facts/reference.md")
    c("e2e 环契约", f"{atlas_dest}/rings/e2e/reference.md")
    c("apply 契约", f"{atlas_dest}/apply/reference.md")
    c("校验器 validate_structure", f"{atlas_dest}/validators/validate_structure.py")
    c("校验器 validate_stack_profile", f"{atlas_dest}/validators/validate_stack_profile.py")
    c("校验器 validate_facts", f"{atlas_dest}/validators/validate_facts.py")
    c("校验器 validate_testids", f"{atlas_dest}/validators/validate_testids.py")
    c("校验器 validate_e2e_index", f"{atlas_dest}/validators/validate_e2e_index.py")
    c("校验器 validate_backend_abi_v2", f"{atlas_dest}/validators/validate_backend_abi_v2.py")
    c("校验器 validate_adr", f"{atlas_dest}/validators/validate_adr.py")
    c("校验器 validate_walkthrough", f"{atlas_dest}/validators/validate_walkthrough.py")
    c("校验器 validate_adopt_facts", f"{atlas_dest}/validators/validate_adopt_facts.py")
    c("校验器 validate_bug_ledger", f"{atlas_dest}/validators/validate_bug_ledger.py")
    c("校验器 validate_deferred", f"{atlas_dest}/validators/validate_deferred.py")
    c("产品事实迁移 CLI", f"{atlas_dest}/scripts/atlas_facts_migrate.py")
    c("E2E 脚本生成器", f"{atlas_dest}/scripts/gen_e2e_scripts.py")
    c("版面骨架生成器", f"{atlas_dest}/scripts/gen_layout_spec.py")
    c("结构事实刷新器", f"{atlas_dest}/scripts/refresh_structure.py")
    c("testid 薄桩生成器", f"{atlas_dest}/scripts/gen_testid_stub.py")
    c("审查输入清单生成器", f"{atlas_dest}/scripts/make_review_inputs.py")
    c("变异证明工具", f"{atlas_dest}/scripts/mutation_proof.py")
    c("atlas 自检器", f"{atlas_dest}/scripts/atlas_check.py")
    c("ABI v2 基线落盘器", f"{atlas_dest}/scripts/backend_abi_v2_baseline.py")
    c("变更/缺陷回推 CLI", f"{atlas_dest}/scripts/atlas_change.py")
    c("缺陷回推兼容 CLI", f"{atlas_dest}/scripts/atlas_bug.py")
    c("adopt 静态抽取编排", f"{atlas_dest}/scripts/adopt_static.py")
    c("消融事务工具", f"{atlas_dest}/scripts/ablation.py")
    c("全量消融编排", f"{atlas_dest}/scripts/ablate_all.py")
    c("E2E 评审控制台", f"{atlas_dest}/scripts/e2e_console.py")
    c("控制台静态资源", f"{atlas_dest}/templates/e2e/console/index.html")
    c("适配器脚手架", f"{atlas_dest}/adapters/_scaffold.py")
    c("适配器指南", f"{atlas_dest}/adapters/README.md")
    c("AC 提取器注册表", f"{atlas_dest}/adapters/ac/__init__.py")
    c("AC 提取器（pytest）", f"{atlas_dest}/adapters/ac/pytest.py")
    c("AC 提取器（Vitest/Jest）", f"{atlas_dest}/adapters/ac/js.py")
    c("AC 提取器（JUnit 5）", f"{atlas_dest}/adapters/ac/junit.py")
    c("AC 外部 extractor 运行器", f"{atlas_dest}/adapters/ac/command.py")
    c("JPA 模型解析器", f"{atlas_dest}/adapters/_jpa.py")
    c("Spring Controller 静态解析器", f"{atlas_dest}/adapters/java_web.py")
    c("JUnit 5 + AssertJ 静态解析器", f"{atlas_dest}/adapters/java_tests.py")
    c("图谱后端隔离层", f"{atlas_dest}/adapters/_graph.py")
    c("影响面基准报告器", f"{atlas_dest}/scripts/impact_report.py")
    c("回灌助手", f"{atlas_dest}/scripts/backflow.py")
    c("收口派生器", f"{atlas_dest}/scripts/closeout_derive.py")
    c("后置项 CLI", f"{atlas_dest}/scripts/atlas_defer.py")
    c("写面 claim 仲裁", f"{atlas_dest}/scripts/write_claim.py")
    c("Guarded Continuation CLI", f"{atlas_dest}/scripts/atlas_continue.py")
    c("共享内核（Guarded Continuation）", f"{atlas_dest}/_support/guarded_continuation.py")
    c("共享内核（模块加载器）", f"{atlas_dest}/_support/siblings.py")
    c("共享内核（profile 解析）", f"{atlas_dest}/_support/stack_profile.py")
    c("共享内核（用例块解析）", f"{atlas_dest}/_support/case_block.py")
    c("共享内核（手工走查块解析）", f"{atlas_dest}/_support/manual_block.py")
    c("共享内核（用例 ID 文法）", f"{atlas_dest}/_support/case_id.py")
    c("共享内核（node 运行器判据）", f"{atlas_dest}/_support/pw_runner.py")
    c("共享内核（base query 转发）", f"{atlas_dest}/_support/url_merge.py")
    c("共享内核（审查策略单源）", f"{atlas_dest}/_support/review_policy.py")
    c("共享内核（审查范围封口）", f"{atlas_dest}/_support/review_scope_core.py")
    c("共享内核（变更/缺陷台账）", f"{atlas_dest}/_support/bug_record.py")
    c("共享内核（变更/缺陷回推）", f"{atlas_dest}/_support/bug_backflow.py")
    c("变更/缺陷台账 schema", f"{atlas_dest}/templates/bug/record.schema.json")
    c("共享内核（布局解析）", f"{atlas_dest}/_support/layout.py")
    c("共享内核（治理 schema/canonical）", f"{atlas_dest}/_support/governance_schema.py")
    c("共享内核（安全路径/原子代际）", f"{atlas_dest}/_support/governance_io.py")
    c("共享内核（证据归档）", f"{atlas_dest}/_support/evidence_archive.py")
    c("共享内核（维度解析）", f"{atlas_dest}/_support/ac_coverage.py")
    c("共享内核（backend ABI v2）", f"{atlas_dest}/_support/backend_abi_v2.py")
    c("共享内核（execution 生产者 v2）", f"{atlas_dest}/_support/backend_exec_v2.py")
    c("共享内核（后置项账本）", f"{atlas_dest}/_support/deferred.py")
    c("共享内核（E2E 外部执行接入）", f"{atlas_dest}/_support/e2e_external.py")
    c("pi 宿主扩展", f"{atlas_dest}/extensions/pi.ts")
    c("结构模板", f"{atlas_dest}/templates/structure/_meta.json")
    c("产品事实模板", f"{atlas_dest}/templates/facts/domain.md")
    c("E2E 模板", f"{atlas_dest}/templates/e2e/e2e-index.md")
    c("ADR 模板", f"{atlas_dest}/templates/adr/template.md")
    c("审查指引模板", f"{atlas_dest}/templates/reviews/README.md")
    c("stack-profile（资产根）", stack_profile)
    c("structure spec 根", os.path.join(TARGET, ".atlas", "spec", "structure"))
    c("testid 薄桩目录", os.path.join(TARGET, ".atlas", "spec", "conventions"))
    c("workflow 参数配置", os.path.join(TARGET, ".atlas", "config.yaml"))
    c("e2e 用例分片目录", e2e_cases_dir)

    if INSTALL_WIRING and not DRY_RUN:
        agents_md = os.path.join(TARGET, "AGENTS.md")
        agents_text = ""
        if os.path.isfile(agents_md):
            agents_text = open(agents_md, encoding="utf-8", errors="replace").read()
        if "<!-- ATLAS:START -->" in agents_text:
            say("  [OK]   AGENTS.md atlas 指针段")
        else:
            say("  [WARN] AGENTS.md atlas 指针段未生效（见 patches/project-wiring/README.md）")

    if INSTALL_SKILL and not DRY_RUN:
        for skill_src in sorted((PKG / "skills").iterdir()) if (PKG / "skills").is_dir() else []:
            if not skill_src.is_dir():
                continue
            name = skill_src.name
            for rel in platform_dirs:
                entry = os.path.join(TARGET, rel, name, "SKILL.md")
                c(f"skill {name}（{rel}）", entry)
                if os.path.isfile(entry):
                    with open(entry, encoding="utf-8", errors="replace") as fh:
                        if not any(ln.rstrip("\n") == f"name: {name}" for ln in fh):
                            say(f"  [FAIL] {rel}/{name} SKILL.md frontmatter 的 name 与目录名不符")
                            FAIL = 1

    say("")
    if FAIL:
        say("装配失败，见上面 [FAIL]。")
        die(1)

    # P3 装配版本戳（2026-10-05）：F54 干跑闸 + RFC-20261023-02 manifest 同点落。
    if DRY_RUN:
        say("  [dry-run] 装配版本戳（未落盘：干跑不产生装配态变更）")
    else:
        try:
            digest = pd.stamp_file(Path(SCRIPT_DIR), Path(atlas_dest, "VERSION"),
                                   platform=plan["carry"])
        except Exception:  # noqa: BLE001 —— 硬错而非 WARN（F37）：装配 0 文件不是合法装配
            say("  [FAIL] 版本戳落盘失败：装配集为空或 pkg_digest 不可用 ⇒ 装配态无法对账。")
            diag = join_command([sys.executable, os.path.join(SCRIPT_DIR, "scripts", "pkg_digest.py"), SCRIPT_DIR])
            say(f"         诊断：{diag}")
            die(1)
        say(f"  [ok] .atlas/VERSION 装配版本戳（{digest}）")
        manifest_path = os.path.join(atlas_dest, "MANIFEST.json")
        if os.path.isfile(manifest_path) and os.path.getsize(manifest_path) > 0:
            say("  [ok] .atlas/MANIFEST.json 装配基线（逐文件摘要）")
        else:
            say("  [FAIL] 装配基线 manifest 未落下（.atlas/MANIFEST.json）⇒ 装配态无法逐文件对账。")
            die(1)

    # 首建提示（只留「首次开户（二选一）」段，按源码痕迹排序两条入口）
    if not DRY_RUN:
        if IS_UPDATE:
            say("刷新完成。")
            say("")
            say("项目工程线束与各平台 Skills 副本已对账刷新为最新版本。")
            say("下一步：运行 atlas check --fast 复核项目门禁状态。")
        else:
            first_run_mark = ""
            for marker in ("package.json", "requirements.txt", "pyproject.toml", "go.mod",
                           "Cargo.toml", "pom.xml", "build.gradle", "composer.json",
                           "Gemfile", "src", "app", "pages", "frontend", "backend",
                           "web", "mobile"):
                if os.path.exists(os.path.join(TARGET, marker)):
                    first_run_mark = marker
                    break

            say("装配完成。")
            say("")
            say("首次开户（二选一）：")
            say("存量项目 → /atlas-apply adopt —— 只登记既有结构基线 + 开户最小集：")
            say("           不重写老产品事实、不为老页面补历史用例。")
            say("全新项目 → /atlas-apply all —— structure → facts → e2e 逐环全量。")
            if first_run_mark:
                say(f"（检测到 {first_run_mark}：看起来是前者；也可以只说「帮我把这个项目接入 Atlas 工作流」）")
            else:
                say("（未检测到既有源码：看起来是后者；也可以只说「跑一下三环全量构建，建立应然基线」）")
            say(f"Agent 会先带你核对 {stack_profile_rel}（origin / apps / role / adapters）")
            say("再落盘；占位符替换前 atlas check 判 FAIL 属预期，不是装坏了。")
            say("下一步：先在 Agent 中完成开户，再运行 atlas check --fast 验证门禁。")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except OSError as exc:
        # bash `set -e` 对位：文件系统意外失败 ⇒ 静默非零退出（cp/rm 的失败面）。
        print(f"install.py: {exc}", file=sys.stderr)
        sys.exit(1)
