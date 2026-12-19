import csv
import re
import sqlite3
import sys
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app

API = "/api/v1"


@pytest.fixture
def app_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path / "db"))
    monkeypatch.setenv("FRONTEND_DIST_DIR", str(tmp_path / "www"))
    return tmp_path


def test_seeds_persistence_and_generation(app_dir):
    with TestClient(create_app()) as c:
        status = c.get(API + "/health").json()
        assert status["version"] == "1.0.0" and status["db_ready"] and status["project_count"] == 3
        presets = c.get(API + "/presets").json()
        assert [p["theme_name"] for p in presets["themes"]] == ["黎黄陂路", "巴公房子", "江汉关"]
        rows = c.get(API + "/projects").json()
        assert len(rows) == 3
        for p in rows:
            result = c.get(API + "/projects/" + p["project_id"]).json()
            assert p["pattern_count"] == len(result["patterns"]) == 3
            assert p["source_count"] == len(result["sources"]) == 5
            assert all(len(x["print_specs"]) == 3 for x in result["patterns"])
            assert result["audits"][0]["passed"]
        req = {
            "theme_name": "咸安坊 · 江岸",
            "theme_key": None,
            "palette": "celadon",
            "style_note": "叶影与拱窗",
        }
        response = c.post(API + "/projects/generate", json=req)
        assert response.status_code == 201
        data = response.json()
        pid = data["project"]["project_id"]
        assert data["project"]["palette"] == "celadon"
        assert "水岸波纹" in data["project"]["subtitle"]
        assert [p["style_code"] for p in data["patterns"]] == ["linework", "tile", "colorblock"]
        svgs = []
        for pattern in data["patterns"]:
            xml = c.get(pattern["svg_url"]).content
            ElementTree.fromstring(xml)
            assert req["theme_name"] in xml.decode() and pattern["ai_label"] in xml.decode()
            svgs.append(xml)
        assert len(set(svgs)) == 3
    with TestClient(create_app()) as c:
        assert c.get(API + "/projects/" + pid).json() == data
        assert len(c.get(API + "/projects").json()) == 4
    conn = sqlite3.connect(app_dir / "db/heritage.sqlite3")
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    for table, count in [
        ("projects", 4),
        ("patterns", 12),
        ("material_sources", 20),
        ("print_exports", 36),
        ("compliance_audits", 4),
    ]:
        assert conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0] == count
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    conn.close()


def test_register_formats_and_pagination(app_dir):
    url = API + "/projects/bagong/sources"
    with TestClient(create_app()) as c:
        for k, lic in enumerate(
            ("自有原创", "公有领域 (CC0/PD)", "AI辅助生成(已加标识)", "开源协议 (Apache-2.0/MIT/SIL-OFL)")
        ):
            payload = {
                "name": f"街角图案{k}",
                "category": "纹样",
                "source_origin": "个人绘制 | 来源说明",
                "license_type": lic,
                "ai_generated": k == 2,
                "architecture_respect_note": "严格保留红砖窗拱和立面比例。" * 8,
            }
            r = c.post(url, json=payload)
            assert r.status_code == 201 and r.json()["ai_labeled"] == (k == 2)
        assert len(c.get(url).json()) == 9
        csvdata = c.get(url + "/export.csv").content
        assert csvdata.startswith(b"\xef\xbb\xbf")
        rows = list(csv.reader(StringIO(csvdata.decode("utf-8-sig"))))
        assert len(rows) == 10 and all(len(row) == 7 for row in rows)
        assert rows[-1][1:4] == ["街角图案3", "纹样", "个人绘制 | 来源说明"]
        md = c.get(url + "/export.md").text
        assert "个人绘制 \\| 来源说明" in md and "街角图案3" in md and "AI 辅助生成" in md
        pdf = c.get(url + "/export.pdf").content
        assert pdf.startswith(b"%PDF-1.") and pdf.endswith(b"%%EOF\n")
        assert len(re.findall(rb"/Type /Page ", pdf)) >= 2 and b"/Subtype /Image" not in pdf
        assert "街角图案3".encode("utf-16-be").hex().upper().encode() in pdf


def test_allowlist_and_limits(app_dir):
    www = app_dir / "www"
    (www / "js").mkdir(parents=True)
    (www / "css").mkdir()
    for name in [
        "index.html",
        "provenance.html",
        "history.html",
        "js/studio.js",
        "css/app.css",
        "internal.txt",
    ]:
        (www / name).write_text(name)
    with TestClient(create_app()) as c:
        for name in ("", "index.html", "provenance.html", "history.html", "js/studio.js", "css/app.css"):
            assert c.get("/" + name).text == (name or "index.html")
        for url in (
            "/internal.txt",
            "/backend/main.py",
            "/docs",
            "/api/v1/projects/missing",
            "/api/v1/patterns/missing/preview.png",
            "/api/v1/patterns/bagong-tile/products/unknown/print.pdf",
        ):
            assert c.get(url).status_code == 404
        for data in (
            {"theme_name": "  "},
            {"theme_name": "街头", "palette": "blue"},
            {"theme_name": "街头", "ai_label": False},
        ):
            assert c.post(API + "/projects/generate", json=data).status_code == 422
