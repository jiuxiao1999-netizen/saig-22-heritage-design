"""Hankow print series. The architectural plates occupy an 800 × 500 design grid."""

import base64
import math
import random
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import resvg_py
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, PngImagePlugin

from . import ai_image
from .config import LABEL, LICENSES, PALETTES, PRODUCTS, px
from .seed_data import PRESETS

NONE = "none"
SEAL = "#b73121"


@lru_cache(maxsize=100)
def font(size, display=False):
    paths = (
        [
            "/System/Library/Fonts/Supplemental/Songti.ttc",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
        ]
        if display
        else []
    ) + [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    ]
    for path in paths:
        if Path(path).is_file():
            return ImageFont.truetype(path, max(1, int(size)), index=2 if "CJK-" in path else 0)
    raise RuntimeError("需要中文字体，请安装 fonts-wqy-zenhei 或 fonts-noto-cjk。")


def path(d, fill=NONE, stroke=NONE, w=1):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'


def rect(x, y, w, h, fill, stroke=NONE, sw=1, r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def dot(x, y, r, fill, stroke=NONE, sw=1):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def group(body, tr="", opacity=1):
    return f'<g transform="{tr}" opacity="{opacity}">{body}</g>'


def repeat(body, n, dx=0, dy=0):
    return "".join(group(body, f"translate({i * dx} {i * dy})") for i in range(n))


def ref(name, x, y, s=1, angle=0):
    return f'<use xlink:href="#{name}" transform="translate({x} {y}) rotate({angle}) scale({s})"/>'


def dial(ink, paper, accent):
    ticks = "".join(
        group(
            path(f"M0 -30v{7 if i % 5 == 0 else 3}", NONE, ink, 2.5 if i % 5 == 0 else 1),
            f"rotate({6 * i})",
        )
        for i in range(60)
    )
    return (
        dot(0, 0, 38, paper, ink, 3)
        + dot(0, 0, 33, NONE, ink, 1.5)
        + ticks
        + path("M-16 -10L0 0L17 -16", NONE, ink, 3.5)
        + dot(0, 0, 4, accent, ink)
    )


def leaf(fill, vein):
    shape = "M0 33Q-8 20 -33 28L-28 17L-55 -2L-40 -8L-44 -23L-15 -13L-19 -32L-9 -29L0 -58L11 -29L18 -34L15 -13L45 -25L40 -8L55 -4L29 17L34 27Q12 22 0 33Z"
    return path(shape, fill, vein, 1.3) + path(
        "M-9 61Q2 34 0 -49M0 20L-39 -17M0 19L40 -18M0 22L43 -2M0 21L-44 -1M0 0L-13 -24M0 -1L13 -23M0 26L26 20M0 26L-24 21",
        NONE,
        vein,
        1.8,
    )


class Plate:
    def __init__(self, colors, line):
        self.ink, self.red, self.gold, self.green, self.paper, self.mid = colors
        self.line = line
        if line:
            self.gold = self.mid = self.red = self.paper
            self.green = self.ink

    def definitions(self):
        i, r, g, t, p = self.ink, self.red, self.gold, self.green, self.paper
        brick = rect(0, 0, 28, 14, r) + group(
            path("M0 0H28M0 7H28M14 0V7M0 7V14", NONE, i if self.line else p, 1.25),
            "",
            0.64 if self.line else 0.36,
        )
        hatch = rect(0, 0, 6, 6, p if self.line else t) + path("M0 6L6 0M-1 1L1 -1M5 7L7 5", NONE, i, 2)
        arch = "M-25 76V0A25 25 0 0 1 25 0V76Z"
        win = (
            path(arch, p, i, 2.8)
            + path("M-20 71V0A20 20 0 0 1 20 0V71Z", i)
            + path("M-18 4H17V67H-18Z", "url(#hatch)" if self.line else t)
            + path(
                "M-20 1H20M-21 31H21M0 -19V70M-18 -12L0 1L17 -12M-10 2V71M10 2V71M-21 52H20", NONE, p, 2.3
            )
            + rect(-30, 73, 60, 6, p, i, 2)
            + path("M-31 0A31 31 0 0 1 31 0", NONE, i, 2.3)
            + path("M-7 -34H7L5 -22H-5Z", g, i, 1.4)
        )
        iron = path("M0 24V0H15V24ZM1 9Q9 1 11 7T6 9M14 15Q6 23 4 17T9 15M1 12H14", NONE, i, 1.5)
        lamp = (
            path("M-8 0H8L5 -10H2L1 -94H-1L-3 -10H-5Z", i, i, 2)
            + path("M-7 -95L-12 -122L0 -138L12 -122L7 -95Z", g, i, 3)
            + path("M-13 -122H13M0 -143V-135M0 -122V-95M-9 -92H9M-5 -16H5", NONE, i, 3)
        )
        return (
            f'<pattern id="brick" patternUnits="userSpaceOnUse" width="28" height="14">{brick}</pattern>'
            f'<pattern id="hatch" patternUnits="userSpaceOnUse" width="6" height="6">{hatch}</pattern>'
            f'<g id="window">{win}</g><g id="rail">{iron}</g><g id="lamp">{lamp}</g>'
            f'<g id="leaf">{leaf(t, p)}</g><g id="goldleaf">{leaf(g, i)}</g>'
            f'<g id="clock">{dial(i, p, r)}</g>'
        )

    def cornice(self, x, y, w):
        i, p = self.ink, self.paper
        return (
            rect(x - 4, y, w + 8, 6, p, i, 2)
            + rect(x, y + 6, w, 4, i)
            + rect(x + 3, y + 10, w - 6, 7, p, i, 1.7)
            + group(repeat(rect(0, 0, 4, 5, i), int((w - 8) / 10), 10), f"translate({x + 6} {y + 10})")
        )

    def terrace(self, x, y, n):
        i, p = self.ink, self.paper
        return (
            rect(x, y, 15 * n, 24, p)
            + repeat(ref("rail", x, y), n, 15)
            + rect(x - 4, y + 24, n * 15 + 8, 6, p, i, 2)
            + path(f"M{x - 3} {y}h{15 * n + 6}M{x} {y + 31}h{15 * n}", NONE, i, 3)
        )

    def house(self, n):
        i, r, g, t, p, m = self.ink, self.red, self.gold, self.green, self.paper, self.mid
        w = 96 * n
        b = rect(0, 0, w, 270, "url(#brick)", i, 3)
        b += path(f"M-4 0L33 -47H{w - 33}L{w + 4} 0Z", "url(#hatch)", i, 3)
        b += repeat(rect(27, -66, 19, 40, r, i, 2) + rect(24, -70, 25, 6, p, i, 2), 2, w - 73)
        for y in (0, 129):
            b += self.cornice(0, y, w)
            for k in range(n):
                x = 48 + k * 96
                b += ref("window", x, y + 52, 1 if not y else 1.12)
                b += rect(k * 96, y + 17, 9, 113, p, i, 1.5) + rect(k * 96 - 2, y + 43, 14, 7, g, i, 1.5)
        b += self.terrace(4, 109, (w - 8) // 15)
        b += path(f"M{w / 2 - 75} 2l75 -66l75 66Z", m, i, 3)
        b += path(f"M{w / 2 - 57} -4l57 -48l57 48Z", p, i, 2)
        b += dot(w / 2, -21, 12, t, i, 2) + path(f"M{w / 2 - 10} -21h20m-10 -11v22", NONE, p, 2)
        return b

    def avenue(self, custom, seed):
        i, p = self.ink, self.paper
        if custom:
            body = ""
            for n, x, h in [(3, 4, 0.74 + seed % 8 / 32), (2, 578, 0.82), (3, 289, 1.05)]:
                body += group(self.house(n), f"translate({x} {483 - 270 * h}) scale(1 {h})")
        else:
            body = group(self.house(3), "translate(548 268) scale(.8 .8)")
            body += group(self.house(5), "translate(109 143) scale(1.08 1.26)")
            body += self.terrace(269, 383, 13)
            body += rect(263, 390, 15, 95, p, i, 2) + rect(457, 390, 15, 95, p, i, 2)
        body += ref("lamp", 59, 492, 1.18) + ref("lamp", 734, 491, 0.92)
        return body

    def corner(self):
        i, g, p = self.ink, self.gold, self.paper
        body = ""
        # Two receding wings converge on the turret. Each bay is scaled about the horizon.
        for side in [-1, 1]:
            wing = path("M0 122L331 234V446L0 484Z", "url(#brick)", i, 3)
            for y in [122, 213, 302, 391, 476]:
                end = round(y * 0.585 + 162)
                wing += path(f"M0 {y}L331 {end}v6L0 {y + 9}Z", p, i, 2)
            x = 5
            for j in range(7):
                s = 1 - x * 0.00126
                xx = x + 30 * s
                for y in [160, 250, 338, 425]:
                    wing += ref("window", xx, y + (390 - y) * xx * 0.00126, 0.62 * s)
                if j % 2 == 0:
                    wing += group(
                        self.terrace(-30, 0, 4),
                        f"translate({xx} {275 + (390 - 275) * xx * 0.00126}) scale({s} {s})",
                    )
                x += 61 * s
            if side == 1:
                wing += group(path("M0 127L331 238V446L0 484Z", i), "", 0.17)
            body += group(wing, f"translate({400 + side * 58} 0) scale({side} 1)")
        body += rect(332, 112, 136, 372, "url(#brick)", i, 3)
        body += path("M328 115C299 49 389 77 400 21C411 77 501 49 472 115Z", "url(#hatch)", i, 3)
        body += path(
            "M350 112Q338 80 400 35Q462 80 450 112M376 112Q368 80 400 35Q432 80 424 112M400 0V113",
            NONE,
            p if not self.line else i,
            2.7,
        )
        body += dot(400, 16, 6, g, i, 2)
        for y in [112, 204, 294, 385]:
            body += (
                self.cornice(327, y, 146)
                + ref("window", 370, y + 43, 0.68)
                + ref("window", 430, y + 43, 0.68)
            )
            if y in (204, 294):
                body += self.terrace(330, y + 68, 9)
        return body + ref("lamp", 152, 483, 0.93) + ref("lamp", 648, 483, 0.93)

    def customs(self):
        i, g, p, m = self.ink, self.gold, self.paper, self.mid
        b = rect(59, 262, 682, 221, m, i, 3) + rect(60, 413, 680, 65, "url(#brick)", i, 2)
        for x in range(92, 740, 68):
            b += rect(x - 21, 290, 42, 114, i, p, 2)
            b += path(f"M{x} 291v110m-21 -65h42m-42 30h42", NONE, p, 3)
            b += ref("window", x, 437, 0.58)
        for x in range(58, 744, 68):
            b += rect(x - 10, 293, 20, 114, p, i, 2) + rect(x - 14, 284, 28, 11, p, i, 2)
            b += path(f"M{x - 4} 296v110m8 0v-110", NONE, i, 1.6)
            b += rect(x - 14, 403, 28, 9, p, i, 2)
        b += self.cornice(46, 253, 708) + rect(46, 410, 708, 8, p, i, 2)
        b += rect(328, 70, 144, 184, m, i, 3)
        b += path("M321 72Q331 30 375 27L400 9L425 27Q469 30 479 72Z", "url(#hatch)", i, 3)
        b += path("M400 0V70M352 70Q354 36 400 20Q446 36 448 70", NONE, i, 3)
        for x in [333, 452]:
            b += rect(x, 87, 15, 163, p, i, 2) + rect(x - 4, 64, 23, 12, g, i, 2)
        b += self.cornice(319, 72, 162) + ref("clock", 400, 130, 1.07) + self.cornice(321, 174, 158)
        b += repeat(ref("window", 365, 208, 0.5), 3, 35)
        b += rect(340, 255, 120, 23, p, i, 2)
        b += repeat(rect(337, 417, 34, 61, i, p, 3), 3, 46)
        for j in range(3):
            b += rect(46 - j * 9, 478 + 6 * j, 708 + 18 * j, 6, p, i, 1.5)
        return b + ref("lamp", 23, 487, 0.9) + ref("lamp", 777, 487, 0.9)

    def watertower(self):
        i, r, g, t, p, m = self.ink, self.red, self.gold, self.green, self.paper, self.mid
        # Octagonal red-brick historic Hankow Water Tower (1909) elevation with flanking courtyard walls.
        b = rect(148, 396, 504, 88, "url(#brick)", i, 2.5)
        b += self.cornice(142, 392, 516)
        b += repeat(ref("window", 196, 424, 0.44), 2, 58) + repeat(ref("window", 546, 424, 0.44), 2, 58)
        # Main octagonal shaft (3 visible facets: left shadow, center front, right facet)
        b += rect(296, 138, 208, 346, "url(#brick)", i, 3)
        b += rect(296, 138, 42, 346, "url(#hatch)" if self.line else m, i, 2)
        b += rect(462, 138, 42, 346, "url(#hatch)" if self.line else m, i, 2)
        # Stepped horizontal belt courses & projecting eaves across 4 tiers
        for y in (138, 212, 286, 360):
            b += self.cornice(284, y, 232)
        # Arched windows on center and angled octagonal facets
        for y in (162, 236, 310):
            b += ref("window", 400, y, 0.56)
            b += ref("window", 317, y + 4, 0.34) + ref("window", 483, y + 4, 0.34)
        # Ground arched portal
        b += path("M362 484V418A38 38 0 0 1 438 418V484Z", i, p, 2.5)
        b += path("M370 484V420A30 30 0 0 1 430 420V484Z", t if not self.line else "url(#hatch)", p, 2)
        # Upper octagonal gallery & domed turret spire
        b += rect(316, 92, 168, 46, m if not self.line else p, i, 2.6)
        b += repeat(ref("window", 346, 102, 0.32), 4, 36)
        b += self.cornice(304, 88, 192)
        b += path("M314 88Q332 42 380 34L400 10L420 34Q468 42 486 88Z", "url(#hatch)" if self.line else t, i, 3)
        b += path("M400 2V88M354 88Q360 50 400 28Q440 50 446 88", NONE, i, 2.4)
        for j in range(3):
            b += rect(138 - j * 9, 480 + 5 * j, 524 + 18 * j, 5, p, i, 1.5)
        return b + ref("lamp", 112, 487, 0.85) + ref("lamp", 688, 487, 0.85)


def brocade(colors):
    i, r, g, t, p, _m = colors
    tile = rect(0, 0, 180, 180, i)
    tile += path(
        "M0 90L90 0L180 90L90 180ZM0 72L72 0M108 0L180 72M180 108L108 180M72 180L0 108", NONE, g, 2
    )
    tile += path("M42 119V91A48 48 0 0 1 138 91V119L90 161Z", t, p, 3)
    tile += path("M50 119V91A40 40 0 0 1 130 91V119L90 151Z", r, g, 3)
    tile += ref("clock", 90, 92, 0.83) + dot(90, 24, 6, g) + dot(90, 136, 4, g)
    for x, y in ((0, 0), (180, 0), (0, 180), (180, 180)):
        tile += dot(x, y, 46, r, g, 2) + ref("goldleaf", x, y, 0.68)
    for a in (0, 90, 180, 270):
        tile += group(
            path("M0 61l14 14l14 -14M0 69l14 14l6 -6M0 119l14 -14l14 14M0 111l14 -14l6 6", NONE, p, 2.5)
            + dot(13, 90, 5, t, g, 2),
            f"rotate({a} 90 90)",
        )
    return f'<pattern id="weave" patternUnits="userSpaceOnUse" width="180" height="180">{tile}</pattern>'


def compose(project, style, width, height, margin):
    key = project["theme_key"]
    name = project["theme_name"]
    colors = PALETTES[project["palette"]]
    i, r, g, t, p, m = colors
    line = style == "linework"
    tile = style == "tile"
    plate = Plate(colors, line)
    seed = sum((n + 1) * ord(c) for n, c in enumerate(name + project["style_note"]))
    rnd = random.Random(seed)
    H = 1200 * height / width
    tall = H > 1100
    inset = margin * 1200 / width + 12
    ybase = H * 0.78 if tall else min(H - 164, H - inset - 88)
    scale = 0.71 if tile else (1.13 if tall else 1.01)
    if not tile and not tall and inset > 100:
        scale = 0.94  # Extra headroom on the small rounded magnet.
    body = rect(0, 0, 1200, H, p)
    texts = []
    meta = PRESETS.get(key, {})
    english = meta.get("english", "HANKOW STREETS")
    year = {"lihuangpi": "江 岸", "bagong": "1910", "jianghanguan": "1924"}.get(key, name[:2])
    water = key == "jianghanguan" or "水岸" in project["subtitle"]
    night = "夜色" in project["subtitle"]
    if key == "jianghanguan":
        architecture = plate.customs()
    elif key == "bagong":
        architecture = plate.corner()
    elif key == "custom" and any(c in (name + project.get("style_note", "")) for c in ("塔", "楼")):
        architecture = plate.watertower()
    else:
        architecture = plate.avenue(key == "custom", seed)
    if tile:
        body += rect(0, 0, 1200, H, "url(#weave)")
        cy = H / 2
        top = cy - (387 if tall else 308)
        bottom = cy + (357 if tall else 249)
        cartouche = f"M247 {top + 125}Q314 {top + 125} 326 {top + 64}H420Q600 {top - 54} 780 {top + 64}H874Q886 {top + 125} 953 {top + 125}V{bottom - 68}Q883 {bottom - 62} 874 {bottom}H326Q317 {bottom - 62} 247 {bottom - 68}Z"
        for col, sw in ((i, 32), (g, 23), (i, 16), (r, 7)):
            body += path(cartouche, p, col, sw)
        ybase = bottom - 22
        if tall:
            scale = 0.8
        ty = top + 85
        title_size = min(58, 390 / len(name))
        texts += [(600, ty, title_size, name, i, True, "mm"), (600, ty + 48, 18, english, i, False, "mm")]
        body += path(f"M375 {ty + 49}h73m304 0h73", NONE, r, 3)
        body += dot(600, ybase - 170, 151, g)
        for a in (-1, 1):
            body += ref("leaf", 600 + 253 * a, ty + 132, 0.63, 32 * a)
            body += ref("goldleaf", 600 + 193 * a, ty + 181, 0.42, 50 * a)
        if "茶砖" in project["subtitle"]:
            body += rect(531, ty + 66, 138, 29, i, g, 2, 5)
            texts.append((600, ty + 80, 17, "汉 口 砖 茶", p, False, "mm"))
    else:
        if not line:
            body += rect(0, 0, 1200, H, i if night else p)
            body += dot(815, ybase - 317, 254, g)
            if night:
                body += dot(1200 - inset - 91, inset + 93, 82, p)
            body += path(
                f"M0 {ybase - 214}Q218 {ybase - 310} 484 {ybase - 118}T1200 {ybase - 335}V{H}H0Z", m
            )
            body += path(
                f"M0 {ybase - 170}Q160 {ybase - 278} 540 {ybase - 70}T1200 {ybase - 202}V{H}H0Z", t
            )
            body += path(f"M0 {ybase - 29}Q460 {ybase - 88} 1200 {ybase - 55}V{H}H0Z", i)
        else:
            cx, cy = 782, ybase - 300
            for a in range(0, 360, 3):
                ray = path(f"M0 -104v-{rnd.randint(72, 146)}", NONE, i, 1.2)
                body += group(ray, f"translate({cx} {cy}) rotate({a})", 0.39)
            body += dot(cx, cy, 92, p, i, 2)
            for k in range(-84, 86, 6):
                dx = math.sqrt(86**2 - k**2)
                body += path(f"M{cx - dx} {cy + k}h{2 * dx}", NONE, SEAL, 2.6)
        # Hills, riverbank buildings and engraved cloud banks.
        for x in range(0 if not line else 105, 1200 if not line else 1080, 24):
            h = rnd.randint(48, 133)
            body += group(
                rect(x, ybase - h, 24, h, "url(#hatch)" if line else i)
                + path(f"M{x} {ybase - h}l12 -11l12 11Z", i),
                "",
                0.48 if line else 0.78,
            )
        for x, y, sz in [(412, ybase - 367, 0.83), (469, ybase - 405, 0.46), (938, ybase - 259, 0.92)]:
            body += group(
                path("M0 0Q21 -7 32 7Q43 -11 71 -14Q45 -1 35 18L44 22L31 20L23 23L27 16Q20 4 0 0Z", i),
                f"translate({x} {y}) scale({sz})",
            )
        for x, y, s in [(825, ybase - 370, 1), (251, ybase - 305, 0.66)]:
            body += group(
                path(
                    "M0 0H159Q169 0 169 -10Q169 -21 148 -20Q135 -49 103 -32Q61 -68 52 -13H14Q-1 -12 0 0Z",
                    p,
                    i if line else NONE,
                    1.6,
                )
                + path("M21 7H182M77 13H122", NONE, i if line else p, 2),
                f"translate({x} {y}) scale({s})",
            )
        ty = inset + (150 if tall else 46)
        tx = inset + 28
        title_size = min(78, 388 / len(name))
        title_color = p if night and not line else i
        texts += [
            (tx, ty, title_size, name, title_color, True, "lm"),
            (tx + 3, ty + 59, 21, english, title_color, False, "lm"),
        ]
        body += rect(tx + 3, ty + 94, 66, 5, SEAL)
        if line:
            body += rect(1200 - inset - 95, inset + 27, 71, 74, SEAL, NONE, 0, 5)
            body += rect(1200 - inset - 90, inset + 32, 61, 64, NONE, p, 2, 4)
            stamp = name[:4] if len(name) >= 4 else name[:3] + "印"
            for n, c in enumerate(stamp):
                texts.append(
                    (1200 - inset - 73 + 27 * (n % 2), inset + 49 + 28 * (n // 2), 25, c, p, True, "mm")
                )
        else:
            sx, sy = 1200 - inset - 91, inset + 93
            postmark = dot(0, 0, 75, NONE, i, 4) + dot(0, 0, 67, NONE, i, 1.6)
            postmark += repeat(path("M-46 -25H46", NONE, i, 2), 2, 0, 50)
            postmark += repeat(path("M53 11q16 -10 32 0t32 0t32 0", NONE, i, 2.6), 3, 0, 12)
            body += group(postmark, f"translate({sx} {sy})", 0.86)
            texts += [
                (sx, sy, 30, year, i, True, "mm"),
                (sx, sy - 42, 15, "HANKOW", i, False, "mm"),
                (sx, sy + 41, 15, "万里茶道" if key == "bagong" else "江岸留影", i, False, "mm"),
            ]
    ox, oy = 600 - 400 * scale, ybase - 500 * scale
    body += group(architecture, f"translate({ox} {oy}) scale({scale})")
    if key == "custom" and "钟盘" in project["subtitle"]:
        body += ref("clock", ox + 433 * scale, oy + 178 * scale, 0.50 * scale)
    if key == "custom" and "茶砖" in project["subtitle"] and not tile:
        body += rect(ox + 349 * scale, oy + 319 * scale, 165 * scale, 34 * scale, i, p, 2, 4)
        texts.append((ox + 431 * scale, oy + 336 * scale, 19 * scale, "汉 口 砖 茶", p, False, "mm"))
    if key == "jianghanguan":
        texts.append((600, oy + 266 * scale, 16 * scale, "江  汉  关", i, True, "mm"))
    if key == "lihuangpi":
        body += rect(ox + 37 * scale, oy + 382 * scale, 108 * scale, 32 * scale, i, p, 2, 4)
        texts.append((ox + 91 * scale, oy + 398 * scale, 18 * scale, "黎黄陂路", p, False, "mm"))
    for n in range(4):
        step = (399 + n * 7) * scale
        body += rect(
            600 - step, ybase + scale * (n * 5 - 15), step * 2, 5 * scale, p if line or tile else m, i, 1.2
        )
    if not tile:
        for j in range(47):
            x = rnd.randrange(130, 972)
            y = ybase + rnd.randrange(8, 45 if not tall else 132)
            body += group(
                path(
                    f"M{x} {y}" + ("q12 -7 24 0t24 0t24 0" if water else f"h{rnd.randint(5, 92)}"),
                    NONE,
                    i if line else g,
                    1.3 if line else 2,
                ),
                "",
                0.7,
            )
        for side in [-1, 1]:
            x = 600 + side * 496
            trunk = path(
                "M0 0Q-18 -140 6 -195L-55 -281L-25 -264L7 -221L34 -368L19 -247L82 -326L27 -222Q3 -167 24 0Z",
                i,
            )
            for n in range(24):
                dx = rnd.randint(-80, 85)
                dy = rnd.randint(-335, -204)
                trunk += ref(
                    "leaf" if n % 3 else "goldleaf", dx, dy, rnd.uniform(0.45, 0.98), rnd.randint(-90, 90)
                )
            body += group(trunk, f"translate({x} {ybase + 2}) scale({side * 0.78} .88)")
        if line:
            for k in (0, 7):
                b = inset - 25 + k
                body += rect(b, b, 1200 - 2 * b, H - 2 * b, NONE, i, 3 if k == 0 else 1.4)
            for x in (inset - 22, 1222 - inset):
                for y in (inset - 22, H - inset + 22):
                    body += group(rect(-8, -8, 16, 16, p, i, 2), f"translate({x} {y}) rotate(45)") + dot(
                        x, y, 3, i
                    )
        texts.append(
            (
                inset + 20,
                H - inset - 16,
                19,
                "H A N K O W    /    江 岸 印 记",
                i if line else p,
                False,
                "lm",
            )
        )
    defs = plate.definitions() + (brocade(colors) if tile else "")
    art = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 1200 {H}" stroke-linejoin="round">'
        f"<title>{escape(name)} · {LABEL}</title><defs>{defs}</defs>{body}"
    )
    return art, texts


def badge_box(size, margin):
    w, h = size
    fs = round(w * 0.020)
    span = math.ceil(font(fs).getlength(LABEL)) + fs * 2
    right = w - margin - round(w * 0.012)
    bottom = h - margin - round(w * 0.012)
    return (right - span, bottom - 2 * fs, right, bottom), fs


def badge(image, margin):
    box, fs = badge_box(image.size, margin)
    crop = image.crop(box)
    glass = Image.blend(
        crop.filter(ImageFilter.GaussianBlur(fs * 0.24)), Image.new("RGB", crop.size, "#fff9e9"), 0.89
    )
    d = ImageDraw.Draw(glass)
    d.text((crop.width / 2, fs), LABEL, font=font(fs), anchor="mm", fill="#243531")
    mask = Image.new("L", (crop.width * 2, crop.height * 2))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), fs * 2, 255)
    mask = mask.resize(crop.size, Image.Resampling.LANCZOS)
    image.paste(glass, box, mask)


def render(project, style, key=None, svg=False):
    if key:
        spec = PRODUCTS[key]
        width, height = spec["width_px"], spec["height_px"]
        margin = px(spec["bleed_mm"] + spec["safe_mm"])
    else:
        width, height, margin = 1800, 1240, 84
    path = ai_image.source(project, style)
    if path:
        with Image.open(path) as raw:
            original = raw.convert("RGB")
        size = (width, height)
        if key == "tote_bag":
            image = ImageOps.fit(original, size).filter(ImageFilter.GaussianBlur(width / 24))
            image = Image.blend(image, Image.new("RGB", size, "#fff4df"), .75)
            inset = ImageOps.contain(original, (width - 2 * margin, height - 2 * margin), Image.Resampling.LANCZOS)
            image.paste(inset, ((width - inset.width)//2, (height - inset.height)//2))
        else:
            image = ImageOps.fit(original, size, Image.Resampling.LANCZOS)
        badge(image, margin)
        if svg:
            encoded = base64.b64encode(png(image, project)).decode()
            return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
                    f'<title>{escape(project["theme_name"])} · {LABEL}</title>'
                    f'<image width="{width}" height="{height}" href="data:image/png;base64,{encoded}"/></svg>').encode()
        return image
    art, texts = compose(project, style, width, height, margin)
    ratio = width / 1200
    if svg:
        (x, y, r, b), fs = badge_box((width, height), margin)
        art += group(rect(x, y, r - x, b - y, "#fff9e9", r=fs), f"scale({1 / ratio})", 0.9)
        texts.append(((x + r) / 2 / ratio, (y + b) / 2 / ratio, fs / ratio, LABEL, "#243531", False, "mm"))
        for x, y, size, value, color, display, anchor in texts:
            align = "middle" if anchor == "mm" else "start"
            family = "serif" if display else "sans-serif"
            art += f'<text x="{x}" y="{y}" text-anchor="{align}" dominant-baseline="central" font-family="{family}" font-size="{size}" fill="{color}">{escape(value)}</text>'
        return (art + "</svg>").encode()
    raw = resvg_py.svg_to_bytes(svg_string=art + "</svg>", skip_system_fonts=True)
    image = Image.open(BytesIO(raw)).convert("RGB")
    draw = ImageDraw.Draw(image)
    for x, y, size, value, color, display, anchor in texts:
        draw.text(
            (x * ratio, y * ratio),
            value,
            font=font(round(size * ratio), display),
            anchor=anchor,
            fill=color,
        )
    badge(image, margin)
    return image


def png(image, project):
    info = PngImagePlugin.PngInfo()
    for k, v in {
        "AI-Generated": "true",
        "Respect-Architecture": "true",
        "AIGC-Label": LABEL,
        "Heritage-Theme": project["theme_name"],
        "License": LICENSES[2],
    }.items():
        # PNG tEXt is Latin-1 only. Preserve both ASCII escapes and native Unicode iTXt.
        if not v.isascii():
            info.add_text(k, v.encode("ascii", "backslashreplace").decode())
            info.add_itxt(k, v)
        else:
            info.add_text(k, v)
    buf = BytesIO()
    image.save(buf, "PNG", pnginfo=info, dpi=(300, 300), compress_level=3)
    return buf.getvalue()
