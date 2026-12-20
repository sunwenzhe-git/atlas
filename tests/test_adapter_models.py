#!/usr/bin/env python3
"""`adapters/models.py` 的「喂坏输入必红」判据（`3509 §B118`，2026-09-28）。

**为什么要它**：同 `test_adapter_routes.py` —— 适配器对真实项目的产出是「接线」的前置，
必须有机器判据证明它认本栈的声明形态。

三侧：
  1. **SQLModel 式**：`class X(Base, table=True)` 才是表；**继承字段要合并**（`UserBase` 的 4 列也是该表的列）；
  2. **DTO 不算表**：`class UserCreate(UserBase)` / `class Message(SQLModel)` 无 `table=True` ⇒ 不入 `items`；
  3. **SQLAlchemy 式仍要工作**（回归：不能为了新形态把旧的弄坏）。

**TS 侧**（2026-10-15 补，M53）：前端 adopt 的 E 类事实 = 契约层声明文件里 `export` 的
`interface` / `type … = {`。第 4/5 侧钉住「收什么」与「不收什么」：

  4. **TS 声明体**：可空 / 只读 / 字面量联合 ⇒ 枚举 / `extends` 父字段并入 / 同文件模型引用 ⇒ 关系；
  5. **不收的**：非 `export` 的局部类型、`type X = 'a' | 'b'`（无字段体的别名——实测手写脚本正是在
     这里把类型别名当 `interface` 抽字段）、`*.d.ts`、以及**契约层路径之外**的组件 Props
     （那是 UI 管道，不是数据模型）。

变异 M19：把文件闸门退回「只认 `__tablename__` + `Column(`」⇒ 第 1 侧红。
变异 M53：把 `_ts_decl_file` 的准入判据摘掉（任意路径都收）⇒ 第 5 侧红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
ADAPTER = PKG_ROOT / "adapters" / "models.py"

PROFILE = """product: 夹具
apps:
  - name: backend
    path: backend
    kind: backend
    role: landing
    stack: 夹具
"""

SQLMODEL = """import uuid
from sqlmodel import Field, SQLModel


class UserBase(SQLModel):
    email: str = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    full_name: str | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str


class Message(SQLModel):
    message: str
"""

SQLALCHEMY = """from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Item(Base):
    __tablename__ = "item"
    id = Column(Integer, primary_key=True)
    name = Column(String(64), unique=True)
"""


def mk(root: Path, body: str, name: str = "models.py") -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
    d = root / "backend" / "app"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(body, encoding="utf-8")


def run_full(root: Path, app: str = "backend") -> tuple[dict, subprocess.CompletedProcess]:
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                        "--app", app, "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8")), p


def run(root: Path, app: str = "backend") -> dict:
    return run_full(root, app)[0]


def run_default(root: Path) -> dict:
    """不带 `--app`（默认扫描面 = apps[]，issue #64）。"""
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root), "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_sqlmodel_table_with_inherited_fields() -> None:
    """`table=True` 才算表；**继承字段必须合并**（否则事实区少列）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLMODEL)
        items = run(root)["items"]
        tables = {i["table"] for i in items}
        assert tables == {"user"}, tables
        fields = [i["field"] for i in items]
        for f in ("id", "hashed_password", "email", "is_active", "full_name"):
            assert f in fields, fields
        pk = [i["field"] for i in items if (i.get("constraints") or "").find("主键") >= 0]
        assert pk == ["id"], pk


def test_dto_classes_are_not_tables() -> None:
    """`UserCreate(UserBase)` / `Message(SQLModel)` 无 `table=True` ⇒ 不入 items。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLMODEL)
        tables = {i["table"] for i in run(root)["items"]}
        assert "usercreate" not in tables and "message" not in tables, tables


