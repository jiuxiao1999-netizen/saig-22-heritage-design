from io import BytesIO
import os
import zlib
from contextlib import asynccontextmanager
from pathlib import Path
from threading import BoundedSemaphore
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ai_image, artwork, db, prepress, provenance, redline
from .config import LICENSES, PRODUCTS, VERSION, data_dir
from .seed_data import PRESETS, identify

api = APIRouter(prefix="/api/v1")
# Limit peak memory when several print packages arrive together.
printing = BoundedSemaphore(2)


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def clean(cls, value):
        if isinstance(value, str):
            return " ".join("".join(c if c.isprintable() else " " for c in value).split())
        return value


class Project(Form):
    theme_name: str = Field(min_length=1, max_length=40)
    theme_key: str | None = Field(None, max_length=64)
    palette: Literal["terracotta", "celadon", "indigo", "ochre"] | None = None
    style_note: str | None = Field(None, max_length=400)


class Source(Form):
    name: str = Field(min_length=1, max_length=90)
    category: str = Field(min_length=1, max_length=64)
    source_origin: str = Field(min_length=1, max_length=300)
    license_type: str = Field(max_length=150)
    ai_generated: bool = False
    architecture_respect_note: str = Field(min_length=1, max_length=250)


def get_project(c, pid):
    rows = db.projects(c, pid)
    if not rows:
        raise HTTPException(404, "项目不存在")
    return rows[0]


