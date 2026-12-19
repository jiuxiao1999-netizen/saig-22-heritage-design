import base64
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from backend import ai_image
from backend.main import create_app


def test_quota(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path))
    assert all(ai_image.reserve("same") for _ in range(30))
    assert not ai_image.reserve("same")
    assert all(ai_image.reserve(str(i)) for i in range(270))
    assert not ai_image.reserve("new")


def test_photo_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path))
    root = "/api/v1/patterns/lihuangpi-linework/products/tote_bag/"
    with TestClient(create_app()) as c:
        assert c.post(root + "render").json() == {"ready": False}
        calls = []

        def photo(ip, key, reference):
            calls.append(key)
            assert reference == (ai_image.PRESETS / "lihuangpi_linework.jpg").read_bytes()
            return Image.new("RGB", (960, 640), "tan")

        monkeypatch.setattr(ai_image, "photo", photo)
        for _ in range(2):
            assert c.post(root + "render").json()["ready"]
        assert calls == ["tote_bag"]
        assert Image.open(BytesIO(c.get(root + "photo.png").content)).info["AI-Generated"] == "true"


def test_response_and_reference(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(ai_image, "ready", lambda: True)
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    raw = (ai_image.PRESETS / "bagong_tile.jpg").read_bytes()

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            img = {"data": base64.b64encode(raw).decode()}
            return {"candidates": [{"content": {"parts": [{"text": "ok"}, {"inlineData": img}]}}]}

    def post(url, **options):
        ref = options["json"]["contents"][0]["parts"][0]["inlineData"]
        assert base64.b64decode(ref["data"]) == raw
        assert options["timeout"] == 45
        return Reply()

    monkeypatch.setattr(ai_image.httpx, "post", post)
    assert ai_image.photo("test", "magnet", raw).width == 1400


def test_transient_failures(monkeypatch):
    import httpx
    from unittest.mock import Mock

    monkeypatch.setattr(ai_image, "ready", lambda: True)
    monkeypatch.setattr(ai_image, "reserve", lambda ip: True)
    pause = Mock()
    monkeypatch.setattr(ai_image.time, "sleep", pause)
    for error in (httpx.ReadTimeout("timeout"), ai_image.EmptyImageError(),
                  httpx.HTTPStatusError("upstream", request=httpx.Request("POST", "https://example.org"),
                                        response=httpx.Response(503))):
        request = Mock(side_effect=[error, "ok"])
        monkeypatch.setattr(ai_image, "_request_image", request)
        assert ai_image.generate("test", "sample") == "ok"
        assert request.call_count == 2
        pause.assert_called_once_with(1.5)
        pause.reset_mock()


def test_preset_cache(monkeypatch):
    from unittest.mock import Mock
    reserve = Mock(return_value=False)
    monkeypatch.setattr(ai_image, "reserve", reserve)
    monkeypatch.setattr(ai_image, "ready", lambda: True)
    with TestClient(create_app()) as c:
        result = c.post("/api/v1/projects/generate", json={"theme_name": "黎黄陂路"})
        assert result.status_code == 201
        assert all("Nano Banana" in s["source_origin"] for s in result.json()["sources"][2:])
        reserve.assert_not_called()