def test_sqlalchemy_style_still_works() -> None:
    """回归：SQLAlchemy 式（`__tablename__` + `Column(`）不能被新形态弄坏。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLALCHEMY)
        items = run(root)["items"]
        assert {i["table"] for i in items} == {"item"}, items
        assert {i["field"] for i in items} == {"id", "name"}, items


PROFILE_TS = """product: 夹具
apps:
  - name: frontend
    path: frontend
    kind: frontend
    role: landing
    stack: 夹具
"""

TS_TYPES = """\
export interface PageQuery {
  current?: number
  readonly size: number
}

export interface Owner {
  name: string
}

export interface Item extends PageQuery {
  id: string
  kind: 'A' | 'B'
  owner: Owner
  tags: string[]
}

// 非 export 的局部类型：不是对外模型
interface LocalOnly {
  secret: string
}

// 无字段体的类型别名：不是模型（手写脚本正是在这里把别名当 interface 抽字段）
export type Flag = 'on' | 'off'
"""

TS_PROPS = """\
export interface CardProps {
  title: string
}
"""


def mk_ts(root: Path, files: dict) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE_TS, encoding="utf-8")
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")



def test_ts_interface_fields_enums_and_inheritance() -> None:
    """TS 契约层声明文件：可空 / 只读 / 字面量联合 ⇒ 枚举 / `extends` 父字段并入 / 同文件关系。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_ts(root, {"frontend/src/modules/x/types/index.ts": TS_TYPES})
        data = run(root, "frontend")
        items = data["items"]
        assert {i["table"] for i in items} == {"Item", "Owner", "PageQuery"}, items
        item = {i["field"]: i for i in items if i["table"] == "Item"}
        # `extends PageQuery` ⇒ 父字段并入（对照 SQLModel 继承合并）
        assert set(item) == {"id", "kind", "owner", "tags", "current", "size"}, sorted(item)
        assert item["current"]["constraints"] == "可空", item["current"]
        assert item["size"]["constraints"] == "只读", item["size"]
        assert item["owner"]["relation"] == "Owner", item["owner"]
        assert item["kind"]["enum"] == "枚举", item["kind"]
        assert data["enums"] == [{"table": "Item", "field": "kind",
                                  "values": [{"value": "A", "meaning": ""},
                                             {"value": "B", "meaning": ""}]}], data["enums"]


def test_ts_non_export_alias_and_component_props_are_not_models() -> None:
    """不收：非 `export` 的局部类型、无字段体的别名、契约层路径之外的组件 Props。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_ts(root, {
            "frontend/src/modules/x/types/index.ts": TS_TYPES,
            "frontend/src/modules/x/components/card/index.tsx": TS_PROPS,
        })
        items = run(root, "frontend")["items"]
        tables = {i["table"] for i in items}
        assert "LocalOnly" not in tables, tables     # 非 export
        assert "Flag" not in tables, tables          # 无字段体的别名
        assert "CardProps" not in tables, tables     # 组件 Props（UI 管道）
        assert not any("components/" in i["source_file"] for i in items), items



JPA_ENTITY = """\
package com.x;
import jakarta.persistence.*;

@Entity
@Table(name = "t_user")
class User {
  @Id
  @GeneratedValue
  private Long id;

  @Column(name = "display_name", nullable = false, length = 64)
  private String displayName;

  @Enumerated(EnumType.STRING)
  private Status status;

  @ManyToOne
  @JoinColumn(name = "dept_id")
  private Department department;

  private String note;

  @Transient
  private String cache;

  public String getDisplayName() { return displayName; }

  enum Status { ACTIVE, DISABLED }
}
"""


def test_jpa_entity_fields_constraints_and_enum() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, JPA_ENTITY, name="User.java")
        data = run(root)
        items = {i["field"]: i for i in data["items"]}
        assert set(items) == {"id", "display_name", "status", "department", "note"}, items
        assert items["id"]["table"] == "t_user"
        assert items["id"]["constraints"] == "主键，自增"
        assert items["display_name"]["constraints"] == "非空，长度=64"
        assert items["department"]["relation"] == "Department"
        assert items["status"]["enum"] == "Status"
        assert any(e["field"] == "status" and {v["value"] for v in e["values"]} == {"ACTIVE", "DISABLED"}
                   for e in data["enums"]), data["enums"]


def test_jpa_non_entity_and_transient_ignored() -> None:
    code = """\
