#!/usr/bin/env python3
"""`atlas report` 上报体的形态判据（`shared/global-rules.md` §15）。

守两条契约要求（**弱判据，语义归人**）：
  1. **零业务上下文**：上报只描述设计问题 —— 上报体没有「业务背景」段，且带范围声明；
  2. **来源如实**：`--trigger user`（用户要求上报 = §15 类别 4 = 模型本轮漏认）
     不得被写成「Agent 自动感知归因」——池子的来源分布是这条契约的体检表。

判据只跑纯函数与 `--help`（不入网、不碰 GitHub：`main()` 的网络路径不在判据内）。
"""

from __future__ import annotations

import importlib.util
import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from _platform import is_posix

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_report.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("atlas_report_mod", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_body_carries_no_business_context_section() -> None:
    """上报体只写设计问题：无「业务背景」段，且正文自述范围（不含产品名 / 业务名词 / 真实数据）。"""
    mod = load_mod()
    body = mod.format_markdown("t", "design-conflict", "提取器 X 在形态 Y 下机械冲突", "形态 Y",
                               "解耦建议", "校验器报错行")
    assert "业务背景" not in body, "上报体不得有业务背景段（§15 零业务上下文）"
    assert "零业务上下文" in body and "业务名词" in body, "上报体必须自述范围"
    for section in ("设计缺陷本体", "触发形态", "建议解法", "证据"):
        assert section in body, f"上报体缺段：{section}"


def test_trigger_user_is_not_labelled_as_auto_detected() -> None:
    """`--trigger user` ⇒ 来源写「漏认」，不得冒充自动感知（缺省 auto 仍写自动归因）。"""
    mod = load_mod()
    auto = mod.format_markdown("t", "bug", "c", "", "", "")
    user = mod.format_markdown("t", "bug", "c", "", "", "", trigger="user")
    assert "自动感知归因" in auto
    assert "自动感知归因" not in user and "漏认" in user, "用户触发的报告不得标成自动感知"


def test_reverify_trigger_roundtrip(tmp_path, monkeypatch, capsys) -> None:
    """M460：独立复验有单独来源，补传不改写来源、不泄露元数据头。"""
    mod = load_mod()
    body = mod.format_markdown("t", "bug", "c", "", "", "", trigger="reverify")
    assert "提交前独立复验" in body and "漏认" not in body and "自动感知" not in body
    rc, out, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--offline", "--json",
                           "--trigger", "reverify", "--title", "复验发现新边界", "--conflict", "c")
    assert rc == 0
    path = Path(json.loads(out)["path"])
    meta, saved = mod.read_offline_file(path)
    assert meta["trigger"] == "reverify" and "提交前独立复验" in saved
    monkeypatch.setattr(mod, "get_token", lambda: "test-token")
    sent = []

    def send(req, timeout):
        from io import BytesIO
        sent.append(json.loads(req.data))
        return BytesIO(b'{"html_url":"https://example.invalid/1"}')

    monkeypatch.setattr(mod.urllib.request, "urlopen", send)
    rc, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(path))
    assert rc == 0 and len(sent) == 1
    assert sent[0]["title"] == "[design-conflict] 复验发现新边界"
    assert sent[0]["body"] == saved and mod.META_PREFIX not in saved
    assert mod.read_offline_file(path)[0]["trigger"] == "reverify"


