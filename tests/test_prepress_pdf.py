import re
import sys
import zlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.artwork import badge_box, font
from backend.main import create_app

EXPECTED = {"postcard": (148, 100, 3, 5), "tote_bag": (320, 360, 5, 15), "magnet": (70, 50, 3, 4)}
LABEL = "AI 辅助生成 · 墨以老街文创"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HERITAGE_DATA_DIR", str(tmp_path))
    with TestClient(create_app()) as c:
        yield c


def mm(v):
    return round(v * 300 / 25.4)


def check_label(raw, theme, margin):
    image = Image.open(BytesIO(raw))
    assert image.info["dpi"] == pytest.approx((300, 300), abs=0.01)
    for key, value in {
        "AI-Generated": "true",
        "AIGC-Label": LABEL,
        "Heritage-Theme": theme,
        "License": "AI辅助生成(已加标识)",
        "Respect-Architecture": "true",
    }.items():
        assert image.info[key] == value
        assert b"tEXt" + key.encode() + b"\x00" in raw
    (x, y, r, b), fs = badge_box(image.size, margin)
    assert x > image.width * 0.55 and y > image.height * 0.72
    assert r <= image.width - margin and b <= image.height - margin
    crop = image.crop((x, y, r, b)).convert("L")
    mask = Image.new("L", crop.size)
    ImageDraw.Draw(mask).text((crop.width / 2, fs), LABEL, 255, font=font(fs), anchor="mm")
    # Compare the actual dark pixels against the full inscription, not just its background.
    glyphs = [v for v, m in zip(crop.get_flattened_data(), mask.get_flattened_data()) if m > 200]
    assert len(glyphs) > fs * 4 and max(glyphs) < 110
    assert crop.getpixel((fs, fs)) > 180
    return image


def check_pdf(raw, dims, image):
    w, h, b, _s = dims
    bw, bh = w + 2 * b, h + 2 * b
    assert raw.startswith(b"%PDF-1.7") and raw.endswith(b"%%EOF\n")
    offset = int(re.search(rb"startxref\n(\d+)", raw)[1])
    assert raw[offset:].startswith(b"xref")
    for name, coords in [
        ("MediaBox", (0, 0, bw + 20, bh + 20)),
        ("BleedBox", (10, 10, bw + 10, bh + 10)),
        ("TrimBox", (10 + b, 10 + b, w + 10 + b, h + 10 + b)),
    ]:
        points = re.search(rb"/" + name.encode() + rb" \[([0-9. ]+)\]", raw)[1].split()
        assert len(points) == 4
        for p, expected in zip(points, coords):
            assert abs(float(p) - expected * 72 / 25.4) <= 0.0051
    assert b"/Keywords (AIGC-Labeled; Print-Ready; Bleed-Verified)" in raw
    assert b"/Title" in raw and b"/Creator" in raw
    assert b"/Subtype /Image" in raw and f"{bw} 0 0 {bh} 10 10 cm /Artwork Do".encode() in raw
    stream = re.search(rb"/Subtype /Image .*?/Length (\d+) >>\nstream\n", raw)
    decoded = zlib.decompress(raw[stream.end() : stream.end() + int(stream[1])])
    assert decoded == image.tobytes()
    crop = raw.split(b"% Crop Marks")[1].split(b"% Registration Marks")[0]
    assert crop.count(b" l S") == 8
    assert raw.split(b"% Registration Marks")[1].split(b"% CMYK")[0].count(b" c S Q") == 4
    bars = re.findall(rb" k (\d+) (\d+) 4 4 re f", raw)
    assert len(bars) == 6
    for x, y in bars:
        assert int(x) > 10 + b and int(x) + 4 < bw / 2 + 7 and int(y) > bh + 10


def test_complete_bundle(client):
    r = client.get("/api/v1/patterns/bagong-tile/bundle.zip")
    assert r.status_code == 200
    with ZipFile(BytesIO(r.content)) as z:
        assert len(z.namelist()) == 9 and z.testzip() is None
        for key, dims in EXPECTED.items():
            w, h, b, s = dims
            image = check_label(z.read(key + "/preview.png"), "巴公房子", mm(b + s))
            assert image.size == (mm(w + 2 * b), mm(h + 2 * b))
            check_pdf(z.read(key + "/print.pdf"), dims, image)
        assert z.read("sources.csv").startswith(b"\xef\xbb\xbf")
        assert "巴公房子" in z.read("sources.md").decode()
        assert z.read("sources.pdf").startswith(b"%PDF")


def test_previews_guides_and_mockups(client):
    detail = client.get("/api/v1/projects/jianghanguan").json()
    for pat in detail["patterns"]:
        check_label(client.get(pat["preview_url"]).content, "江汉关", 84)
    spec = detail["patterns"][0]["print_specs"]["magnet"]
    plain = check_label(client.get(spec["png_url"] + "?guides=0").content, "江汉关", mm(7))
    guided = check_label(client.get(spec["png_url"] + "?guides=1").content, "江汉关", mm(7))
    assert plain.size == guided.size
    assert ImageChops.difference(plain, guided).getbbox() == (0, 0, *guided.size)
    assert guided.getpixel((0, 0))[0] > 190
    assert guided.getpixel((mm(3), mm(3)))[2] > 180
    assert guided.getpixel((mm(7), mm(7)))[1] > 120
    check_pdf(client.get(spec["pdf_url"]).content, EXPECTED["magnet"], plain)
    mockup = check_label(client.get(spec["mockup_url"]).content, "江汉关", 26)
    assert mockup.size == (1600, 1200)


def test_custom_art_and_palettes(client):
    plates = []
    theme = "滨江茶港"
    for palette in ("terracotta", "celadon", "indigo", "ochre"):
        response = client.post("/api/v1/projects/generate", json={"theme_name": theme, "palette": palette})
        assert response.status_code == 201
        patterns = response.json()["patterns"]
        plates.append(client.get(patterns[-1]["svg_url"]).content)
    assert len(set(plates)) == 4
    for pattern in patterns:
        spec = pattern["print_specs"]["magnet"]
        check_label(client.get(spec["png_url"]).content, theme, mm(7))
