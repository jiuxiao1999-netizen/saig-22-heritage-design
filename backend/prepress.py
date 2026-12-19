"""Millimetre-accurate PDF writer and proofing overlays."""

import zlib
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFilter

from . import artwork
from .config import LABEL, PRODUCTS, px

PT = 72 / 25.4


def box(x, y, w, h):
    return "[" + " ".join(f"{v * PT:.2f}" if v else "0" for v in (x, y, x + w, y + h)) + "]"


def unicode_pdf(value):
    return "<FEFF" + value.encode("utf-16-be").hex().upper() + ">"


def stream(header, data):
    return f"<< {header} /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"


class PDF:
    """Vector glyph forms are stored once per document, independent of viewer fonts."""

    def __init__(self, title):
        self.objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"",
            (
                f"<< /Title {unicode_pdf(title)} /Creator {unicode_pdf(LABEL)} "
                "/Keywords (AIGC-Labeled; Print-Ready; Bleed-Verified) "
                f"/Subject {unicode_pdf(LABEL)} /AI-Generated (true) >>"
            ).encode(),
        ]
        self.pages = []
        self.glyphs = {}
        self.font = artwork.font(96)

    def add(self, data):
        self.objects.append(data)
        return len(self.objects)

    def glyph(self, char):
        if char not in self.glyphs:
            # Trace the exposed edges of a high-resolution CJK mask. Horizontal and
            # vertical runs become straight segments, with holes filled even-odd.
            bw = self.font.getmask(char, mode="1")
            w, h = bw.size
            edges = {}
            for y in range(h):
                for x in range(w):
                    k = y * w + x
                    if not bw[k]:
                        continue
                    if y == 0 or not bw[k - w]:
                        edges.setdefault((x, y), []).append((x + 1, y))
                    if x == w - 1 or not bw[k + 1]:
                        edges.setdefault((x + 1, y), []).append((x + 1, y + 1))
                    if y == h - 1 or not bw[k + w]:
                        edges.setdefault((x + 1, y + 1), []).append((x, y + 1))
                    if x == 0 or not bw[k - 1]:
                        edges.setdefault((x, y + 1), []).append((x, y))
            path = []
            while edges:
                start = pt = next(iter(edges))
                path.append(f"{pt[0]} {pt[1]} m")
                direction = None
                while True:
                    nxt = edges[pt].pop()
                    if not edges[pt]:
                        del edges[pt]
                    d = nxt[0] - pt[0], nxt[1] - pt[1]
                    if direction and d != direction:
                        path.append(f"{pt[0]} {pt[1]} l")
                    direction, pt = d, nxt
                    if pt == start:
                        break
                path.append("h")
            path.append("f*")
            form = self.add(
                stream(
                    f"/Type /XObject /Subtype /Form /BBox [0 0 {w} {h}] /Resources << >> /Filter /FlateDecode",
                    zlib.compress(" ".join(path).encode()),
                )
            )
            self.glyphs[char] = (form, self.font.getbbox(char, anchor="ls"))
        return self.glyphs[char]

    def text(self, x, y, size, value):
        cmds = [f"/Span << /ActualText {unicode_pdf(value)} >> BDC"]
        s = size / 96
        for char in value:
            if not char.isspace():
                gid, (left, top, _, _) = self.glyph(char)
                cmds.append(f"q {s:.7f} 0 0 {-s:.7f} {x + s * left:.4f} {y - s * top:.4f} cm /G{gid} Do Q")
            x += s * self.font.getlength(char)
        return "\n".join(cmds + ["EMC"])

    def page(self, boxes, commands, extra=""):
        refs = " ".join(f"/G{n} {n} 0 R" for n, _ in self.glyphs.values())
        content = self.add(stream("", commands.encode("ascii")))
        self.pages.append(
            self.add(
                (
                    f"<< /Type /Page /Parent 2 0 R {boxes} /Contents {content} 0 R "
                    f"/Resources << /XObject << {extra} {refs} >> >> >>"
                ).encode()
            )
        )

    def finish(self):
        kids = " ".join(f"{n} 0 R" for n in self.pages)
        self.objects[1] = f"<< /Type /Pages /Count {len(self.pages)} /Kids [{kids}] >>".encode()
        buf = BytesIO()
        buf.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for n, data in enumerate(self.objects, 1):
            offsets.append(buf.tell())
            buf.write(f"{n} 0 obj\n".encode() + data + b"\nendobj\n")
        start = buf.tell()
        buf.write(f"xref\n0 {len(offsets) + 1}\n0000000000 65535 f \n".encode())
        for off in offsets:
            buf.write(f"{off:010d} 00000 n \n".encode())
        buf.write(
            f"trailer\n<< /Size {len(offsets) + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        )
        return buf.getvalue()


def print_pdf(image, spec, title):
    w, h = spec["total_width_mm"], spec["total_height_mm"]
    b = spec["bleed_mm"]
    tw, th = spec["width_mm"], spec["height_mm"]
    mw, mh = w + 20, h + 20
    doc = PDF(title + " · " + spec["name"])
    boxes = f"/MediaBox {box(0, 0, mw, mh)} /BleedBox {box(10, 10, w, h)} /TrimBox {box(10 + b, 10 + b, tw, th)}"
    img = doc.add(
        stream(
            f"/Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
            "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode",
            zlib.compress(image.tobytes(), 3),
        )
    )
    marks = [
        f"q {PT:.9f} 0 0 {PT:.9f} 0 0 cm",
        f"q {w} 0 0 {h} 10 10 cm /Artwork Do Q",
        "0 0 0 1 K 0.11 w",
        "% Crop Marks",
    ]
    for x, x0 in ((10 + b, 2), (mw - 10 - b, mw - 8)):
        for y, y0 in ((10 + b, 2), (mh - 10 - b, mh - 8)):
            marks.append(f"{x} {y0} m {x} {y0 + 6} l S\n{x0} {y} m {x0 + 6} {y} l S")
    marks += ["% Registration Marks", "1 1 1 1 K"]
    for x, y in [(5, mh / 2), (mw - 5, mh / 2), (mw / 2, 5), (mw / 2, mh - 5)]:
        marks.append(
            f"q 1 0 0 1 {x} {y} cm -3 0 m 3 0 l S 0 -3 m 0 3 l S "
            "2 0 m 2 1.105 1.105 2 0 2 c -1.105 2 -2 1.105 -2 0 c "
            "-2 -1.105 -1.105 -2 0 -2 c 1.105 -2 2 -1.105 2 0 c S Q"
        )
    marks += ["% CMYK", "0 0 0 1 k"]
    for n, color in enumerate(["1 0 0 0", "0 1 0 0", "0 0 1 0", "0 0 0 1", "0 0 0 .7", "0 0 0 .35"]):
        marks.append(f"{color} k {18 + 4 * n} {mh - 7} 4 4 re f")
    marks += [
        "0 0 0 1 k",
        doc.text(10, 5.8, 1.85, f"{spec['name']}   {tw} × {th} mm"),
        doc.text(10, 2.7, 1.75, f"出血 {b} mm   安全区 {spec['safe_mm']} mm   300 DPI"),
        doc.text(mw / 2 + 5, 5.8, 1.75, LABEL),
        doc.text(mw / 2 + 5, 2.7, min(1.7, (mw / 2 - 10) / len(spec["craft"])), spec["craft"]),
        "Q",
    ]
    doc.page(boxes, "\n".join(marks), f"/Artwork {img} 0 R")
    return doc.finish()


def guides(image, spec):
    d = ImageDraw.Draw(image, "RGBA")
    w, h = image.size
    b, s = px(spec["bleed_mm"]), px(spec["bleed_mm"] + spec["safe_mm"])
    sw = max(3, round(w / 320))
    red, cyan, green = "#f44048df", "#00b9e7f0", "#17aa61f0"
    for k, c in ((0, red), (b, cyan)):
        d.rectangle((k, k, w - k - 1, h - k - 1), outline=c, width=sw)
    for x in range(s, w - s, sw * 7):
        for y in (s, h - s):
            d.line((x, y, min(w - s, x + sw * 4), y), green, sw)
    for y in range(s, h - s, sw * 7):
        for x in (s, w - s):
            d.line((x, y, x, min(h - s, y + sw * 4)), green, sw)
    for x in range(0, spec["width_mm"] + 1, 5):
        d.line((b + px(x), b, b + px(x), b - sw * (4 if x % 10 else 7)), cyan, max(1, sw // 2))
    for y in range(0, spec["height_mm"] + 1, 5):
        d.line((b, b + px(y), b - sw * (4 if y % 10 else 7), b + px(y)), cyan, max(1, sw // 2))
    fs = round(w * 0.021)
    message = f"出血 {spec['bleed_mm']} mm    成品 {spec['width_mm']} × {spec['height_mm']} mm    安全区 {spec['safe_mm']} mm"
    d.rounded_rectangle((w * 0.2, s - fs * 0.73, w * 0.8, s + fs * 0.73), fs, "#122628e6")
    d.text((w / 2, s), message, "white", font=artwork.font(fs), anchor="mm")
    return image


def mockup(image, key):
    # Product silhouette on a warm neutral ground, with the bleed physically trimmed.
    spec = PRODUCTS[key]
    b = px(spec["bleed_mm"])
    art = image.crop((b, b, image.width - b, image.height - b))
    stage = Image.new("RGB", (1600, 1200), "#e1d7c4")
    bag = key == "tote_bag"
    magnet = key == "magnet"
    art.thumbnail((690, 765) if bag else ((800, 650) if magnet else (1180, 840)), Image.Resampling.LANCZOS)
    w, h = art.size
    x, y = (1600 - w) // 2, 345 if bag else (1160 - h) // 2
    layer = Image.new("RGBA", stage.size)
    d = ImageDraw.Draw(layer)
    if bag:
        for a, color in [(0, "#ac9073"), (5, "#f6e8ce")]:
            d.arc((x + 159, 62 + a, x + w - 159, 650 + a), 180, 360, fill=color, width=62 - a)
        d.rounded_rectangle((x - 28, y - 23, x + w + 28, y + h + 22), 20, "#efe1c5", "#bca88b", 4)
        for offset in (9, 16):
            d.line(
                (
                    x - offset,
                    y - 20,
                    x - offset,
                    y + h + 5,
                    x + w + offset,
                    y + h + 5,
                    x + w + offset,
                    y - 20,
                ),
                "#b7a686",
                2,
            )
    mask = Image.new("L", art.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 55 if magnet else 3, 255)
    if magnet:
        d.rounded_rectangle((x - 8, y - 6, x + w + 8, y + h + 16), 62, "#5a5045")
    layer.paste(art, (x, y), mask)
    if magnet:
        d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 55, outline="#ffeece", width=6)
    layer = layer.rotate(0 if bag else -7, resample=Image.Resampling.BICUBIC)
    stage.paste(
        "#59472e",
        (18, 33, 1618, 1233),
        layer.getchannel("A").filter(ImageFilter.GaussianBlur(30)).point(lambda v: v * 0.55),
    )
    stage.paste(layer, mask=layer.getchannel("A"))
    artwork.badge(stage, 26)
    return stage


def bundle(project, style, sources):
    from .provenance import export

    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED, compresslevel=1) as z:
        for key, spec in PRODUCTS.items():
            image = artwork.render(project, style, key)
            z.writestr(key + "/preview.png", artwork.png(image, project))
            z.writestr(key + "/print.pdf", print_pdf(image, spec, project["theme_name"]))
            image.close()
        for fmt in ("csv", "md", "pdf"):
            z.writestr("sources." + fmt, export(project, sources, fmt))
    return buf.getvalue()


def photo_png(image, project):
    artwork.badge(image, round(image.width * .025))
    return artwork.png(image, project)