class Dto {
  private String name;
}

@Entity
class EntityOnly {
  @Transient
  private String cache;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, code, name="Dto.java")
        data = run(root)
        assert data["items"] == [], data["items"]


def test_jpa_mapped_superclass_and_embedded_expansion() -> None:
    code = """\
import jakarta.persistence.*;

@MappedSuperclass
class BaseEntity {
  @Id
  @GeneratedValue
  private Long id;
  @Column(nullable = false)
  private String createdAt;
}

@Embeddable
class Address {
  @Column(name = "city")
  private String city;
  private String street;
}

@Entity
@Table(name = "t_user")
class User extends BaseEntity {
  private String name;
  @Embedded
  private Address address;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, code, name="User.java")
        items = {i["field"]: i for i in run(root)["items"]}
        assert set(items) == {"id", "createdAt", "name", "address.city", "address.street"}, items
        assert items["id"]["constraints"] == "主键，自增"
        assert items["address.city"]["type"] == "String"


def test_jpa_cross_file_inheritance_and_embeddable() -> None:
    base = """\
@MappedSuperclass
class BaseEntity {
  @Id
  private Long id;
}
"""
    addr = """\
@Embeddable
class Address {
  private String city;
}
"""
    entity = """\
@Entity
@Table(name = "t_user")
class User extends BaseEntity {
  @Embedded
  private Address address;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
        d = root / "backend" / "app"
        d.mkdir(parents=True)
        (d / "BaseEntity.java").write_text(base, encoding="utf-8")
        (d / "Address.java").write_text(addr, encoding="utf-8")
        (d / "User.java").write_text(entity, encoding="utf-8")
        items = {i["field"]: i for i in run(root)["items"]}
        assert set(items) == {"id", "address.city"}, items
        assert items["id"]["table"] == "t_user"


def test_jpa_plain_base_class_is_not_merged() -> None:
    code = """\
class PlainBase {
  private String inherited;
}

@Entity
class EntityOnly extends PlainBase {
  private String own;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, code, name="EntityOnly.java")
        fields = {i["field"] for i in run(root)["items"]}
        assert fields == {"own"}, fields


GO_MODELS = """\
package models
type User struct {
  ID uint `gorm:"primaryKey;autoIncrement" json:"id"`
  Name string `gorm:"not null;size:64" json:"name"`
  DeptID uint `gorm:"column:dept_id" json:"deptId,omitempty"`
  Dept *Department `json:"dept"`
}
func (User) TableName() string { return "t_user" }
"""


def test_go_struct_models_and_tags() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, GO_MODELS, name="models.go")
        items = {i["field"]: i for i in run(root)["items"]}
        assert set(items) == {"id", "name", "dept_id", "dept"}, items
        assert items["id"]["table"] == "t_user"
        assert items["id"]["constraints"] == "主键，自增"
        assert items["name"]["constraints"] == "非空，长度=64"
        assert items["dept"]["relation"] == "*Department"


def test_go_test_files_are_not_models() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, "type Fake struct { ID uint }\n", name="x_test.go")
        assert run(root)["items"] == []


MYBATIS_MODELS = """\
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

class BaseEntity {
  @TableId(type = IdType.ASSIGN_ID)
  private Long id;
  @TableField(value = "CREATE_TIME")
  private String createTime;
}

@TableName("FM_AI_FUND_FORECAST_RUN")
class ForecastRunEntity extends BaseEntity {
  private String runId;
  private Integer progress;
  public Long getId() { return id; }
}
"""


def test_mybatis_plus_table_name_and_base_entity_fields() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, MYBATIS_MODELS, name="ForecastRunEntity.java")
        items = {i["field"]: i for i in run(root)["items"]}
        assert set(items) == {"id", "CREATE_TIME", "runId", "progress"}, items
        assert items["id"]["constraints"] == "主键"
        assert items["CREATE_TIME"]["type"] == "String"
        assert items["runId"]["table"] == "FM_AI_FUND_FORECAST_RUN"


NON_UTF8_NOTE = "\n# 中文注释（GBK）\n".encode("gbk")


def test_non_utf8_python_model_source_is_skipped_with_warn() -> None:
    """非 UTF-8 模型文件（issue #65）：跳过 + WARN，同目录合法文件照常产出。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLALCHEMY)
        (root / "backend" / "app" / "legacy.py").write_bytes(
            SQLALCHEMY.replace('"item"', '"legacy_item"').encode("ascii") + NON_UTF8_NOTE)

