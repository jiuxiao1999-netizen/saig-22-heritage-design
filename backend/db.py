import json
import sqlite3
import zlib
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from . import artwork, ai_image, provenance
from .config import LABEL, PRODUCTS, STYLES, data_dir
from .seed_data import PRESETS, materials

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
 project_id TEXT PRIMARY KEY, theme_key TEXT NOT NULL, theme_name TEXT NOT NULL, subtitle TEXT,
 palette TEXT NOT NULL, style_note TEXT, created_at TEXT, compliance_passed INTEGER, is_preset INTEGER);
CREATE TABLE IF NOT EXISTS patterns (
 pattern_id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects, style_code TEXT,
 style_name TEXT, title TEXT, description TEXT, ai_label TEXT, plate BLOB, UNIQUE(project_id, style_code));
CREATE TABLE IF NOT EXISTS print_exports (
 pattern_id TEXT REFERENCES patterns, product_key TEXT, spec_json TEXT NOT NULL, PRIMARY KEY(pattern_id, product_key));
CREATE TABLE IF NOT EXISTS material_sources (
 source_id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects, name TEXT, category TEXT, source_origin TEXT,
 license_type TEXT, ai_generated INTEGER, architecture_respect_note TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS compliance_audits (
 audit_id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects, action TEXT, status TEXT,
 detail TEXT, created_at TEXT);
CREATE INDEX IF NOT EXISTS sources_by_project ON material_sources(project_id);
CREATE INDEX IF NOT EXISTS audits_by_project ON compliance_audits(project_id);
"""


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


@contextmanager
def connection():
    with closing(sqlite3.connect(data_dir() / "heritage.sqlite3", timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            yield conn


def init():
    data_dir().mkdir(parents=True, exist_ok=True)
    with connection() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.execute("BEGIN IMMEDIATE")
        if "plate" not in {r["name"] for r in c.execute("PRAGMA table_info(patterns)")}:
            c.execute("ALTER TABLE patterns ADD COLUMN plate BLOB")
        c.execute("UPDATE patterns SET ai_label=? WHERE ai_label<>?", (LABEL, LABEL))
        for t in PRESETS.values():
            pid = t["theme_key"]
            if not c.execute("SELECT 1 FROM projects WHERE project_id=?", (pid,)).fetchone():
                create(c, t, pid, t["theme_name"], t["palette"], "", True)
            else:
                disclose(c, pid, t, True)


def disclose(c, pid, t, preset=False):
    project = dict(t, project_id=pid, is_preset=preset)
    for code in STYLES:
        path = ai_image.source(project, code)
        if path:
            c.execute("UPDATE material_sources SET source_origin=? WHERE project_id=? AND source_origin=?",
                      (provenance.image_origin(path, code), pid, "墨以老街文创 · 本地程序绘制 / " + code))
    if any(ai_image.source(project, code) for code in STYLES):
        c.execute("UPDATE material_sources SET source_origin=? WHERE project_id=? AND category='建筑资料' AND source_origin=?",
                  (t["source_url"] + "（建筑特征参考）", pid, t["source_url"] + "（仅参考事实，自绘轮廓）"))
        c.execute("UPDATE material_sources SET source_origin=? WHERE project_id=? AND name='街巷装饰母纹' AND category='矢量纹样'",
                  ("墨以工作室 · 本地备用纹样，AI 成图未直接套用", pid))


def audit(c, pid, action, reason=None):
    c.execute(
        "INSERT INTO compliance_audits VALUES(?,?,?,?,?,?)",
        (uuid4().hex, pid, action, "blocked" if reason else "passed", reason or "合规校验通过", now()),
    )


def add_source(
    c, pid, name, category, source_origin, license_type, ai_generated, architecture_respect_note
):
    sid = uuid4().hex
    c.execute(
        "INSERT INTO material_sources VALUES(?,?,?,?,?,?,?,?,?)",
        (
            sid,
            pid,
            name,
            category,
            source_origin,
            license_type,
            ai_generated,
            architecture_respect_note,
            now(),
        ),
    )
    return sid


def create(c, t, pid, name, palette, note, preset=False):
    c.execute(
        "INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?)",
        (pid, t["theme_key"], name, t["subtitle"], palette, note, now(), 1, preset),
    )
    for code, (style, title, desc) in STYLES.items():
        pat = f"{pid}-{code}"
        project = dict(t, theme_name=name, palette=palette, style_note=note, project_id=pid, is_preset=preset)
        vector = b"" if ai_image.source(project, code) else artwork.render(project, code, svg=True)
        c.execute(
            "INSERT INTO patterns VALUES(?,?,?,?,?,?,?,?)",
            (pat, pid, code, style, name + " · " + title, desc, LABEL, zlib.compress(vector) if vector else None),
        )
        for key, spec in PRODUCTS.items():
            c.execute(
                "INSERT INTO print_exports VALUES(?,?,?)", (pat, key, json.dumps(spec, ensure_ascii=False))
            )
    for row in materials(dict(t, theme_name=name)):
        add_source(c, pid, *row)
    disclose(c, pid, t, preset)
    audit(c, pid, "generate")


def projects(c, pid=None):
    sql = """SELECT p.*, (SELECT COUNT(*) FROM patterns WHERE project_id=p.project_id) AS pattern_count,
             (SELECT COUNT(*) FROM material_sources WHERE project_id=p.project_id) AS source_count FROM projects p """
    rows = (
        c.execute(sql + "WHERE project_id=?", (pid,))
        if pid
        else c.execute(sql + "ORDER BY is_preset, CASE WHEN is_preset THEN rowid END, rowid DESC")
    )
    return [
        dict(
            dict(r),
            compliance_passed=bool(r["compliance_passed"]),
            is_preset=bool(r["is_preset"]),
            preview_url=f"/api/v1/patterns/{r['project_id']}-linework/preview.png",
        )
        for r in rows
    ]


def sources(c, pid):
    rows = c.execute("SELECT * FROM material_sources WHERE project_id=? ORDER BY rowid", (pid,))
    return [
        dict(
            dict(r),
            source_no=f"M-{i:03}",
            ai_generated=bool(r["ai_generated"]),
            ai_label=LABEL if r["ai_generated"] else "非 AI 素材",
            ai_labeled=bool(r["ai_generated"]),
            architecture_respected=(
                "待人工核验" not in r["architecture_respect_note"]
                and "非实测复原" not in r["architecture_respect_note"]
            ),
        )
        for i, r in enumerate(rows, 1)
    ]


def audits(c, pid=None):
    query = "SELECT * FROM compliance_audits "
    rows = (
        c.execute(query + "WHERE project_id=? ORDER BY rowid DESC LIMIT 100", (pid,))
        if pid
        else c.execute(query + "ORDER BY rowid DESC LIMIT 100")
    )
    return [
        dict(
            dict(r),
            passed=r["status"] == "passed",
            reason=r["detail"],
            code="REDLINE_BLOCKED" if r["status"] == "blocked" else "OK",
        )
        for r in rows
    ]


def patterns(c, pid):
    result = []
    for row in c.execute(
        "SELECT pattern_id,project_id,style_code,style_name,title,description,ai_label FROM patterns WHERE project_id=? ORDER BY rowid",
        (pid,),
    ):
        pat = row["pattern_id"]
        root = f"/api/v1/patterns/{pat}"
        bundle = root + "/bundle.zip"
        specs = {}
        for key, raw in c.execute(
            "SELECT product_key,spec_json FROM print_exports WHERE pattern_id=? ORDER BY rowid", (pat,)
        ):
            base = f"{root}/products/{key}"
            specs[key] = dict(
                json.loads(raw),
                png_url=base + "/preview.png",
                pdf_url=base + "/print.pdf",
                mockup_url=base + "/mockup.png",
                bundle_zip_url=bundle,
            )
        result.append(
            dict(
                dict(row),
                preview_url=root + "/preview.png",
                svg_url=root + "/artwork.svg",
                bundle_zip_url=bundle,
                print_specs=specs,
            )
        )
    return result