def get_pattern(pattern_id):
    with db.connection() as c:
        row = c.execute(
            "SELECT project_id,style_code FROM patterns WHERE pattern_id=?", (pattern_id,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "图案不存在")
        return get_project(c, row["project_id"]), row["style_code"]


def product(key):
    if key not in PRODUCTS:
        raise HTTPException(404, "产品不存在")
    return PRODUCTS[key]


def detail(c, pid):
    return {
        "project": get_project(c, pid),
        "patterns": db.patterns(c, pid),
        "sources": db.sources(c, pid),
        "audits": db.audits(c, pid),
    }


def blocked(c, pid, action, reason):
    # Return a normal response so the transaction commits the declined attempt.
    db.audit(c, pid, action, reason)
    return JSONResponse({"code": "REDLINE_BLOCKED", "detail": reason}, status_code=400)


@api.get("/health")
def health():
    with db.connection() as c:
        count = c.execute("SELECT count(*) FROM projects").fetchone()[0]
    return {
        "status": "ok",
        "ai_ready": ai_image.ready(),
        "version": VERSION,
        "db_ready": True,
        "project_count": count,
        "preset_themes": list(PRESETS.values()),
        "products": PRODUCTS,
    }


@api.get("/presets")
def presets():
    return {"themes": list(PRESETS.values()), "products": PRODUCTS, "license_types": LICENSES}


@api.get("/projects")
def projects():
    with db.connection() as c:
        return db.projects(c)


def client_ip(request):
    from ipaddress import ip_address
    for value in (request.headers.get("x-real-ip", ""),
                  request.headers.get("x-forwarded-for", "").split(",")[-1]):
        try:
            return str(ip_address(value.strip()))
        except ValueError:
            continue
    return request.client.host


@api.post("/projects/generate", status_code=201)
def generate(form: Project, request: Request):
    name, note = form.theme_name, form.style_note or ""
    with db.connection() as c:
        reason = redline.violation((name, note, form.theme_key or ""))
        if reason:
            return blocked(c, None, "generate", reason)
        t = identify(name, form.theme_key, note)
        pid = uuid4().hex
        if (t["theme_key"] in PRESETS and name == t["theme_name"] and not note
                and (not form.palette or form.palette == t["palette"])
                and all((ai_image.PRESETS / f"{t['theme_key']}_{code}.jpg").exists() for code in ai_image.STYLES)):
            folder = data_dir() / pid
            folder.mkdir(exist_ok=True)
            (folder / "fallback").touch()
        else:
            ai_image.series(client_ip(request), pid, f"{name} {t['subtitle']} {note}", form.palette or t["palette"])
        db.create(c, t, pid, name, form.palette or t["palette"], note)
        return detail(c, pid)


@api.get("/projects/{pid}")
def project(pid: str):
    with db.connection() as c:
        return detail(c, pid)


@api.get("/projects/{pid}/sources")
def sources(pid: str):
    with db.connection() as c:
        get_project(c, pid)
        return db.sources(c, pid)


@api.post("/projects/{pid}/sources", status_code=201)
def add_source(pid: str, form: Source):
    row = form.model_dump()
    with db.connection() as c:
        get_project(c, pid)
        reason = redline.source_violation(row)
        if reason:
            return blocked(c, pid, "source", reason)
        row["ai_generated"] = row["license_type"] == LICENSES[2]
        db.add_source(c, pid, **row)
        db.audit(c, pid, "source")
        return db.sources(c, pid)[-1]


@api.get("/audits")
def audits():
    with db.connection() as c:
        return db.audits(c)


def download(content, media, name):
    return Response(
        content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


@api.get("/projects/{pid}/sources/export.{fmt}")
def export(pid: str, fmt: Literal["csv", "md", "pdf"]):
    with db.connection() as c:
        p = get_project(c, pid)
        rows = db.sources(c, pid)
    media = {"csv": "text/csv", "md": "text/markdown", "pdf": "application/pdf"}
    return download(provenance.export(p, rows, fmt), media[fmt], "sources." + fmt)


@api.get("/patterns/{pattern_id}/preview.png")
def preview(pattern_id: str):
    p, style = get_pattern(pattern_id)
    with printing:
        return Response(artwork.png(artwork.render(p, style), p), media_type="image/png")


@api.get("/patterns/{pattern_id}/artwork.svg")
def svg(pattern_id: str):
    p, style = get_pattern(pattern_id)
    if ai_image.source(p, style):
        return Response(artwork.render(p, style, svg=True), media_type="image/svg+xml")
    with db.connection() as c:
        row = c.execute("SELECT plate FROM patterns WHERE pattern_id=?", (pattern_id,)).fetchone()
    if row and row["plate"]:
        data = zlib.decompress(row["plate"])
    else:
        data = artwork.render(*get_pattern(pattern_id), svg=True)
    return Response(data, media_type="image/svg+xml")


@api.get("/patterns/{pattern_id}/products/{key}/screen.jpg")
@api.get("/patterns/{pattern_id}/products/{key}/sample.jpg")
@api.get("/patterns/{pattern_id}/products/{key}/preview.png")
@api.get("/patterns/{pattern_id}/products/{key}/mockup.png")
def proof(request: Request, pattern_id: str, key: str, guides: bool = False):
    spec = product(key)
    p, style = get_pattern(pattern_id)
    with printing:
        image = artwork.render(p, style, key)
        if request.url.path.endswith(("/mockup.png", "/sample.jpg")):
            image = prepress.mockup(image, key)
        elif guides:
            image = prepress.guides(image, spec)
        if request.url.path.endswith(".jpg"):
            image.thumbnail((1200, 1100))
            buf = BytesIO()
            image.save(buf, "JPEG", quality=91)
            return Response(buf.getvalue(), media_type="image/jpeg", headers={"Cache-Control":"public, max-age=86400"})
        return Response(artwork.png(image, p), media_type="image/png")


@api.get("/patterns/{pattern_id}/thumb.jpg")
def thumbnail(pattern_id: str):
    p, style = get_pattern(pattern_id)
    with printing:
        im = artwork.render(p, style)
        im.thumbnail((900, 620))
        buf = BytesIO()
        im.save(buf, "JPEG", quality=87)
        return Response(buf.getvalue(), media_type="image/jpeg", headers={"Cache-Control":"public, max-age=86400"})


@api.post("/patterns/{pattern_id}/products/{key}/render")
def render_photo(request: Request, pattern_id: str, key: str):
    product(key)
    p, style = get_pattern(pattern_id)
    dest = data_dir() / p["project_id"] / f"{style}-{key}.png"
    with ai_image.locks[hash(dest) % len(ai_image.locks)]:
        if not dest.exists():
            try:
                path = ai_image.source(p, style)
                if path:
                    reference = path.read_bytes()
                else:
                    buf = BytesIO()
                    artwork.render(p, style).save(buf, "JPEG", quality=92)
                    reference = buf.getvalue()
                photo = ai_image.photo(client_ip(request), key, reference)
                if photo is None:
                    return {"ready": False}
                dest.parent.mkdir(exist_ok=True)
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(prepress.photo_png(photo, p))
                tmp.replace(dest)
            except Exception:
                return {"ready": False}
    return {"ready": True}


@api.get("/patterns/{pattern_id}/products/{key}/photo.png")
def cached_photo(pattern_id: str, key: str):
    product(key)
    p, style = get_pattern(pattern_id)
    dest = data_dir() / p["project_id"] / f"{style}-{key}.png"
    if not dest.exists():
        raise HTTPException(404)
    return FileResponse(dest, media_type="image/png")


@api.get("/patterns/{pattern_id}/products/{key}/print.pdf")
def pdf(pattern_id: str, key: str):
    spec = product(key)
    p, style = get_pattern(pattern_id)
    with printing:
        data = prepress.print_pdf(artwork.render(p, style, key), spec, p["theme_name"])
    return download(data, "application/pdf", key + "-print.pdf")


@api.get("/patterns/{pattern_id}/bundle.zip")
def bundle(pattern_id: str):
    p, style = get_pattern(pattern_id)
    with db.connection() as c:
        rows = db.sources(c, p["project_id"])
    with printing:
        return download(prepress.bundle(p, style, rows), "application/zip", pattern_id + ".zip")


@asynccontextmanager
async def lifespan(app):
    artwork.font(24)
    db.init()
    yield


def create_app():
    app = FastAPI(
        title="墨以老街文创",
        version=VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(api)
    root = Path(os.getenv("FRONTEND_DIST_DIR", "./frontend")).resolve()

    def page(request: Request):
        name = request.url.path.strip("/") or "index.html"
        file = (root / name).resolve()
        if file.parent != root or not file.is_file():
            raise HTTPException(404)
        return FileResponse(file)

    if root.is_dir():
        for url in ("/", "/index.html", "/provenance.html", "/history.html"):
            app.add_api_route(url, page, methods=["GET", "HEAD"])
        for sub in ("css", "js"):
            if (root / sub).is_dir():
                app.mount("/" + sub, StaticFiles(directory=root / sub))
    return app


app = create_app()
