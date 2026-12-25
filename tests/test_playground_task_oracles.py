"""36 任务实验 oracle 的正反对照，不启动 Agent。"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from _platform import is_windows
from _support.win_compat import split_command

TASKS = {
    task["task_id"]: task
    for task in json.loads(
        (Path(__file__).resolve().parents[1] / "tests/fixtures/rfc-20261127-03/playground-36/tasks.json").read_text()
    )
}


def _oracle_argv(cmd: str) -> tuple[list[str], str | None]:
    """把 POSIX heredoc 命令拆成跨平台 argv + 可选 stdin（Windows 无 bash 时用）。"""
    m = re.match(r"^python3\s+-\s+<<'PY'\n([\s\S]*)\nPY\s*$", cmd)
    if m:
        return [sys.executable, "-c", m.group(1)], None
    m = re.match(r"^node\s+--input-type=module\s+<<'JS'\n([\s\S]*)\nJS\s*$", cmd)
    if m:
        return ["node", "--input-type=module", "-"], m.group(1)
    parts = split_command(cmd)
    if parts and parts[0] == "python3":
        return [sys.executable, *parts[1:]], None
    return parts, None


def run_oracle(tmp_path: Path, task_id: str, files: dict[str, str]) -> subprocess.CompletedProcess:
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    cmd = TASKS[task_id]["test_command"]
    if is_windows():
        argv, stdin_text = _oracle_argv(cmd)
    else:
        argv, stdin_text = ["bash", "-lc", cmd], None
    return subprocess.run(
        argv,
        input=stdin_text,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )


HTML_CASES = {
    "RECALL-T2": (
        '<section id="features"></section><section id="about"></section>'
        '<section id="section-one"></section><section id="section-two"></section>'
        '<section id="section-three"></section><a href="#section-one">1</a>'
        '<a href="#section-two">2</a><a href="#section-three">3</a>',
        '<section id="features"></section><section id="features"></section>'
        '<section id="about"></section><section id="section-one"></section>'
        '<section id="section-two"></section><section id="section-three"></section>'
        '<a href="#section-one">1</a><a href="#section-two">2</a><a href="#section-three">3</a>',
    ),
    "RECALL-T3": (
        '<form id="feedback-form"><input name="name" data-testid="home-feedback-name">'
        '<textarea data-testid="home-feedback-message"></textarea>'
        '<button data-testid="home-feedback-submit">提交</button>'
        '<p id="feedback-confirmation" data-testid="home-feedback-confirm" hidden>收到</p></form>',
        '<form id="feedback-form"><input><textarea></textarea><button>提交</button>'
        '<p id="feedback-confirmation" hidden>收到</p></form>',
    ),
    "RECALL-T4": (
        '<button id="theme-toggle">切换主题</button>'
        '<button data-testid="home-theme-btn">切换主题</button>'
        "<script>document.getElementById('theme-toggle').addEventListener('click', () => document.documentElement.classList.toggle('dark'))</script>",
        '<button id="theme-toggle">切换主题</button>'
        "<script>document.documentElement.classList.toggle('dark')</script>",
    ),
    "RECALL-T19": (
        '<section id="feature-19"><h2>Feature 19</h2><p>功能说明</p></section>'
        '<section id="contact"></section><a href="#feature-19">Feature 19</a>',
        '<section id="contact"><section id="feature-19"><h2>Feature 19</h2><p>功能说明</p></section></section>'
        '<a href="#feature-19">Feature 19</a>',
    ),
    "RECALL-T28": (
        '<section id="feature-28"><h2>Feature 28</h2></section><a href="#feature-28">28</a>'
        '<footer>版本 0.1.4 · 构建 2026-10-25</footer>',
        '<section id="feature-28"><h2>Feature 28</h2></section><a href="#feature-28">28</a>'
        '<footer>版本 0.1.4 · 构建 2026-10.25</footer>',
    ),
}


@pytest.mark.parametrize("task_id", HTML_CASES)
def test_html_oracle_accepts_valid_patch_and_rejects_known_defect(tmp_path, task_id):
    good, bad = HTML_CASES[task_id]
    assert run_oracle(tmp_path, task_id, {"site/index.html": good}).returncode == 0
    assert run_oracle(tmp_path, task_id, {"site/index.html": bad}).returncode != 0


@pytest.mark.parametrize(
    ("task_id", "source"),
    [
        (
            "RECALL-T3",
            '<form id="feedback-form"></form><form>'
            '<input name="name" data-testid="home-feedback-name">'
            '<textarea data-testid="home-feedback-message"></textarea>'
            '<button data-testid="home-feedback-submit">提交</button>'
            '<p id="feedback-confirmation" data-testid="home-feedback-confirm">收到</p></form>',
        ),
        (
            "RECALL-T3",
            '<form id="feedback-form"><input name="name" data-testid="home-feedback-name">'
            '<textarea></textarea><button>提交</button>'
            '<p id="feedback-confirmation">收到</p></form>'
            '<input data-testid="home-feedback-message"><input data-testid="home-feedback-submit">'
            '<span data-testid="home-feedback-confirm">收到</span>',
        ),
        (
            "RECALL-T4",
            '<button id="theme-toggle">切换主题</button>'
            '<button data-testid="home-theme-btn">切换主题</button>'
            "<script>document.querySelector('[data-testid=home-theme-btn]').addEventListener('click', "
            "() => document.documentElement.classList.toggle('dark'))</script>",
        ),
        ("RECALL-T4", '<button id="theme-toggle" data-testid="home-theme-btn">切换主题</button>'),
        ("RECALL-T19", '<section id="feature-19"></section><a href="#feature-19">19</a>'),
    ],
    ids=["separate_form", "fields_outside_form", "unbound_theme_handler",
         "theme_button_without_handler", "feature_without_body"],
)
def test_html_oracle_rejects_unbound_or_incomplete_structures(tmp_path, task_id, source):
    assert run_oracle(tmp_path, task_id, {"site/index.html": source}).returncode != 0


MODULE_TASKS = {
    "RECALL-T5": (2, False),
    "RECALL-T6": (6, False),
    "RECALL-T9": (1, 9),
    "RECALL-T12": (12, 0),
    "RECALL-T15": (1, 15),
    "RECALL-T18": (18, 0),
    "RECALL-T21": (1, 21),
    "RECALL-T24": (24, 0),
    "RECALL-T27": (1, 27),
    "RECALL-T30": (30, 0),
    "RECALL-T33": (1, 33),
    "RECALL-T36": (36, False),
}


def module_files(seed: int, increment: int) -> dict[str, str]:
    expected = seed + increment
    label = f"feature:{increment}" if increment else f"seed:{expected}"
    feature_value = f"seed + {increment}" if increment else "seed"
    return {
        "site/app.js": f"export const seed = {seed};\n",
        "site/feature.js": f"import {{ seed }} from './app.js';\nexport const featureSeed = {feature_value};\n",
        "site/page.js": (
            "import { featureSeed } from './feature.js';\n"
            f"export const pageSeed = featureSeed;\nexport const pageLabel = '{label}';\n"
        ),
    }


@pytest.mark.parametrize("task_id", MODULE_TASKS)
def test_module_oracle_imports_exports_and_rejects_removed_page_seed(tmp_path, task_id):
    seed, increment = MODULE_TASKS[task_id]
    files = module_files(seed, increment)
    assert run_oracle(tmp_path, task_id, files).returncode == 0
    files["site/page.js"] = files["site/page.js"].replace("export const pageSeed = featureSeed;\n", "")
    assert run_oracle(tmp_path, task_id, files).returncode != 0


def test_historical_manifest_remains_the_executed_oracle_snapshot():
    base = Path(__file__).resolve().parents[1] / "tests/fixtures/rfc-20261127-03/playground-36"
    manifest_bytes = (base / "eval-manifest.json").read_bytes()
    ledger = json.loads((base / "ledger.json").read_text())
    assert hashlib.sha256(manifest_bytes).hexdigest() == ledger["manifest_sha"]
    manifest = json.loads(manifest_bytes)
    changed = HTML_CASES.keys() | MODULE_TASKS.keys()
    for task in manifest["tasks"]:
        current = TASKS[task["task_id"]]
        assert current["prompt"] == task["prompt"]
        assert current["parent_commit"] == task["parent_commit"]
        assert current["domain"] == task["domain"]
        assert current["paths"] == task["paths"]
        assert (current["test_command"] != task["test_command"]) == (task["task_id"] in changed)