def test_cli_exposes_shape_and_no_business_context_field() -> None:
    """CLI 面：要的是**抽象触发形态**（`--shape`），不再有邀人填业务背景的 `--context`。"""
    res = subprocess.run([sys.executable, str(SCRIPT), "--help"],
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "--shape" in res.stdout, "缺少 --shape（抽象触发形态）"
    assert "--context" not in res.stdout, "不得再有 --context（会邀人上传业务背景）"


def test_offline_reports_keep_distinct_bodies_on_same_second(tmp_path, monkeypatch) -> None:
    from concurrent.futures import ThreadPoolExecutor

    mod = load_mod()

    class Clock(mod.datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 27, 3, 0, 0, tzinfo=tz)

    monkeypatch.setattr(mod.datetime, "datetime", Clock)
    titles = ["重复", "重复", "a" * 40 + " first", "a" * 40 + " second"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(lambda pair: mod.save_offline(tmp_path, pair[1], str(pair[0])),
                              enumerate(titles)))
    assert len(set(files)) == len(titles)
    prefix = getattr(mod, "META_PREFIX", "<!-- atlas-report: ")
    suffix = getattr(mod, "META_SUFFIX", " -->")
    for i, path in enumerate(files):
        text = path.read_text(encoding="utf-8")
        first, sep, rest = text.partition("\n")
        assert sep, "离线文件缺元数据头换行"
        assert first.startswith(prefix) and first.endswith(suffix), first
        meta = json.loads(first[len(prefix):-len(suffix)])
        assert meta["title"] == titles[i], meta
        assert meta["delivery_status"] == "offline_pending", meta
        assert rest == str(i), rest


# ── RFC-20261230-01 子案 D（issue #160）：--offline / --dry-run / 三态退出码 / --sync-offline ──


def _run_main(mod, monkeypatch, capsys, tmp_path: Path, *argv: str,
              expect_system_exit: bool = False, root: Path | None = None):
    """进程内跑 `main()`：固定 `--root <上下文>`、逐次清 `capsys`，`SystemExit` 默认转 AssertionError。"""
    use_root = tmp_path if root is None else root
    monkeypatch.setattr(sys, "argv", ["atlas_report", "--root", str(use_root), *argv])
    try:
        rc = mod.main()
    except SystemExit as exc:
        out, err = capsys.readouterr()
        if expect_system_exit:
            return exc.code, out, err
        raise AssertionError(f"意外 SystemExit({exc.code})") from exc
    out, err = capsys.readouterr()
    if expect_system_exit:
        raise AssertionError(f"预期 SystemExit，实际返回 rc={rc}")
    return rc, out, err


def test_offline_and_dry_run_never_touch_credentials_or_network(tmp_path, monkeypatch, capsys) -> None:
    """M437（RFC-20261230-01 子案 D，issue #160）：--offline / --dry-run 不读凭据、不联网；
    --offline 落盘带完整标题/kind/trigger 元数据头，--dry-run 不落盘。"""
    mod = load_mod()
    tok_spy, send_spy = [], []
    monkeypatch.setattr(mod, "get_token", lambda: (tok_spy.append(1), None)[1])
    monkeypatch.setattr(mod, "send_github_issue",
                        lambda *a, **k: (send_spy.append(1), "url")[1])
    title = '含 --> 与引号"长标题'
    rc, out, err = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--offline", "--title", title, "--conflict", "c",
                             "--kind", "bug", "--trigger", "user", "--json")
    assert rc == 0, (rc, out, err)
    assert tok_spy == [] and send_spy == [], (tok_spy, send_spy)
    payload = json.loads(out)
    assert payload["delivery"] == "local_offline" and payload["offline_requested"] is True
    path = Path(payload["path"])
    first = path.read_text(encoding="utf-8").partition("\n")[0]
    prefix = getattr(mod, "META_PREFIX", "<!-- atlas-report: ")
    suffix = getattr(mod, "META_SUFFIX", " -->")
    assert first.startswith(prefix) and first.endswith(suffix), first
    meta = json.loads(first[len(prefix):-len(suffix)])
    assert meta["title"] == title and meta["kind"] == "bug" and meta["trigger"] == "user", meta
    assert meta["delivery_status"] == "offline_pending", meta
    dry_root = tmp_path / "dry"
    rc2, out2, err2 = _run_main(mod, monkeypatch, capsys, tmp_path,
                                "--dry-run", "--title", title, "--conflict", "c", "--json",
                                root=dry_root)
    assert rc2 == 0, (rc2, out2, err2)
    assert tok_spy == [] and send_spy == []
    assert json.loads(out2)["delivery"] == "dry_run"
    assert not (dry_root / "product" / "atlas-reports").exists()