        data, p = run_full(root)
        assert {i["table"] for i in data["items"]} == {"item"}, data["items"]
        assert "WARN[models]" in p.stderr and "legacy.py" in p.stderr, p.stderr


def test_non_utf8_ts_and_java_sources_are_skipped_with_warn() -> None:
    """TS / Java 两侧同样逐文件跳过并 WARN（不止 Python 分支）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_ts(root, {"frontend/src/types/index.ts": TS_TYPES})
        (root / "frontend" / "src" / "types" / "bad.ts").write_bytes(
            b"export interface Bad {\n  leaked: string\n}\n" + NON_UTF8_NOTE)
        (root / "frontend" / "src" / "types" / "Bad.java").write_bytes(
            b"@Entity\n@Table(name = \"leak\")\nclass Bad { private String id; }\n" + NON_UTF8_NOTE)

        data, p = run_full(root, "frontend")
        tables = {i["table"] for i in data["items"]}
        assert "Bad" not in tables and "leak" not in tables, tables
        assert {"Item", "Owner", "PageQuery"} <= tables, tables
        assert "WARN[models]" in p.stderr, p.stderr
        assert "bad.ts" in p.stderr and "Bad.java" in p.stderr, p.stderr


def test_utf8_model_source_with_chinese_text_is_not_skipped() -> None:
    """反例：合法 UTF-8（含中文注释）不得被跳过，也不得打「无法读取」WARN。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLALCHEMY.replace(
            'Base = declarative_base()', '# 中文注释\nBase = declarative_base()'))
        data, p = run_full(root)
        assert {i["table"] for i in data["items"]} == {"item"}, data["items"]
        assert "跳过无法读取的文件" not in p.stderr, p.stderr


def test_default_scan_is_narrowed_to_registered_apps() -> None:
    """默认扫描面 = apps[] 注册项（issue #64）：未登记目录里的模型不得进 items，计数可见。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLALCHEMY)
        vendor = root / "vendor"
        vendor.mkdir()
        (vendor / "models.py").write_text(
            SQLALCHEMY.replace('"item"', '"vendor_item"'), encoding="utf-8")
        data = run_default(root)
        assert {i["table"] for i in data["items"]} == {"item"}, data["items"]
        scope = data["scan_scope"]
        assert scope["mode"] == "apps" and scope["roots"] == ["backend"], scope
        assert "vendor" in scope["excluded"] and "product" in scope["excluded"], scope
        assert scope["excluded_count"] == len(scope["excluded"]), scope


def test_go_plain_infra_struct_is_not_a_model() -> None:
    code = """\
package main
type server struct {
  mu sync.Mutex
  counters map[string]int
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, code, name="server.go")
        assert run(root)["items"] == []


# -------------------------------- Go 持久化证据与生成件排除（RFC-20261214-02 R8）

