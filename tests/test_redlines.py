import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path))
    with TestClient(create_app()) as c:
        yield c


@pytest.mark.parametrize(
    "value",
    [
        "魔 改屋顶",
        "恶搞钟楼",
        "毁坏门窗",
        "戏说建筑",
        "涂鸦破坏",
        "低俗",
        "荒诞变形",
        "明星肖像",
        "未授权商用素材",
        "迪士尼",
        "漫\u200b威",
        "他人摄影",
        "Ｄｉｓｎｅｙ",
        "移除AI标识",
    ],
)
def test_prompt_audited(client, value):
    r = client.post("/api/v1/projects/generate", json={"theme_name": "保安街", "style_note": value})
    assert r.status_code == 400 and r.json()["code"] == "REDLINE_BLOCKED"
    audit = client.get("/api/v1/audits").json()[0]
    assert audit["status"] == "blocked" and audit["detail"] == r.json()["detail"]
    assert len(client.get("/api/v1/projects").json()) == 3


@pytest.mark.parametrize(
    "change",
    [
        {"license_type": "未知授权"},
        {"license_type": "未授权"},
        {"license_type": "自有原创 (仅展示)"},
        {"source_origin": "未授权第三方"},
        {"name": "魔改钟楼"},
        {"ai_generated": True},
        {"architecture_respect_note": "明星肖像"},
    ],
)
def test_source_audited(client, change):
    root = "/api/v1/projects/lihuangpi"
    before = client.get(root + "/sources").json()
    data = {
        "name": "轮廓线",
        "category": "建筑",
        "source_origin": "个人绘制",
        "license_type": "自有原创",
        "ai_generated": False,
        "architecture_respect_note": "保留拱窗比例",
    }
    r = client.post(root + "/sources", json={**data, **change})
    assert r.status_code == 400 and r.json()["code"] == "REDLINE_BLOCKED"
    after = client.get(root).json()
    assert after["sources"] == before
    assert after["audits"][0]["status"] == "blocked"