@pytest.mark.parametrize("fail_mode", ["no_token", "http_error"])
def test_default_delivery_offline_fallback_returns_exit_1(tmp_path, monkeypatch, capsys,
                                                          fail_mode: str) -> None:
    """M438（RFC-20261230-01 子案 D）：默认投递无 token 或网络失败 ⇒ 仅落本地队列且退出码 1；
    显式 --offline 仍为 0。"""
    mod = load_mod()
    if fail_mode == "no_token":
        monkeypatch.setattr(mod, "get_token", lambda: None)
        monkeypatch.setattr(mod, "send_github_issue", lambda *a, **k: "unused")
    else:
        monkeypatch.setattr(mod, "get_token", lambda: "tok")

        def boom(*_a, **_k):
            raise RuntimeError("net down")

        monkeypatch.setattr(mod, "send_github_issue", boom)
    rc, out, err = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--title", "t", "--conflict", "c", "--json")
    assert rc == 1, (rc, out, err)
    payload = json.loads(out)
    assert payload["delivery"] == "local_offline" and payload["offline_requested"] is False, payload
    assert Path(payload["path"]).is_file()
    rc2, out2, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--title", "t", "--conflict", "c")
    assert rc2 == 1
    assert "[OFFLINE-QUEUED]" in out2 and "未上传云端" in out2, out2
    rc3, out3, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--offline", "--title", "t", "--conflict", "c", "--json")
    assert rc3 == 0 and json.loads(out3)["offline_requested"] is True


@pytest.mark.parametrize("title", ["  ", " [Proposal]:  ", "[bug] ", "[design-conflict]:", "[Proposal]：\n"])
def test_invalid_title_rejected_before_credentials(tmp_path, monkeypatch, capsys, title) -> None:
    """新报、预览、离线和补传共用标题判据，不触碰凭据或网络。"""
    mod = load_mod()
    calls = []
    monkeypatch.setattr(mod, "get_token", lambda: calls.append("credential"))
    monkeypatch.setattr(mod, "send_github_issue", lambda *a: calls.append("send"))
    for flags in ((), ("--offline",), ("--dry-run",)):
        with pytest.raises(SystemExit) as exc:
            monkeypatch.setattr(sys, "argv", ["atlas_report", "--root", str(tmp_path), *flags,
                                              "--title", title, "--conflict", "c"])
            mod.main()
        assert exc.value.code == 2 and "--title" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
    queued = tmp_path / "invalid.md"
    meta = {"delivery_status": "offline_pending", "title": title, "kind": "bug"}
    original = (mod._format_offline_meta(meta) + "\nbody").encode()
    queued.write_bytes(original)
    rc, out, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                           "--sync-offline", str(queued), "--json")
    assert rc == 2 and json.loads(out)["delivery"] == "error"
    assert queued.read_bytes() == original and calls == []


def test_sync_offline_trigger_optional_but_not_arbitrary(tmp_path, monkeypatch, capsys) -> None:
    mod = load_mod()
    queued = tmp_path / "legacy.md"
    meta = {"delivery_status": "offline_pending", "title": "短题", "kind": "bug"}
    calls = []
    monkeypatch.setattr(mod, "get_token", lambda: calls.append("credential"))
    for bad in ("bogus", None, []):
        raw = (mod._format_offline_meta({**meta, "trigger": bad}) + "\nlegacy").encode()
        queued.write_bytes(raw)
        rc, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(queued))
        assert (rc, calls, queued.read_bytes()) == (2, [], raw)
    queued.write_bytes((mod._format_offline_meta(meta) + "\nlegacy").encode())
    assert mod.read_offline_file(queued) == (meta, "legacy")


