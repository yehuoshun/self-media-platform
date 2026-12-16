"""平台发布规则表。

**当前只接三家：B站 / 小红书 / 抖音**（boss 2026-12-16 明确范围）。
其余平台（视频号、快手、知乎、YouTube、X、Instagram、Threads）的规则曾在第一版，
已按范围收窄移除；要加回来照下面的结构补一项 + 补 tests + 在 docs/borrow-notes.md 写依据。

字段含义（与 mdldm-maitian 插件 bundle.js 的 PLATFORMS 结构对齐）：
  fields[字段] = {min, max, verified, source}
  maxTopics      话题数上限（None = 不校验）
  linksAllowed   正文/简介里能否放外链
  utmRequired    放链接时是否要求带 utm_campaign
  banTrafficBait 是否禁引流话术（微信/私信/去主页领…）
  banForeignAiNames 是否禁海外模型厂商名
  manual         国内平台：填好就停，最后一下由人点
  coverKeys      该平台接受的封面比例，第一个是首选

source 三档，决定命中时报 ❌ 还是 ⚠️：
  maitian-skill  麦田 skills/maitian-publish/SKILL.md 原文写明       → verified=True
  maitian-mock   从麦田测试里的 PLATFORMS mock 反推（真实规则在闭源插件里）→ verified=True
  platform       平台公开限制，本仓尚未复核                        → verified=False，只报 ⚠️

没把握的数字一律写 verified=False，宁可提醒一句，也不替平台下判决。
"""

PLATFORMS = {
    "bilibili": {
        "name": "B站",
        "manual": True,
        "fields": {
            "title": {"max": 80, "min": 1, "verified": False, "source": "platform"},
            "desc": {"max": 2000, "verified": False, "source": "platform"},
        },
        "maxTopics": None,
        "linksAllowed": True,
        "utmRequired": True,
        "coverKeys": ["16x9"],
    },
    "xhs": {
        "name": "小红书",
        "manual": True,
        "fields": {
            "title": {"max": 20, "verified": True, "source": "maitian-skill"},
            "body": {"max": 1000, "verified": False, "source": "platform"},
        },
        "maxTopics": None,
        "linksAllowed": False,
        "banTrafficBait": True,
        "banForeignAiNames": True,
        "coverKeys": ["3x4"],
    },
    "douyin": {
        "name": "抖音",
        "manual": True,
        "fields": {
            "title": {"max": 30, "verified": True, "source": "maitian-skill"},
        },
        "maxTopics": 5,
        "linksAllowed": False,
        "banTrafficBait": True,
        "banForeignAiNames": True,
        "coverKeys": ["4x3", "3x4"],
    },
}

# 小红书 / 抖音：不放引导话术、不写海外模型厂商名
TRAFFIC_BAIT = [
    "微信", "威信", "vx", "VX", "加V", "加我", "私信", "公众号",
    "评论区领", "去主页", "主页领", "主页有", "领取资料", "扣扣", "QQ群",
]

FOREIGN_AI_NAMES = [
    "Claude", "ChatGPT", "GPT-4", "GPT4", "GPT5", "OpenAI", "Anthropic",
    "Gemini", "Midjourney", "Stable Diffusion", "Sora", "Copilot", "Llama",
]

# 发布顺序：先竖版（小红书、抖音），最后横版 B站
PLATFORM_ORDER = ["xhs", "douyin", "bilibili"]


def platform_rule(platform_id):
    return PLATFORMS.get(platform_id)