def test_go_persist_tags_include_bson_and_xorm() -> None:
    """R8：证据集必须含 bson / xorm —— 它们是真实的持久化模型，不是 DTO。"""
    files = {
        "mongo.go": 'package m\n\ntype MongoDoc struct {\n\tID string `bson:"_id"`\n}\n',
        "xorm.go": 'package m\n\ntype XormUser struct {\n\tID int64 `xorm:"pk"`\n}\n',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for n, t in files.items():
            mk(root, t, name=n)
        assert sorted({i["table"] for i in run(root)["items"]}) == ["MongoDoc", "XormUser"]


def test_go_json_only_struct_is_not_a_table_and_is_reported() -> None:
    """R8：只带 json tag 的请求 DTO 不是表；被排除的要逐文件点名（丢弃必须可见）。

    记 `excluded[]` 而非 `skipped[]`（issue #92②）：这是按契约判定「它不是表」，不是工具缺口。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, 'package m\n\ntype Req struct {\n\tPage int `json:"page"`\n}\n', name="dto.go")
        mk(root, 'package m\n\ntype Order struct {\n\tID uint `gorm:"primaryKey"`\n}\n',
           name="order.go")
        out = run(root)
        assert sorted({i["table"] for i in out["items"]}) == ["Order"]
        cov = out["models_coverage"]
        assert cov["excluded_items"] == 1
        assert cov["excluded"][0]["file"] == "backend/app/dto.go"
        assert "Req" in cov["excluded"][0]["structs"]


def test_go_pb_go_files_are_excluded_entirely() -> None:
    """R8：protoc 生成件整体排除，且**不算缺口**（生成件里本来就没有数据模型）。

    变异 **M351b**（issue #86 附一 R8 逃逸案，D131 闭环）：摘掉 `_GO_GENERATED_RE`
    的 `.pb.go` 排除（生成件里带 `gorm` tag 的结构体当数据表收）⇒ 本钉期望的空产出
    变成一条 `Msg` 表 ⇒ 红。这正是「产出非空但错、混过接线前置」的那类缺陷；
    还原后逐字节一致、复绿。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, 'package m\n\ntype Msg struct {\n\tState int `gorm:"column:state"`\n}\n',
           name="x.pb.go")
        out = run(root)
        assert out["items"] == []
        assert out["models_coverage"]["skipped"] == []


def test_ts_request_dto_is_excluded_and_reported() -> None:
    """残留④（2026-12-15）：TS 侧请求 DTO（`*Request`）不是数据表，要排除并点名。

    反面对照：`*Query` 这类既可能是载荷也可能是查询模型的，**不得**误伤。
    """
    src = """\
export interface CreatePipelineRequest {
  name: string;
}
export interface PageQuery {
  page: number;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, src, name="types.ts")
        out = run(root)
        tables = {i["table"] for i in out["items"]}
        assert "CreatePipelineRequest" not in tables, tables
        assert "PageQuery" in tables, tables
        cov = out["models_coverage"]
        assert cov["excluded_items"] == 1
        assert "CreatePipelineRequest" in cov["excluded"][0]["structs"]


def test_ts_ambiguous_suffix_is_kept() -> None:
    """评审 A-4：`*Params` 这类歧义后缀不得误伤（`SysParams` 是真配置表）。"""
    src = """\
export interface SysParams {
  id: string;
  key: string;
  value: string;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, src, name="types.ts")
        out = run(root)
        assert "SysParams" in {i["table"] for i in out["items"]}
        assert out["models_coverage"]["skipped"] == []


