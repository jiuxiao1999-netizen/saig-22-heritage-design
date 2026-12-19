"""Server-only image generation. Persist request reservations across restarts."""
import base64
import logging
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
from pathlib import Path
from threading import Lock

import httpx
from PIL import Image

from .config import data_dir, STYLES

MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-nano-banana-3")
BASE = os.getenv("GEMINI_BASE_URL", "https://gapi.wcy0926lzy.com").rstrip("/")
ENGINE = f"Google Gemini Nano Banana 3 ({MODEL})"
PRESETS = Path(__file__).with_name("presets")
locks = [Lock() for _ in range(128)]
SCENE = {
    "postcard": "one thick textured cotton paper landscape postcard on an antique oak table in an old Hankow coffee house, blurred espresso cup, raking sunlight, shallow depth of field",
    "tote_bag": "one natural unbleached canvas tote bag with handles and realistic folds, visible cotton fibers and seams hanging from a bentwood chair by a cafe window, ink following the fabric",
    "magnet": "macro close-up of one glossy thick enamel and clear acrylic fridge magnet attached to a mint green vintage refrigerator door near a chrome handle, beveled edges, dimensional cast shadow",
}


def ready():
    return bool(os.getenv("GEMINI_API_KEY")) and os.getenv("DEMO_FALLBACK") != "1"


def reserve(ip):
    with closing(sqlite3.connect(data_dir() / "quota.sqlite3")) as c, c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("CREATE TABLE IF NOT EXISTS calls(t REAL, ip TEXT)")
        now = time.time()
        c.execute("DELETE FROM calls WHERE t<=?", (now - 86400,))
        total, recent = c.execute("SELECT count(*), count(CASE WHEN ip=? AND t>? THEN 1 END) FROM calls",
                                  (ip, now - 60)).fetchone()
        if total >= 300 or recent >= 30:
            return False
        c.execute("INSERT INTO calls VALUES(?,?)", (now, ip))
        return True


def generate(ip, prompt, reference=None):
    if not ready():
        return None
    for attempt in (1, 2):
        try:
            if not reserve(ip):
                logging.warning("Image quota exhausted on attempt %d", attempt)
                return None
            return _request_image(prompt, reference)
        except Exception as exc:
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            logging.warning("Image attempt %d failed: %s HTTP=%s", attempt, type(exc).__name__, status)
            if attempt == 2 or (status and status < 500) or isinstance(exc, sqlite3.Error):
                return None
            time.sleep(1.5)


def _request_image(prompt, reference):
    parts = []
    if reference:
        parts.append({"inlineData": {"mimeType": "image/jpeg",
                                     "data": base64.b64encode(reference).decode()}})
    parts.append({"text": prompt})
    headers = {"Content-Type": "application/json"}
    headers["x-goog-api-key"] = os.environ["GEMINI_API_KEY"]
    response = httpx.post(f"{BASE}/v1beta/models/{MODEL}:generateContent",
                          headers=headers, timeout=45, trust_env=False,
                          json={"contents": [{"role": "user", "parts": parts}],
                                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
    response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    raw = next((p["inlineData"]["data"] for p in parts if p.get("inlineData", {}).get("data")), None)
    if not raw:
        raise EmptyImageError()
    with Image.open(BytesIO(base64.b64decode(raw))) as im:
        if im.width * im.height > 24000000 or min(im.size) < 256:
            raise ValueError("invalid dimensions")
        return im.convert("RGB")


class EmptyImageError(ValueError):
    pass


def source(project, style):
    local = data_dir() / project["project_id"] / (style + ".jpg")
    if local.exists():
        return local
    preset = PRESETS / (project["theme_key"] + "_" + style + ".jpg")
    if preset.exists() and (project.get("is_preset") or (local.parent / "fallback").exists()):
        return preset


def series(ip, pid, theme, palette):
    def draw(code):
        im = generate(ip, f"Museum store collectible full bleed landscape 3:2 illustration, no text or logos. "
                      f"Respect original architecture of Wuhan Hankow {theme}. {STYLES[code][0]}, "
                      f"{STYLES[code][2]} Palette {palette}. Detailed artisan craftsmanship.")
        if im:
            try:
                folder = data_dir() / pid
                folder.mkdir(exist_ok=True)
                tmp = folder / (code + ".tmp")
                im.save(tmp, "JPEG", quality=94)
                tmp.replace(folder / (code + ".jpg"))
            except OSError as exc:
                logging.error("Image save failed %s errno=%s", code, exc.errno)
    if ready():
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(draw, STYLES))


def photo(ip, key, reference):
    return generate(ip, "Luxury museum gift shop editorial product photograph, landscape 4:3. "
                    "Print the supplied artwork exactly, preserve composition and colors. "
                    "No added letters, captions, people or watermarks. Hero product fills frame. "
                    "Natural light, photorealistic materials. " + SCENE[key], reference)