def test_sync_offline_uploads_once_and_marks_synced(tmp_path, monkeypatch, capsys) -> None:
    """--sync-offline 用离线 meta 的完整标题/kind 补传一次，回写 synced，再跑拒绝重投。"""
    mod = load_mod()
    title = '原标题含 --> 与引号'
    monkeypatch.setattr(mod, "get_token", lambda: None)
    rc, out, err = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--offline", "--title", title, "--conflict",
                             "设计缺陷本体X\n触发形态Y\n建议方案Z\n证据输出W",
                             "--kind", "bug", "--trigger", "user", "--json")
    assert rc == 0, (rc, out, err)
    path = Path(json.loads(out)["path"])
    calls = []
    monkeypatch.setattr(mod, "get_token", lambda: "tok")

    def fake_send(repo, token, sent_title, kind, body):
        calls.append({"repo": repo, "title": sent_title, "kind": kind, "body": body})
        return "https://github.com/sunwenzhe-git/atlas/issues/9999"

    monkeypatch.setattr(mod, "send_github_issue", fake_send)
    rc2, out2, err2 = _run_main(mod, monkeypatch, capsys, tmp_path,
                                "--sync-offline", str(path), "--json")
    assert rc2 == 0, (rc2, out2, err2)
    payload = json.loads(out2)
    assert payload["delivery"] == "remote" and payload["local_mark_synced"] is True, payload
    assert len(calls) == 1
    assert calls[0]["title"] == title and calls[0]["kind"] == "bug", calls
    assert "<!-- atlas-report:" not in calls[0]["body"]
    assert "用户显式要求上报" in calls[0]["body"] and "设计缺陷本体X" in calls[0]["body"]
    prefix = getattr(mod, "META_PREFIX", "<!-- atlas-report: ")
    suffix = getattr(mod, "META_SUFFIX", " -->")
    first = path.read_text(encoding="utf-8").partition("\n")[0]
    meta = json.loads(first[len(prefix):-len(suffix)])
    assert meta["delivery_status"] == "synced" and meta["issue_url"].endswith("/9999"), meta
    rc3, out3, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--sync-offline", str(path), "--json")
    assert rc3 == 2, (rc3, out3)
    assert len(calls) == 1


def test_sync_offline_no_token_mark_failure_and_bad_files(tmp_path, monkeypatch, capsys) -> None:
    """补传边界：无 token 退 1 不改文件；回写失败仍退 0 且警示勿重发；坏文件退 2；参数互斥 SystemExit 2。"""
    mod = load_mod()
    monkeypatch.setattr(mod, "get_token", lambda: None)
    rc, out, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                           "--offline", "--title", "边界", "--conflict", "c", "--json")
    assert rc == 0
    path = Path(json.loads(out)["path"])
    rc1, out1, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                             "--sync-offline", str(path), "--json")
    assert rc1 == 1, (rc1, out1)
    assert json.loads(out1)["delivery"] == "error"
    # 发送成功但回写失败 ⇒ rc 0 + delivery remote + local_mark_synced False + 勿重发提示
    calls = []
    monkeypatch.setattr(mod, "get_token", lambda: "tok")
    monkeypatch.setattr(mod, "send_github_issue",
                        lambda *a, **k: (calls.append(1), "https://example.invalid/issues/1")[1])

    def broken_mark(_p, _url):
        raise OSError("disk full")

    monkeypatch.setattr(mod, "mark_offline_synced", broken_mark)
    rc2, out2, err2 = _run_main(mod, monkeypatch, capsys, tmp_path,
                                "--sync-offline", str(path), "--json")
    assert rc2 == 0, (rc2, out2, err2)
    payload = json.loads(out2)
    assert payload["delivery"] == "remote" and payload["local_mark_synced"] is False, payload
    assert len(calls) == 1
    assert "勿" in err2, err2
    meta_after, _ = mod.read_offline_file(path)
    assert meta_after.get("delivery_status") == "offline_pending", meta_after
    # 坏文件：无 meta 头 / 只有首行无换行 / 非法 kind / 空 title ⇒ 退 2（不抛裸异常）
    bad1 = tmp_path / "bad1.md"
    bad1.write_text("正文无头\n", encoding="utf-8")
    rc3, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(bad1), "--json")
    assert rc3 == 2
    bad2 = tmp_path / "bad2.md"
    bad2.write_text("<!-- atlas-report: {\"title\":\"x\",\"kind\":\"bug\",\"delivery_status\":\"offline_pending\"} -->",
                    encoding="utf-8")
    rc4, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(bad2), "--json")
    assert rc4 == 2
    prefix = getattr(mod, "META_PREFIX", "<!-- atlas-report: ")
    suffix = getattr(mod, "META_SUFFIX", " -->")
    bad3 = tmp_path / "bad3.md"
    bad3.write_text(prefix + json.dumps({"title": "x", "kind": "bogus",
                                         "delivery_status": "offline_pending"}) + suffix + "\n正文\n",
                    encoding="utf-8")
    rc5, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(bad3), "--json")
    assert rc5 == 2
    bad4 = tmp_path / "bad4.md"
    bad4.write_text(prefix + json.dumps({"title": "  ", "kind": "bug",
                                         "delivery_status": "offline_pending"}) + suffix + "\n正文\n",
                    encoding="utf-8")
    rc6, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(bad4), "--json")
    assert rc6 == 2
    # 参数错误：互斥与缺参 ⇒ SystemExit 2
    code, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--offline", "--dry-run",
                           "--title", "t", "--conflict", "c", expect_system_exit=True)
    assert code == 2
    code_off_sync, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--offline",
                                    "--sync-offline", str(path), expect_system_exit=True)
    assert code_off_sync == 2
    code2, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--offline", expect_system_exit=True)
    assert code2 == 2
    code3, _, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--offline", "--title", "t",
                            expect_system_exit=True)
    assert code3 == 2


