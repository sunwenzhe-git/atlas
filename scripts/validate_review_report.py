#!/usr/bin/env python3
"""独立审查报告对账器 —— `review.json` ⇔ `shared/independent-review.md` §3/§4/§6 形态与「应审 N / 实审 M」。

**病根**（`3509 §B112` 残留清偿 / `§B100` 静默少审同族，2026-10-06）：契约写死了报告形态
（§3 双份留痕 + §4 状态映射写死 + §6 第 8 条应审/实审对账）但**零机器判据**——实测存量 4 份
报告 4 种形态（缺 ok / 缺 unit / 缺 round / 缺对账字段各有一），形态漂移无门。本器 = **单份
报告的落盘门**：实例 ⑤ 经 `scripts/cli_review_convert.py` 产出后再验一道；①②④ 聚合器产物
落盘后同验（报告落盘当轮必跑，`shared/closeout.md` 触发表）。

判据（全部可机器判）：

  1. `review.json` 存在且可解析（**报告不存在 = 未审，不是通过**）；`README.md` 存在（双份留痕，骨架 §2.5）。
  2. §3 必备键齐且类型对：`ok`(bool) / `status` / `root` / `scope` / `unit`(非空) / `round`(int ≥1) / `checks`[] / `other`[]。
  3. 分级闭集：`checks[].level ∈ {Critical, Major, Minor}`；每条 finding 必带非空 `rollback`（骨架 §2.4）。
  4. 状态映射复算（§3 写死 + §6 第 8 条 WARN 下限，cli_review_convert 同规则）：有 Critical ⇒
     FAIL；否则有 Major 或 M≠N（少审或多报）或 budget_exceeded 或 CLI partial/failed ⇒ WARN；否则 PASS；
     且 `ok == (status != "FAIL")`。
  5. 应审/实审对账（§6 第 8 条）：`expected` / `reviewed` **必填**（单审查者实例记 1/1）——
     缺一或缺二 ⇒ FAIL（缺权威输入不得给「通过」）；`reviewed != expected`（少审或多报）或 `budget_exceeded` ⇒ WARN。
  6. CLI coverage 失败面（Batch A）：`cli_status=partial/failed` 或 `failed_files` 非空 ⇒ WARN，
     只抬下限、不降级 Critical；`skipped/unknown` 只记录。

用法：

    python3 .atlas/scripts/validate_review_report.py --dir product/reviews/<日期>-<范围>

退出码：FAIL ⇒ 1；WARN ⇒ 0（与校验器同源：WARN 不置红但报告行可见）。纯标准库。

**盲区（显式）**：**不回扫存量历史报告**（形态契约 2026-10-06 起对新落盘报告生效——存量 4 份
形态各异，回扫 = 永久红 ⇒ 静音门）；`findings/<unit>.r<round>.json` 逐单元文件不在此判
（聚合器职责，§4）；审查结论的**语义对错**（归审查者与校准环）；「该审的对象是否真的审了」
的 N 口径（归各实例的 fan-out 契约）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from _support import review_policy, review_scope_core as scope_core  # noqa: E402
from _support.review_policy import ReportResult as Result  # noqa: E402


def validate_report(d: Path, scope_manifest: Path | None = None) -> Result:
    res = Result()
    rj = d / "review.json"
    if not rj.is_file():
        res.add("review.json 可读", "FAIL", f"{rj} 不存在 —— 报告不存在 = 未审（不是通过）")
        return res
    try:
        data = json.loads(rj.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        res.add("review.json 可读", "FAIL", f"解析失败：{e}")
        return res
    res = review_policy.validate_report_data(d, data)
    if not isinstance(data, dict):
        return res
    schema_version = data.get("schema_version", 1)
    if type(schema_version) is not int:
        return res

    # v4 内容封口（RFC-20261103-01）：
    #   只对「本轮刚转换产出」的报告复算 —— 调用方给 --scope-manifest 才验；
    #   存量/旧轮报告不带该参数 ⇒ WARN（不追溯判红，r2 修完 r1 报告不该被追着红）。
    if schema_version >= 4:
        reported = data.get("review_scope")
        reported_sha = reported.get("sha256") if isinstance(reported, dict) else None
        if scope_manifest is None:
            res.add("评审范围内容封口（v4）", "WARN",
                    "未提供 --scope-manifest：scope 未复算（只对本轮新产出报告复算）")
        else:
            try:
                root_for_manifest = Path(str(data.get("root") or "."))
                manifest = scope_core.load_manifest(scope_manifest, root=root_for_manifest)
                ok, current, diffs = scope_core.verify_manifest(root_for_manifest, manifest)
                if reported_sha != manifest.get("scope_sha256"):
                    res.add("评审范围内容封口（v4）", "FAIL",
                            "`review_scope.sha256` 与 manifest 不一致")
                elif isinstance(reported, dict) and reported.get("schema_version", 1) != manifest.get("schema_version", 1):
                    res.add("评审范围内容封口（v4）", "FAIL",
                            "`review_scope.schema_version` 与 manifest 不一致")
                elif isinstance(reported, dict) and manifest.get("schema_version") == 2 and (
                        reported.get("trees") != manifest.get("trees")
                        or reported.get("files") != manifest.get("files")
                        or reported.get("hash_source") != manifest.get("hash_source")):
                    res.add("评审范围内容封口（v4）", "FAIL",
                            "`review_scope.trees/files/hash_source` 与 manifest 不一致")
                elif not ok:
                    res.add("评审范围内容封口（v4）", "FAIL",
                            "实审文件内容已变化：" + "；".join(diffs[:5]))
                else:
                    res.add("评审范围内容封口（v4）", "PASS",
                            f"{len(current['files'])} 个实审文件内容与 manifest 一致")
            except scope_core.ScopeError as exc:
                res.add("评审范围内容封口（v4）", "FAIL", str(exc))
    elif scope_manifest is not None:
        res.add("评审范围内容封口（v4）", "WARN",
                "报告 schema < 4，忽略 --scope-manifest")
    elif data.get("review_scope") is not None:
        res.add("评审范围内容封口（v4）", "PASS",
                "旧版本报告带 review_scope（不参与旧版判据）")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", required=True, help="审查报告目录（含 review.json / README.md）")
    ap.add_argument("--scope-manifest", help="仅对本轮新产出报告复算：review_scope.py manifest 产物")
    args = ap.parse_args()
    d = Path(args.dir)
    if not d.is_dir():
        print(f"ERROR: 报告目录不存在：{d}", file=sys.stderr)
        return 2
    res = validate_report(d, Path(args.scope_manifest) if args.scope_manifest else None)
    print(f"validate_review_report @ {d}")
    for c in res.checks:
        line = f"  [{c['level']:<4}] {c['check']}"
        if c["detail"] and c["level"] != "PASS":
            line += f" —— {c['detail']}"
        print(line)
    print(res.status)
    return 1 if res.status == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
