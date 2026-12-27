"""源包内容摘要（P3 装配版本戳；2026-10-05；F30 装配集收窄 / F37 过滤口径 2026-10-15）。

**装配基线 manifest（2026-10-23，`RFC-20261023-02` ②）**：聚合摘要只能回答「变没变」，
回答不了「变在哪」——逐文件明细此前要另跑 `backflow.py`。`stamp_file()` 现在同点落
`.atlas/MANIFEST.json`（`{digest, files: {rel_posix: sha256}}`，与 VERSION 同一次遍历产出，
无二次读盘）。**写序定死：先 MANIFEST 后 VERSION**——VERSION 在场即 manifest 已齐；
VERSION 在场而 manifest 缺/空 = 干净的「旧装配」语义（半态协议，评审 B1）。判定
「装配态一致」的充分条件 = 摘要相等 ∧ manifest 覆盖装配集完整；未逐项解释的差异
（`backflow.py` 三态对账）只能记「不一致（已解释）」，不得记一致（运行时仍 WARN——
漂移是常态信号，非门禁失败）。manifest 落 target 侧 `.atlas/`，不在装配集白名单内，
不参与摘要（无自指）。

双端共用算法：install.sh 装配完成时对源包算摘要落 `<target>/.atlas/VERSION`；
副本侧 `atlas_check.py` 导入本模块重算当前源包摘要比对——不一致 ⇒ WARN（源包已
前进/落后于装配态；生效路径与差异明细见 `scripts/atlas_check.py` 装配版本门 WARN
文案：`atlas upgrade`/`atlas update` + 本地源仓 `install.sh` 两支路 + `backflow.py`
三态，`DESIGN.md` D79 ⑤）。**不依赖 git**（源包无仓库）；
摘要直接探测内容漂移，比版本号更贴「对账」本意。

**算法（F30，2026-10-15）**：摘要只遍历**装配集**——install.sh 实际拷入 `.atlas/`
的目录白名单（以 `ASSEMBLY_COVER_DIRS` 常量为准：包内 `shared`、`rings`、`apply`、
`scripts`、`templates`、`adapters`、`validators`、`patches`、`_support`、`extensions`
十目录 + `LICENSE`/`NOTICE`/`package.json` 顶层文件 + `skills/*` + `agents/*`；
`tests` 自 RFC-20261114-01 起不在拷集）。
`package.json` 与 `LICENSE`/`NOTICE` 同档：
install.py 第 [6] 步把它拷成 `.atlas/package.json`（工具版本来源），故纳入摘要。
`skills/*` 与 `agents/*` 由 install.py [2/4] 段装到平台目录（不进 `.atlas/`），属装配集，
一并入摘要（RFC-20261226-01 §2.1）。
旧口径遍历整个工作目录 ⇒ 源包只改 CHANGELOG/README/docs 等非装配文件也会让
「装配版本」门 WARN（R6 现场实证：每次 CHANGELOG 变更装配戳全变）。
**白名单 ⇔ install.sh 拷贝列表双向同步钉**见 `tests/test_tools.py` 的
`test_f30_assembly_cover_in_sync_with_install_sh`——防将来新增拷贝目录自成摘要盲区。
按相对 POSIX 路径排序，逐文件喂 `f"{rel}\0{sha256_hex(content)}\n"` 进 sha256，
取前 16 位十六进制。**改动算法须 install.sh 与 atlas_check 两侧同步**
（本模块是唯一实现点，两侧都 import 它）。

**平台清单（RFC-20261226-01 §2.1）**：`stamp_file(platform=…)` 在 MANIFEST 追加顶层键
`platform` = {目标根相对路径: sha256}，记录 install.py 实际装到平台目录的每个文件，与源包
`files` 分列；不传则不写该键（既有两键形态不变）。install.py 用它证明平台文件归属：
登记旧值匹配才替换或清退，无主同名冲突指名停止。形态与路径判据 =
`platform_section_errors`（限定平台前缀、拒绝越界），配套读取 = `read_manifest`。

**过滤口径（F37，2026-10-15）**：`SKIP_DIRS` 判据用**根相对** parts——旧口径拿绝对
parts 判，而绝对路径含路径上每一级目录名；npm 全局安装的源包位于
`<prefix>/lib/node_modules/<pkg>`，于是**每个文件**都命中 `node_modules` 被滤掉 ⇒
`files == []` ⇒ 摘要恒为 `sha256('')[:16] = e3b0c44298fc1c14`，而 install.sh 落戳与
atlas_check 重算**两侧同错** ⇒ 恒等 ⇒ 「装配版本」门在任何漂移下都不报红
（现场实证：装配态打印 `源包与装配态一致（e3b0c44298fc1c14）`）。
同时把「装配集为空」由静默空摘要改为**响亮报错**（`EmptyAssembly`）——
「装配 0 文件」不得被记成一次合法装配。
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"}
SKIP_SUFFIXES = (".pyc", ".DS_Store")
# 装配集白名单（F30）：与 install.py 的 pkg_dirs 白名单 + [2]/[6] 步拷集 对齐；
# 目前口径 = 这些目录/顶层件之外的 CHANGELOG/README/docs 等不进摘要。
# package.json 与 LICENSE/NOTICE 同档：install.py [6] 步拷成 `.atlas/package.json`
# （工具版本来源），不纳入摘要则副本手改该文件对「装配版本」门不可见（RFC-20261205-03 另批）。
# RFC-20261114-01：不含出厂测试目录 tests/（出厂测试回归源包验收面）。
# RFC-20261226-01：agents/ 随 install.py [2/4] 段装到平台 agent 目录，属装配集。
ASSEMBLY_COVER_DIRS = ("shared", "rings", "apply", "scripts", "templates", "adapters",
                       "validators", "patches", "_support", "skills", "extensions", "agents")
ASSEMBLY_COVER_FILES = ("LICENSE", "NOTICE", "package.json")

# 平台落点前缀（install.py 的实际写点）：skill 副本 = `<平台 skills 目录>/<skill 名>/…`；
# agent 配置 = `<agent 目录>/<名>.md`。MANIFEST.platform 的键只准落在这两类前缀之下。
PLATFORM_SKILL_DIRS = (".agents/skills", ".claude/skills", ".codex/skills")
PLATFORM_AGENT_BASES = (".agents", ".claude/agents", ".codex/agents")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")

# RFC-20261207-05：仅服务于 Atlas 源仓运维 / 发版 / 巡检 / 靶场 / 宿主 eval CLI 的脚本，
# 不随 install.py 拷入业务采纳仓 .atlas/scripts/，不进摘要与 backflow，不触发虚假版本漂移。
NON_ASSEMBLED_SCRIPTS = (
    "atlas_eval.py",
    "atlas_trace.py",
    "blind_arms.py",
    "changelog_guard.py",
    "decision_record_check.py",
    "duty_signals.sh",
    "ledger_snapshot.py",
    "preflight.py",
    "promotion_readiness.py",
    "recall_campaign.py",
    "recall_report.py",
    "release.py",
    "run_playground_benchmark.py",
    "run_playground_full_workflow.py",
    "sync_artifacts.py",
    "text_surface_usage.py",
)
_EXCLUDED_SCRIPT_RELS = frozenset(f"scripts/{name}" for name in NON_ASSEMBLED_SCRIPTS)


def is_excluded_assembly_rel(rel: str) -> bool:
    """判定根目录相对路径是否属于非装配源仓脚本（兼容 Windows 反斜杠）。"""
    return rel.replace("\\", "/") in _EXCLUDED_SCRIPT_RELS

# 缓存类豁免（与 SKIP_DIRS/SKIP_SUFFIXES 同口径）：清理基线闸不把运行态产物当采纳方内容。
_CLEANUP_SKIP_DIRS = {"__pycache__", ".pytest_cache"}
_CLEANUP_SKIP_SUFFIXES = (".pyc", ".DS_Store")


def factory_tests_residual(atlas_dest: Path, manifest_path: Path) -> list[str]:
    """`.atlas/tests` 下**出厂基线之外**的文件清单（根相对 POSIX 路径）。

    RFC-20261114-01 基线闸：装配集已不含出厂测试目录，历史装配残留的 `.atlas/tests`
    在装配/更新时应清理；已退役的「对齐测试」门曾以目录在场即跑，该语义会邀请采纳方
    往该目录种自己的内容，rm 不可逆 ⇒ 只有全部命中 `.atlas/MANIFEST.json` 登记的 sha256
    （纯出厂残留）才允许整删；任何基线外 / hash 不符文件出现在返回列表里 ⇒
    调用方必须响亮拒绝（--force 越过）。缓存类（__pycache__ / .pyc / .DS_Store）
    豁免不算采纳方内容。无 tests 目录 ⇒ 空列表（幂等 no-op）。
    """
    tests_dir = atlas_dest / "tests"
    if not tests_dir.is_dir():
        return []
    baseline: dict[str, str] = {}
    if manifest_path.is_file():
        try:
            baseline = (json.loads(manifest_path.read_text(encoding="utf-8"))
                        .get("files") or {})
        except (ValueError, OSError):
            baseline = {}
    foreign: list[str] = []
    for p in sorted(tests_dir.rglob("*")):
        if not p.is_file():
            continue
        parts = set(p.relative_to(atlas_dest).parts)
        if parts & _CLEANUP_SKIP_DIRS or p.name.endswith(_CLEANUP_SKIP_SUFFIXES):
            continue
        rel = p.relative_to(atlas_dest).as_posix()
        expected = baseline.get(rel)
        if expected is None:
            foreign.append(f"{rel}（基线外）")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            foreign.append(f"{rel}（hash 不符）")
    return foreign


def cleanup_factory_tests(atlas_dest: Path) -> None:
    """整目录删除 `.atlas/tests`（调用方已通过 `factory_tests_residual` 基线闸）。"""
    if not (atlas_dest / "tests").exists():
        return
    shutil.rmtree(atlas_dest / "tests")


class EmptyAssembly(ValueError):
    """装配集过滤后为空（一个可摘要的文件都没有）——摘要必然等于 `sha256('')`。

    这是**响亮错误**而非合法结果：空摘要可用于对账的前提不成立（两侧都取空值就恒等，
    门变成只会通过的门）。`atlas_check` 对本类单列一条 WARN；install.sh 侧直接硬错。
    """


def _assembly_files(root: Path) -> list[Path]:
    """装配集内的可摘要文件（已过滤、已排序）。根越界/装配集为空 ⇒ 响亮报错。"""
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    files: list[Path] = []
    for rel_dir in ASSEMBLY_COVER_DIRS:
        base = root / rel_dir
        if not base.is_dir():
            continue
        files.extend(p for p in base.rglob("*") if p.is_file())
    for rel_file in ASSEMBLY_COVER_FILES:
        p = root / rel_file
        if p.is_file():
            files.append(p)
    # 判据用**根相对** parts（F37）：绝对 parts 含路径上每一级目录名，npm 全局安装的
    # 源包必然位于 <prefix>/lib/node_modules/<pkg> ⇒ 命中 node_modules 后全被滤掉。
    # 根相对后，只有 `node_modules` 真落在装配集内部时才命中（那本来就该跳过）。
    files = sorted(
        p for p in files
        if not (set(p.relative_to(root).parts) & SKIP_DIRS)
        and not p.name.endswith(SKIP_SUFFIXES)
        and not is_excluded_assembly_rel(p.relative_to(root).as_posix())
    )
    if not files:
        raise EmptyAssembly(
            f"装配集为空：{root} 下 {list(ASSEMBLY_COVER_DIRS)} + "
            f"{list(ASSEMBLY_COVER_FILES)} 内没有可摘要的文件（空摘要不可用于对账）")
    return files


def manifest(root: Path) -> dict:
    """装配基线：`{digest, files}`——聚合摘要 + 逐文件 sha256（同一次遍历产出）。

    `files` 的键 = 根相对 POSIX 路径；摘要算法与旧 `digest()` 逐字节一致（文件序 =
    装配集排序，逐文件喂 `rel\\0sha256\\n`）。
    """
    root = Path(root)
    files = _assembly_files(root)
    hashes: dict[str, str] = {}
    h = hashlib.sha256()
    for p in files:
        rel = p.relative_to(root).as_posix()
        fh = hashlib.sha256(p.read_bytes()).hexdigest()
        hashes[rel] = fh
        h.update(f"{rel}\0{fh}\n".encode("utf-8"))
    return {"digest": h.hexdigest()[:16], "files": hashes}


def copy_drift(atlas_dest: Path, manifest_path: Path, expected_dirs) -> dict:
    """副本侧漂移（RFC-20261205-03 P1）：`<target>/.atlas` 现状 ⇔ 它自带 MANIFEST 基线。

    比的是「副本现状 vs 副本自带基线」，**不是**「副本 vs 源包」——未手改的旧副本
    基线自洽 ⇒ 零漂移，`--update` 照常放行（D93 的「未跟踪且过期 ⇒ 被逼 --force」
    不复现）。

    比对面严格限定为**实际装配集**：`expected_dirs`（调用方传 install.py 的
    `pkg_dirs`，单一来源）下的文件 + `ASSEMBLY_COVER_FILES` 顶层文件。必须排除
    `skills/*`（`ASSEMBLY_COVER_DIRS` 含 skills，但 `.atlas` 从不装）与旧基线的
    `tests/*` 键，否则健康副本会被判 `deleted`。

    `added` 的旧基线兼容：仅当新文件所属顶层目录在基线中**已有键**时才报；
    基线完全没有该顶层键（旧基线未覆盖，如历史 `package.json`）⇒ 跳过，不误报。

    返回 `{"state": "ok"|"unverifiable", "reason", "modified", "added", "deleted"}`；
    `unverifiable` = 无 MANIFEST / 坏 JSON / 半态（manifest 与 VERSION 不配套）/
    副本装配集不可枚举——调用方只 WARN 放行，不阻断存量。
    """
    result = {"state": "ok", "reason": "", "modified": [], "added": [], "deleted": []}
    manifest_path = Path(manifest_path)
    atlas_dest = Path(atlas_dest)

    def unverifiable(reason: str) -> dict:
        return {**result, "state": "unverifiable", "reason": reason}

    if not manifest_path.is_file():
        return unverifiable("缺 .atlas/MANIFEST.json（旧装配）")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return unverifiable(f"MANIFEST.json 不可读：{exc}")
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        return unverifiable("MANIFEST.json 形态非法（应为 {digest, files} 两键）")

    version_file = atlas_dest / "VERSION"
    if not version_file.is_file():
        return unverifiable("缺 .atlas/VERSION，无法核验基线配套（半态/旧装配）")
    stamped = ""
    try:
        for line in version_file.read_text(encoding="utf-8", errors="replace").splitlines():
            stamped = line.strip()
            break
    except OSError as exc:
        return unverifiable(f".atlas/VERSION 不可读：{exc}")
    if not stamped:
        return unverifiable(".atlas/VERSION 首行为空，无法核验基线配套")
    recorded_digest = data.get("digest")
    if not isinstance(recorded_digest, str) or not recorded_digest:
        return unverifiable("MANIFEST.json 缺 digest，无法核验基线配套")
    if recorded_digest != stamped:
        return unverifiable(
            f"manifest 与 VERSION 不配套（manifest {recorded_digest} ≠ 装配戳 {stamped}）——半态装配")

    expected = set(expected_dirs)
    covered_files = set(ASSEMBLY_COVER_FILES)

    def in_scope(rel: str) -> bool:
        if rel in covered_files:
            return True
        top, sep, _ = rel.partition("/")
        return bool(sep) and top in expected

    all_baseline = {str(k): str(v) for k, v in data["files"].items() if in_scope(str(k))}
    # 先在过滤排除脚本之前计算 baseline_dirs，防仅含排除脚本的旧清单丢失 "scripts" 目录身份。
    baseline_dirs = {rel.split("/", 1)[0] for rel in all_baseline if "/" in rel}
    baseline = {k: v for k, v in all_baseline.items() if not is_excluded_assembly_rel(k)}
    excluded_baseline = {k: v for k, v in all_baseline.items() if is_excluded_assembly_rel(k)}

    try:
        actual_raw = manifest(atlas_dest)["files"]
    except EmptyAssembly as exc:
        has_disk_excluded = (
            "scripts" in expected
            and "scripts" in baseline_dirs
            and any((atlas_dest / rel).exists() or (atlas_dest / rel).is_symlink()
                    for rel in _EXCLUDED_SCRIPT_RELS)
        )
        if not excluded_baseline and not has_disk_excluded:
            return unverifiable(f"副本装配集不可枚举：{exc}")
        actual_raw = {}
    except ValueError as exc:
        return unverifiable(f"副本装配集不可枚举：{exc}")

    actual = {str(k): str(v) for k, v in actual_raw.items()
              if in_scope(str(k)) and not is_excluded_assembly_rel(str(k))}

    result["modified"] = sorted(k for k in set(baseline) & set(actual)
                                if baseline[k] != actual[k])
    result["deleted"] = sorted(set(baseline) - set(actual))
    result["added"] = sorted(k for k in set(actual) - set(baseline)
                             if "/" in k and k.split("/", 1)[0] in baseline_dirs)

    # RFC-20261207-05：NON_ASSEMBLED_SCRIPTS 已退出 manifest() 摘要口径，必须直接读盘核对：
    # - 旧基线登记且磁盘未改动/已缺席 ⇒ 忽略（升级清理不误报 deleted）；
    # - 旧基线登记但磁盘哈希不符（或变成目录/符号链接）⇒ 照常记 modified 阻断；
    # - 基线未登记（post-RFC 精简态）且磁盘手工放回 ⇒ 记 added 防止 rm_rf 静默误删。
    if "scripts" in expected:
        for rel in sorted(_EXCLUDED_SCRIPT_RELS):
            disk_p = atlas_dest / rel
            exists_on_disk = disk_p.exists() or disk_p.is_symlink()
            if rel in excluded_baseline:
                if not exists_on_disk:
                    continue
                if disk_p.is_symlink() or not disk_p.is_file():
                    result["modified"].append(rel)
                    continue
                try:
                    actual_sha = hashlib.sha256(disk_p.read_bytes()).hexdigest()
                except OSError:
                    result["modified"].append(rel)
                    continue
                if actual_sha != excluded_baseline[rel]:
                    result["modified"].append(rel)
            elif "scripts" in baseline_dirs and exists_on_disk:
                result["added"].append(rel)
        result["modified"].sort()
        result["added"].sort()
    return result


def digest(root: Path) -> str:
    """源包装配集摘要（前 16 位十六进制）。root 不存在 ⇒ ValueError；装配集为空 ⇒ EmptyAssembly。"""
    return manifest(root)["digest"]


def platform_section_errors(section, skill_dirs=PLATFORM_SKILL_DIRS,
                            agent_bases=PLATFORM_AGENT_BASES) -> list[str]:
    """平台清单（`MANIFEST.platform`）的形态与路径判据：返回违规说明，空列表 = 合法。

    合法形态 = 对象，键为目标根相对 POSIX 路径且只准落在两类前缀之下：
    `<skill_dirs 之一>/<skill 名>/…`（至少再两级）或 `<agent_bases 之一>/<名>.md`（恰一级）；
    值为 sha256 的 64 位十六进制串。反斜杠、绝对路径、空段、`.` / `..` 段、前缀之外的
    键一律指名——平台清单决定安装器往哪写、删哪些文件，越界键不得静默放过。
    """
    if not isinstance(section, dict):
        return [f"platform 应为对象，实为 {type(section).__name__}"]
    errors: list[str] = []
    for key, value in section.items():
        if not isinstance(key, str) or not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
            errors.append(f"{key}：值应为 sha256 十六进制串")
            continue
        parts = key.split("/")
        shape_ok = ("\\" not in key and all(p not in ("", ".", "..") for p in parts))
        skill_dir = next((d for d in skill_dirs if key.startswith(d + "/")), None)
        agent_base = next((b for b in agent_bases if key.startswith(b + "/")), None)
        if skill_dir is not None:
            shape_ok = shape_ok and len(parts) >= len(skill_dir.split("/")) + 2
        elif agent_base is not None:
            shape_ok = shape_ok and len(parts) == len(agent_base.split("/")) + 1 \
                and parts[-1].endswith(".md")
        else:
            shape_ok = False
        if not shape_ok:
            errors.append(f"{key}：不在平台落点前缀之内或路径形态非法")
    return errors


def read_manifest(atlas_dest: Path) -> tuple[dict | None, str]:
    """读 `.atlas/MANIFEST.json` 并核 VERSION 配套：`(data | None, reason)`。

    - `(data, "")`：配套（`digest` == VERSION 首行）——清单里的旧值可作归属依据；
    - `(data, reason)`：清单可读但不配套（半态）——旧值不作依据，调用方原样携带；
    - `(None, reason)`：文件缺席 / 不可读 / 形态非法（应为 `{digest, files}`，`files` 为
      路径到 sha256 的映射）。只认 `digest` 与 `files`，其余顶层键（如 `platform`）原样保留在
      `data` 里，由调用方按 `platform_section_errors` 判。
    """
    manifest_path = Path(atlas_dest) / "MANIFEST.json"
    if not manifest_path.is_file():
        return None, "缺 .atlas/MANIFEST.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return None, f"MANIFEST.json 不可读：{exc}"
    if (not isinstance(data, dict) or not isinstance(data.get("digest"), str)
            or not data["digest"] or not isinstance(data.get("files"), dict)
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in data["files"].items())):
        return None, "MANIFEST.json 形态非法（应为 {digest, files} 两键）"
    version_path = Path(atlas_dest) / "VERSION"
    try:
        with open(version_path, encoding="utf-8", errors="replace") as fh:
            stamped = fh.readline().strip()
    except OSError as exc:
        return data, f"缺 .atlas/VERSION，无法核验基线配套：{exc}"
    if not stamped:
        return data, ".atlas/VERSION 首行为空，无法核验基线配套"
    if stamped != data["digest"]:
        return data, f"manifest 与 VERSION 不配套（manifest {data['digest']} ≠ 装配戳 {stamped}）"
    return data, ""


def stamp_file(source_dir: Path, target_version_file: Path, platform: dict | None = None) -> str:
    """装配落戳：**先** MANIFEST.json（逐文件基线）**后** VERSION（摘要行 + 时间行 + 源包路径行）。

    写序是半态协议的一部分（评审 B1）：任何中断都不会留下「VERSION 新而 manifest 缺」
    的可信态。`platform` 给定时写入顶层键 `platform`（目标根相对路径 → sha256，按路径
    排序）；不给定则不写该键。返回摘要。
    """
    import datetime

    m = manifest(source_dir)
    d = m["digest"]
    if platform is not None:
        m["platform"] = dict(sorted(platform.items()))
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    target_version_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file = target_version_file.parent / "MANIFEST.json"
    manifest_file.write_text(
        json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    target_version_file.write_text(f"{d}\n{now}\n{source_dir.resolve()}\n", encoding="utf-8")
    return d


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: pkg_digest.py <source-dir>", file=sys.stderr)
        sys.exit(2)
    try:
        print(digest(Path(sys.argv[1])))
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
