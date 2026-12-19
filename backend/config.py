import os
from pathlib import Path

VERSION = "1.0.0"
LABEL = "AI 辅助生成 · 墨以老街文创"
LICENSES = ("自有原创", "公有领域 (CC0/PD)", "AI辅助生成(已加标识)", "开源协议 (Apache-2.0/MIT/SIL-OFL)")
PALETTES = {
    # ink, masonry, sunlight, foliage, paper, midtone
    "terracotta": ("#193d42", "#c44f32", "#f4b654", "#41837a", "#fff1d5", "#e79a63"),
    "celadon": ("#103d40", "#327669", "#edac51", "#89b696", "#fff2d3", "#cf7548"),
    "indigo": ("#182f50", "#285887", "#ec9251", "#52a5a4", "#fcf0d6", "#96b7c5"),
    "ochre": ("#42322e", "#ac592d", "#eaa02d", "#697955", "#fff1cd", "#d69952"),
}
STYLES = {
    "linework": ("版画建筑线描", "檐下拾光", "以刀刻排线、砖缝和双线框细描立面，朱印落款。"),
    "tile": ("几何纹样拼贴", "花窗织锦", "将拱券、砖纹、梧桐与钟盘编入四方连续纹，围合建筑徽章。"),
    "colorblock": ("现代色块插画", "江城日暮", "以夕照、飞燕和冷暖平涂表现街巷纵深，叠印纪念邮戳。"),
}


def data_dir():
    return Path(os.getenv("HERITAGE_DATA_DIR", "./data"))


def px(mm):
    return round(mm * 300 / 25.4)


def product(key, name, width, height, bleed, safe, craft):
    w, h = width + bleed * 2, height + bleed * 2
    return {
        "product_key": key,
        "product_name": name,
        "name": name,
        "width_mm": width,
        "height_mm": height,
        "trim_width_mm": width,
        "trim_height_mm": height,
        "bleed_mm": bleed,
        "safe_mm": safe,
        "safe_margin_mm": safe,
        "bleed_width_mm": w,
        "bleed_height_mm": h,
        "total_width_mm": w,
        "total_height_mm": h,
        "width_px": px(w),
        "height_px": px(h),
        "pixel_width": px(w),
        "pixel_height": px(h),
        "dpi": 300,
        "craft": craft,
        "process_note": craft,
    }


PRODUCTS = {
    s["product_key"]: s
    for s in (
        product("postcard", "明信片", 148, 100, 3, 5, "300g 艺术特种纸 · 正面四色印刷，背面留写"),
        product("tote_bag", "帆布袋", 320, 360, 5, 15, "12 安纯棉帆布 · 数码直喷，避开车缝线"),
        product("magnet", "冰箱贴", 70, 50, 3, 4, "烤漆/亚克力磁吸 · 圆角模切，图文保持在安全区内"),
    )
}
