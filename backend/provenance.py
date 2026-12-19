"""A single register feeds the BOM CSV, Markdown and paginated vector editions."""

import csv
from html import escape
from io import StringIO

from .config import LABEL
from .ai_image import ENGINE, PRESETS
from .prepress import PDF, box

COLUMNS = ("编号", "素材名称", "类别", "来源出处", "许可证", "历史原貌核验", "AI 标识状态")


def image_origin(path, style):
    mode = "预置精选" if path.parent == PRESETS else "实时生成"
    return f"{ENGINE} · {mode} / {style}"


def rows(sources):
    for s in sources:
        yield (
            s["source_no"],
            s["name"],
            s["category"],
            s["source_origin"],
            s["license_type"],
            s["architecture_respect_note"],
            s["ai_label"],
        )


def wrap(value, width, font, size):
    line = ""
    length = 0
    for c in value:
        advance = font.getlength(c) * size / 96
        if length + advance > width:
            yield line
            line = ""
            length = 0
        length += advance
        line += c
    yield line


def register(title, records):
    doc = PDF(title)
    page = 0
    commands = []
    y = 0

    def finish():
        commands.append(doc.text(36, 32, 9, LABEL) + doc.text(773, 32, 9, f"{page:02}"))
        doc.page("/MediaBox " + box(0, 0, 297, 210), "\n".join(commands))
        commands.clear()

    widths = (46, 108, 73, 176, 107, 164, 100)
    for record in records:
        cells = [list(wrap(value, w - 12, doc.font, 9)) for w, value in zip(widths, record)]
        height = max(map(len, cells)) * 13 + 21
        if y - height < 55:
            if page:
                finish()
            page += 1
            commands.extend(
                [
                    "1 1 1 rg 0 0 842 596 re f .08 .21 .21 rg",
                    doc.text(34, 544, min(17, 765 / len(title)), title),
                    ".12 .28 .26 rg 34 493 774 30 re f 1 1 1 rg",
                ]
            )
            x = 34
            for width, name in zip(widths, COLUMNS):
                commands.append(doc.text(x + 6, 504, 10, name))
                x += width
            y = 493
        x = 34
        for w, lines in zip(widths, cells):
            commands.append(f".76 .79 .73 RG .4 w {x} {y - height} {w} {height} re S .10 .16 .15 rg")
            commands.extend(doc.text(x + 6, y - 20 - k * 13, 9, line) for k, line in enumerate(lines))
            x += w
        y -= height
    finish()
    return doc.finish()


def export(project, sources, fmt):
    title = project["theme_name"] + " · 素材来源登记表"
    records = rows(sources)
    if fmt == "pdf":
        return register(title, records)
    if fmt == "csv":
        buf = StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow(COLUMNS)
        for row in records:
            writer.writerow(["'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s for s in row])
        return buf.getvalue().encode("utf-8-sig")

    def cell(s):
        return escape(s).replace("\\", "\\\\").replace("|", "\\|").replace("[", "\\[")

    lines = [
        "# " + cell(title),
        "",
        LABEL,
        "",
        "| " + " | ".join(COLUMNS) + " |",
        "|" + "---|" * len(COLUMNS),
    ]
    lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in records)
    return ("\n".join(lines) + "\n").encode()
