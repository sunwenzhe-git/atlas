#!/usr/bin/env python3
"""atlas 共享内核 —— 用例分块（`atlas-case` 块体）单源解析器。

**为什么存在**（2026-10-12 单源批，ATLAS-UPSTREAM #198）：本函数原在
`scripts/gen_e2e_scripts.py` 与 `validators/validate_e2e_index.py` 两处**逐字节相同**地
各存一份（生成器 + 索引校验器），是「无共享通道 ⇒ 就地复制」结构的第一现场。
本模块把口径收敛为唯一实现；两消费者经 `_support.siblings.load_module("case_block")` 取用。

- 语义 = 原两处实现逐字节等价（键空间 / 「- 」行归集 / 标量键）。
- `落点`（2026-10-16，issue #20）：应然 id 承载元素的**声明式落点**（`<tid> <相对项目根的路径>`），
  由 `validators/validate_testids.py` 的「应然落点」门校验（文件存在 + 文件内可解析到该 id）。
- `会话`（2026-10-16，issue #13）：**宿主注入型会话前提**（`<键>=<值>`），由生成器在首屏导航前
  经 `addInitScript` 写进 `sessionStorage`（契约 `rings/e2e/reference.md` §5.5）。
- `守卫`（2026-10-16，issue #23）**是标量键，**不**入本元组**（同 `id` / `intent` / `auth` 的形态）：
  值 = 元素齐全守卫导航用的具体路径（可选）；缺省 = 页面表 `路由` 列。带参页面用
  （`路由` 列按 §3.1 只有业务段，不可直接导航），见 `rings/e2e/reference.md` §5.5。
  **入本元组 = 被当成数组**（本元组内每个键都初始化为 list）——实隔时踩过：
  `case.get("守卫").strip()` 报 `'list' object has no attribute 'strip'`。
- **行内注释口径（2026-10-16，issue #R1）**：**标量键**的值经 `strip_inline_comment` 剥掉行内
  `#` 注释（取用 `_support/stack_profile.py` 的**同一函数对象**，经包内 bootstrap；不得复制
  第二份等价实现）；**列表项逐字节不变**（`d[key].append(s[2:].strip())`）。
  **为什么两支持不同口径**（下一轮别把这里当「口径分裂」再改回去）：
  ① **标量键**的值被下游当作**代码字面量**发射（`scripts/gen_e2e_scripts.py` 的 `guard_url`
  → `page.goto('<值>')`）——注释会成为可执行代码的一部分；② **列表项**有下游剥注释通道
  （`scripts/gen_e2e_scripts.py` 的 `parse_line` → `line.partition("#")`，docstring 明写
  「机器只看 `#` 之前」），且列表项的 `#` 是**给人读的 note**，必须先原样交给该通道（例如
  `expected:` 里 `#` 后的 `initial:` 理由说明）。**标量剥、列表项不剥**是刻意设计。
- 纯标准库（契约 `rings/e2e/reference.md` §8.3）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# 随包内核引导（`_support/`，2026-10-16，issue #R1）：本模块**在包内**取用
# `_support/stack_profile.strip_inline_comment`。只**引用函数对象**，不新增定义——
# `tests/test_shared_kernel.py::test_definitions_are_single_sourced` 按 `def <name>(` 计数，
# 任何第二处定义（含等价实现）都会红。
if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _support.siblings import load_module  # noqa: E402

strip_inline_comment = load_module("stack_profile").strip_inline_comment

# 键空间 = `rings/e2e/reference.md` §5.5 用例块字段（消费方按需读取）。
# `参数`（2026-10-18，`DESIGN.md` D109）：宿主注入型 URL 参数的**键清单**（值内联在 step 的
# `goto` 查询串里）——不在键空间内的键会被按**标量**入表（`key = None`），其后 `- 项` 行跟丢。
# `hash参数`（2026-10-22，HashRouter 场景）：`#` 之后 hash 查询串的**键清单**（值同样内联在
# `goto` 的 hash 查询里）——与 `参数:` 分载体，值来自 `window.location.hash` 的查询段。
# `覆盖维度`（2026-10-21，`DESIGN.md` D130）：前端适配版 C01-C14 场景维度列表。
# `成员依赖`（RFC-20261108-02 二期字段，按一期改动面先落）：父仓跨仓用例依赖的成员名列表；
# **必填（允许空列表）**。空列表规范写法是 `成员依赖:`（冒号后留空）；手写的字面量 `[]`
# 也在解析侧归一为空列表——`parse_block` 对块键是 `append`，不归一会得到 `["[]"]`。
_BLOCK_KEYS = ("pages", "precondition", "seed", "mock", "step", "expected", "testid", "落点", "会话", "参数", "hash参数", "覆盖维度", "成员依赖")

# 纯接口用例（契约 `rings/e2e/reference.md` §5.5，2026-12-16 issue #100 / `DESIGN.md` D226）：整条用例
# 不触达页面元素 —— step 侧只允许无元素参数的动作动词，expected 侧只允许主动接口断言。该形态的
# `testid:` 应然清单允许显式为空；索引校验器「分片块字段齐」与生成器的页面就绪锚点共用本判据。
NO_ELEMENT_STEP_VERBS = ("goto", "refresh", "send")
NO_ELEMENT_ASSERT_VERBS = ("api",)
# 行首前缀文法与 `gen_e2e_scripts.split_prefix` 同口径（两刀同序：先步骤锚 `after:<N>`（后须留
# 空白）、再豁免前缀 `initial:` / `unchanged:`）—— 顺序与单刀都对齐，叠写形态的动词词位不漂。
_AFTER_HEAD_RE = re.compile(r"^after:\d+\s+(?=\S)")
_KIND_HEAD_RE = re.compile(r"^(?:initial|unchanged):\s*")


def parse_block(body: str, extra_keys: tuple[str, ...] = ()) -> dict:
    """解析 `atlas-case` 块体 → dict（键见 `_BLOCK_KEYS`；`extra_keys` 供人工块复用同一行式解析）。

    语义（与原两处实现逐字一致；**唯一例外** = 键空间外的标量键剥行内注释，见模块 docstring）：
    `- ` 开头的行归当前键；`<key>:` 开新键（键在键空间内）；`key: value` 带值形态追加一条；
    键空间外的 `key: value` 以标量入表（**标量值剥行内 `#` 注释**）。
    """
    d: dict = {k: [] for k in _BLOCK_KEYS + tuple(extra_keys)}
    key = None
    # BOM / 混合换行（Windows CRLF）不影响块体解析：BOM 只可能出现在块体首字符，
    # `splitlines()` 已同时吃 LF / CRLF / CR；行内 `\r` 由 `strip()` 收口。
    body = body.lstrip("\ufeff")
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("- ") and key:
            d[key].append(s[2:].strip())
            continue
        if ":" in s:
            k, v = s.split(":", 1)
            k, v = k.strip(), v.strip()
            if k in d:
                key = k
                if v:
                    d[k].append(v)
            else:
                # 标量键：行内 `#` 注释剥掉（同一函数对象，见模块 docstring 的「为什么两支持不同口径」）。
                d[k] = strip_inline_comment(v)
                key = None
    # `成员依赖` 空列表归一：`成员依赖:`（无值）与手写 `成员依赖: []` 都表示空列表。
    d["成员依赖"] = [v for v in d.get("成员依赖") or [] if v != "[]"]
    # `testid` 空值写法归一（2026-12-16，issue #100 / `DESIGN.md` D226）：`testid:`（无值）、手写
    # `testid: []` / `testid: ""`、行内只有注释的 `testid: # 说明` 都是「评估过为无」的空清单 ——
    # 不归一会得到 `["[]"]` / `['""']` / `["# 说明"]` 这类**真值假项**：既骗过「分片块字段齐」的
    # 非空判据，又让生成器去等一个不存在的 id（恒不命中 ⇒ 等待上限处超时）。只丢「剥注释后为空 /
    # 空值字面量」的占位项，列表项的**行内说明**照旧保留（`- home-cta-btn   # 说明` 不动）。
    d["testid"] = [v for v in d.get("testid") or []
                   if strip_inline_comment(v).strip() not in ("", "[]", '""')]
    return d


def block_keys(body: str) -> set[str]:
    """块体里**显式出现**的键集合（用于区分「未写」与「写了空列表」）。

    `parse_block` 会把键空间内所有键初始化为列表，单看返回值无法判断 `成员依赖:` 是否真的
    写在块里；父仓「`成员依赖` 必填（允许空列表）」的门需要这个存在性信号。
    """
    keys: set[str] = set()
    for line in body.lstrip("\ufeff").splitlines():
        s = line.strip()
        if not s or s.startswith("- ") or ":" not in s:
            continue
        keys.add(s.split(":", 1)[0].strip())
    return keys


def line_verb(line: str) -> str:
    """列表项的动词词位：先剥行内 `#` 说明（同一函数对象），再按生成器同序剥行首前缀，取首个 token。"""
    code = strip_inline_comment(line).strip()
    code = _AFTER_HEAD_RE.sub("", code, count=1)
    code = _KIND_HEAD_RE.sub("", code, count=1)
    return code.split(None, 1)[0] if code else ""


# 外部执行用例绑定引用与页面表路由前缀（RFC-20261216-02）：
#   页面表路由：`external:<target>`（<target> 须匹配 ^[a-z0-9-]+$）；
#   用例块标量：`exec_ref`（非空且无空白字符；标量已由 strip_inline_comment 剥行尾注释）。
EXTERNAL_ROUTE_PREFIX = "external:"
EXTERNAL_TARGET_NAME_RE = re.compile(r"^[a-z0-9-]+$")
EXEC_REF_RE = re.compile(r"^\S+$")


def parse_external_route(route: str) -> str | None:
    """若 `route` 为 `external:<target>` 形态，返回 target 名（非法目标名返回空串）；否则返回 None。"""
    s = str(route or "").strip()
    if not s.startswith(EXTERNAL_ROUTE_PREFIX):
        return None
    target = s[len(EXTERNAL_ROUTE_PREFIX):].strip()
    return target if EXTERNAL_TARGET_NAME_RE.fullmatch(target) else ""


def is_valid_exec_ref(value: object) -> bool:
    """`exec_ref` 标量合法性：非空字符串且不含空白字符。"""
    if not isinstance(value, str):
        return False
    return bool(EXEC_REF_RE.fullmatch(value.strip()))


def is_pure_api_block(d: dict) -> bool:
    """该用例块是否为纯接口用例：`expected` 至少一条且全为 `api`；`step` 非空且全为无元素参数的动作。"""
    steps = [line_verb(s) for s in (d.get("step") or [])]
    asserts = [v for v in (line_verb(e) for e in (d.get("expected") or [])) if v]
    return (bool(steps) and all(v in NO_ELEMENT_STEP_VERBS for v in steps)
            and bool(asserts) and all(v in NO_ELEMENT_ASSERT_VERBS for v in asserts))
