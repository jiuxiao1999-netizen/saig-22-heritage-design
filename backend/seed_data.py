"""Historical references inform the geometry. No third-party pictures are imported."""

from .config import LICENSES, STYLES


def theme(key, name, era, features, palette, ref, english):
    return {
        "theme_key": key,
        "theme_name": name,
        "subtitle": features,
        "era": era,
        "architecture_era": era,
        "heritage_note": features,
        "architecture_notes": features,
        "original_features": features,
        "palette": palette,
        "recommended_palette": palette,
        "source_url": ref,
        "reference_url": ref,
        "english": english,
    }


PRESETS = {
    t["theme_key"]: t
    for t in (
        theme(
            "lihuangpi",
            "黎黄陂路",
            "近代汉口",
            "红砖洋房 · 拱廊铁艺 · 梧桐树影",
            "terracotta",
            "https://sw.wuhan.gov.cn/xwdt/mtbd/202210/t20221004_2052136.shtml",
            "LIHUANGPI ROAD",
        ),
        theme(
            "bagong",
            "巴公房子",
            "1910",
            "清水红砖 · 三角街角 · 穹顶拱窗",
            "ochre",
            "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml",
            "BAGONG HOUSE",
        ),
        theme(
            "jianghanguan",
            "江汉关",
            "1924",
            "花岗岩柱廊 · 四面钟楼 · 长江水纹",
            "indigo",
            "https://3g.wuhan.gov.cn/sy/kwh/202401/t20240122_2347703.shtml",
            "HANKOW CUSTOMS",
        ),
    )
}


def identify(name, key, note):
    for preset in PRESETS.values():
        if key == preset["theme_key"] or name == preset["theme_name"]:
            return preset
    combined = name + note
    is_tower = any(c in combined for c in ("塔", "楼"))
    features = [
        label
        for terms, label in [
            ("八角红砖塔", "八角红砖塔身"),
            ("穹顶檐口尖顶", "檐口穹顶"),
            ("江河湖水码头港渡", "水岸波纹"),
            ("树梧桐林叶绿", "梧桐剪影"),
            ("茶", "茶砖花饰"),
            ("钟", "钟盘刻度"),
            ("拱券窗", "拱窗"),
            ("砖墙里巷", "砖墙里分"),
            ("灯夜", "街灯夜色"),
        ]
        if any(c in combined for c in terms)
    ]
    base_label = "塔楼意象" if is_tower else "街屋连廊"
    return theme(
        "custom",
        name,
        "汉口街景意象",
        " · ".join([base_label, *features[:3]]) if features else "红砖街屋 · 拱窗连廊 · 铁艺阳台",
        "terracotta",
        "用户输入主题与风貌描述",
        "HANKOW LANDMARK" if is_tower else "HANKOW STREETS",
    )


def materials(t):
    yield (
        t["theme_name"] + "建筑轮廓",
        "建筑资料",
        t["source_url"] + "（仅参考事实，自绘轮廓）",
        LICENSES[0],
        False,
        t["subtitle"]
        + "。"
        + ("规则初筛通过 · 自定义意象非实测复原，商用前原貌待人工核验。" if t["theme_key"] == "custom" else "保留标志性比例和构件。"),
    )
    yield (
        "街巷装饰母纹",
        "矢量纹样",
        "墨以工作室 · 参数绘制的砖缝、叶脉、拱券及钟盘",
        LICENSES[0],
        False,
        "纹样仅作装饰，主体立面独立。",
    )
    for code, (name, title, desc) in STYLES.items():
        yield (
            t["theme_name"] + " · " + title,
            name,
            "墨以老街文创 · 本地程序绘制 / " + code,
            LICENSES[2],
            True,
            t["subtitle"] + "。" + desc,
        )