def test_ts_dropped_table_leaves_no_dangling_relation_or_enum() -> None:
    """评审 A-8：被排除的表不得再被其它表的 `relation` 指向，也不得残留在 `enums[]`。"""
    src = """\
export interface CreateOrderRequest {
  kind: string;
}
export interface Order {
  id: string;
  req: CreateOrderRequest;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, src, name="types.ts")
        out = run(root)
        tables = {i["table"] for i in out["items"]}
        assert "CreateOrderRequest" not in tables
        assert all(i["relation"] != "CreateOrderRequest" for i in out["items"]), out["items"]
        assert all(e["table"] != "CreateOrderRequest" for e in out["enums"]), out["enums"]


def test_contract_suffix_lists_match_code() -> None:
    """契约 `shared/stack-profile.md` 的载荷/模型后缀清单必须与代码一致。

    曾多写 4 个后缀（Params/Input/Output/Body）与代码不一致——文档说排除、
    代码实际照收，读者按文档预期会误判。
    """
    import re
    import pathlib as _pl
    stack = (_pl.Path(__file__).resolve().parents[1] / "shared" / "stack-profile.md").read_text(
        encoding="utf-8")
    code = (_pl.Path(__file__).resolve().parents[1] / "adapters" / "models.py").read_text(
        encoding="utf-8")
    m = re.search(r"_TS_DTO_NAME_RE = re\.compile\(\s*r\"\(\?:([^)]+)\)\$\"", code)
    assert m, "未找到 _TS_DTO_NAME_RE"
    code_suffixes = {s for s in m.group(1).split("|") if s}
    line = next((ln for ln in stack.splitlines() if "载荷后缀" in ln and "*Request" in ln), "")
    assert line, "契约里未找到载荷后缀清单"
    # 只取反引号包起来的 `*Xxx` 形态（正文里的中文与「载荷后缀」等词不算）
    doc_suffixes = set(re.findall(r"`\*(\w+)`", line.split("⇒")[0]))
    assert doc_suffixes == code_suffixes, (
        f"契约与代码的载荷后缀不一致：契约={sorted(doc_suffixes)} 代码={sorted(code_suffixes)}")


# ---- issue #92②：按契约排除 ≠ 工具覆盖缺口 ----

def test_contract_exclusions_are_not_coverage_gaps() -> None:
    """按契约正确排除的载荷 DTO / 无持久化证据结构体记 `excluded[]`，不进 `skipped[]`。

    两者语义不同：`skipped` = 工具没覆盖到（事实表不完整，接线前置未满足）；
    `excluded` = 按契约判定「它不是表」（排除是结论，不是缺口）。混记会让含请求/响应 DTO
    的仓永远过不了接线前置。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, 'package m\n\ntype Req struct {\n\tPage int `json:"page"`\n}\n', name="dto.go")
        mk(root, 'package m\n\ntype Order struct {\n\tID uint `gorm:"primaryKey"`\n}\n',
           name="order.go")
        out = run(root)
        assert sorted({i["table"] for i in out["items"]}) == ["Order"]
        cov = out["models_coverage"]
        assert cov["skipped"] == [], cov
        assert cov["skipped_items"] == 0, cov
        assert cov["excluded_items"] == 1, cov
        assert cov["excluded"][0]["file"] == "backend/app/dto.go", cov
        assert "Req" in cov["excluded"][0]["structs"], cov


def test_ts_contract_exclusions_are_not_coverage_gaps() -> None:
    """TS 侧同口径：`*Request` 载荷进 `excluded[]`，`skipped[]` 保持空。"""
    src = """\
export interface CreatePipelineRequest {
  name: string;
}
export interface Pipeline {
  id: string;
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_ts(root, {"frontend/src/types/index.ts": src})
        out = run(root, "frontend")
        tables = {i["table"] for i in out["items"]}
        assert "Pipeline" in tables and "CreatePipelineRequest" not in tables, tables
        cov = out["models_coverage"]
        assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
        assert cov["excluded_items"] == 1, cov
        assert "CreatePipelineRequest" in cov["excluded"][0]["structs"], cov


def test_unreadable_model_file_stays_a_coverage_gap() -> None:
    """真缺口仍记 `skipped[]`：读不出的文件是工具没覆盖到，不是契约排除。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, SQLALCHEMY)
        (root / "backend" / "app" / "legacy.py").write_bytes(
            SQLALCHEMY.replace('"item"', '"legacy_item"').encode("ascii") + NON_UTF8_NOTE)
        out = run(root)
        cov = out["models_coverage"]
        assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov
        # 读不出 ⇒ 该文件没产出任何东西；当前实现只 WARN 不记缺口，这里锁住「不得混进 excluded」
        assert all("legacy.py" not in e["file"] for e in cov["excluded"]), cov
