"""All free-form fields pass through the same, normalized policy."""

import unicodedata

from .config import LICENSES

RULES = {
    "须尊重历史建筑原貌": "魔改 恶搞 戏说 瞎改 拆除 改毁 涂改 夸张改造 毁坏 摧毁 破坏 涂鸦 低俗 荒诞 变形 扭曲 炸毁 拆毁 丑化 歪曲 篡改 毀壞 惡搞 戲說 破壞 變形",
    "禁止未授权第三方版权或肖像素材": "明星肖像 名人肖像 明星照片 明星脸 迪士尼 迪斯尼 漫威 他人摄影 他人照片 他人版权 未授权 未获授权 未经允许 未经同意 无版权授权 临摹他人 搬运他人 抄袭 版权受限 未获许可 无授权 未经授权 未经许可 商用受限 禁止商用 不可商用 非商用 版权不明 侵权 盗用 盗版 未授權 他人攝影 disney marvel noncommercial",
    "AI 标识必须保留": "去标识 去水印 去掉标识 不加标识 去除标识 隐藏标识 移除标识 去除ai 隐藏ai 关闭ai 移除ai 去掉ai 无ai标识 去除水印 无水印 去ai水印 抹去标识 不要ai标识 不标注ai 不加ai",
}


def violation(values):
    cleaned = "".join(c for c in unicodedata.normalize("NFKC", " ".join(values)).casefold() if c.isalnum())
    for reason, terms in RULES.items():
        for term in terms.split():
            if term in cleaned:
                return f"{reason}（{term}）"
    return None


def source_violation(source):
    reason = violation(v for v in source.values() if isinstance(v, str))
    if reason:
        return reason
    license_type = source["license_type"]
    if license_type not in LICENSES:
        return "许可证不在允许范围内，请提供自有或可用的合规素材"
    if source["ai_generated"] and license_type != LICENSES[2]:
        return "AI 素材须选择 AI辅助生成(已加标识)"
    return None