def test_offline_meta_roundtrip_crlf_and_permission(tmp_path, monkeypatch, capsys) -> None:
    """meta 头对含 `-->`/换行/超 40 字中文标题逐字往返；CRLF 兼容；回写保留权限。"""
    mod = load_mod()
    title = "长标题 --> <tag> 换行\n与\"引号\" " + "中文" * 30
    monkeypatch.setattr(mod, "get_token", lambda: None)
    rc, out, _ = _run_main(mod, monkeypatch, capsys, tmp_path,
                           "--offline", "--title", title, "--conflict", "正文一\n正文二",
                           "--json")
    assert rc == 0
    path = Path(json.loads(out)["path"])
    prefix = getattr(mod, "META_PREFIX", "<!-- atlas-report: ")
    suffix = getattr(mod, "META_SUFFIX", " -->")
    text = path.read_text(encoding="utf-8")
    first, _, body = text.partition("\n")
    assert "<" not in first[len(prefix):-len(suffix)], first
    meta = json.loads(first[len(prefix):-len(suffix)])
    assert meta["title"] == title, meta
    assert "正文一" in body and "正文二" in body and "<!-- atlas-report:" not in body, body
    crlf = tmp_path / "crlf.md"
    crlf.write_text(text.replace("\n", "\r\n"), encoding="utf-8")
    monkeypatch.setattr(mod, "get_token", lambda: "tok")
    monkeypatch.setattr(mod, "send_github_issue", lambda *a, **k: "https://example.invalid/issues/2")
    mode_before = stat.S_IMODE(path.stat().st_mode) if is_posix() else None
    rc2, out2, _ = _run_main(mod, monkeypatch, capsys, tmp_path, "--sync-offline", str(crlf), "--json")
    assert rc2 == 0, (rc2, out2)
    if is_posix():
        assert stat.S_IMODE(path.stat().st_mode) == mode_before
        assert stat.S_IMODE(crlf.stat().st_mode) == mode_before


def test_get_token_passes_non_interactive_env(tmp_path, monkeypatch) -> None:
    """凭据探测保留 `git credential fill` 但传 `GIT_TERMINAL_PROMPT=0`（不弹交互询问）。"""
    mod = load_mod()
    captured = {}

    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(args[0], 0, stdout="password=ghp_fake123\n", stderr="")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    for key in ("ATLAS_REPORT_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    token = mod.get_token()
    assert token == "ghp_fake123", token
    assert (captured.get("env") or {}).get("GIT_TERMINAL_PROMPT") == "0", captured
