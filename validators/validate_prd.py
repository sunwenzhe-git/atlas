#!/usr/bin/env python3
"""兼容入口：旧名 `validate_prd` → 现行 `validate_facts`。

产品事实改名（#103）后校验器正本更名；旧装配副本 / 既有调用面仍可能按旧路径加载。
本文件只做转发，不含第二套判据；新代码一律使用 `validate_facts.py`。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_impl():
    path = Path(__file__).with_name("validate_facts.py")
    spec = importlib.util.spec_from_file_location("_atlas_validate_facts_compat", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_MOD = _load_impl()
for _name, _value in vars(_MOD).items():
    if not _name.startswith("__"):
        globals()[_name] = _value


if __name__ == "__main__":
    sys.exit(_MOD.main())
