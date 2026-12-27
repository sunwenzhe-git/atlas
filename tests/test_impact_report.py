#!/usr/bin/env python3
"""`scripts/impact_report.py`（影响面基准）的「喂坏输入必红」判据。

为什么要它：impact 对账门以本报告的候选面为预测侧——反查错 / 不可复现 /
三态失守，对账门就全是噪音。三侧（D202 后纯语义透镜，无外部后端依赖）：
  1. FRAS 1-hop 反向候选正确（R 边命中 + 确定性排序）；
  2. 确定性：同代码态双跑 impact.json 字节一致（无时间戳）；
  3. 三态：未维护语义透镜 ⇒ exit 3 + `not_ready`（显式可见跳过）；
  4. 用法错：零输入 ⇒ exit 1（响亮，不得产出空基准装样子）。

变异：往 payload 里加 generated_at ⇒ 第 2 侧红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "impact_report.py"


def mk(root: Path) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text("product: 夹具\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "t"], check=True)
    (root / "backend" / "app").mkdir(parents=True, exist_ok=True)
    (root / "backend" / "app" / "utils.py").write_text("def send_email():\n    pass\n",
                                                       encoding="utf-8")
    # 轻量语义透镜夹具：两条 R 边指向 utils.py（D202 两级透镜落点）
    fras_dir = root / ".atlas" / "spec" / "structure" / "global"
    fras_dir.mkdir(parents=True, exist_ok=True)
    (fras_dir / "cognition.fras").write_text(
        "backend/app/api/routes/login.py[DU5T]: F:登录路由 | R:code:backend/app/utils.py | A:login | S:-\n"
        "backend/app/api/routes/users.py[DU5T]: F:用户路由 | R:code:backend/app/utils.py | A:createUser | S:-\n",
        encoding="utf-8"
    )
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "init"], check=True)


def run(root: Path, *extra: str) -> tuple[subprocess.CompletedProcess, Path | None]:
    out_dir = root / ".report-out"
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--out", str(out_dir), *extra],
        capture_output=True, text=True, timeout=120)
    j = out_dir / "impact.json"
    return p, (j if j.exists() else None)


def test_1hop_candidates_and_determinism(tmp_path) -> None:
    """FRAS 1-hop 反向候选提取 + 双跑字节一致（确定性 = 对账门的前提）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root)
        p, j = run(root, "--paths", "backend/app/utils.py")
        assert p.returncode == 0, p.stderr
        payload = json.loads(j.read_text(encoding="utf-8"))
        assert payload["backend"] == "scope_aware_fras"
        assert payload["touched_files"] == ["backend/app/utils.py"]
        # 1-hop 反查命中两条 R 边源文件
        expected = ["backend/app/api/routes/login.py", "backend/app/api/routes/users.py"]
        assert sorted(payload["aoci_candidates"]) == expected
        assert "generated_at" not in json.dumps(payload)  # 无时间戳：可复现

        # 双跑字节一致
        p2, j2 = run(root, "--paths", "backend/app/utils.py")
        assert p2.returncode == 0, p2.stderr
        assert j.read_bytes() == j2.read_bytes()


def test_not_ready_when_no_lens(tmp_path) -> None:
    """未维护语义透镜（无 cognition.fras / aoci.code.txt）⇒ 显式 exit 3 + not_ready。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text("product: 夹具\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        p, j = run(root, "--symbols", "x")
        assert p.returncode == 3, (p.stdout, p.stderr)
        assert json.loads(p.stdout)["status"] == "not_ready"
        assert j is None  # 未就绪不得产出半成品


def test_usage_error_when_no_inputs(tmp_path) -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root)
        p, j = run(root)
        assert p.returncode == 1, (p.stdout, p.stderr)
        assert j is None


def test_diff_report_keeps_git_path_identity(tmp_path) -> None:
    mk(tmp_path)
    rel = "backend/app/订单.py"
    target = tmp_path / rel
    (target.parent / "utils.py").rename(target)
    lens = tmp_path / ".atlas/spec/structure/global/cognition.fras"
    lens.write_text(lens.read_text(encoding="utf-8").replace("utils.py", target.name),
                    encoding="utf-8")
    for cmd in (["config", "core.quotePath", "true"], ["add", "-A"], ["commit", "-qm", "rename"]):
        subprocess.run(["git", *cmd], cwd=tmp_path, check=True)
    target.write_text("def send_email(): return True\n", encoding="utf-8")
    result, out = run(tmp_path, "--diff-base", "HEAD")
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["touched_files"] == [rel]
    assert len(report["aoci_candidates"]) == 2
