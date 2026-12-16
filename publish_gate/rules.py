"""平台发布规则表。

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
    "channels": {
        "name": "视频号",
        "manual": True,
        "fields": {
            "shortTitle": {"min": 6, "max": 16, "verified": True, "source": "maitian-skill"},
        },
        "maxTopics": None,
        "linksAllowed": False,
        "banTrafficBait": True,
        "banForeignAiNames": True,
        "coverKeys": ["4x3", "3x4"],
    },
    "kuaishou": {
        "name": "快手",
        "manual": True,
        "optional": True,
        "fields": {
            "title": {"max": 30, "verified": True, "source": "maitian-mock"},
            "body": {"min": 1, "max": 1000, "verified": True, "source": "maitian-mock"},
        },
        "maxTopics": None,
        "linksAllowed": False,
        "banTrafficBait": True,
        "banForeignAiNames": True,
        "coverKeys": ["3x4"],
    },
    "zhihu": {
        "name": "知乎",
        "manual": True,
        "optional": True,
        "fields": {
            "title": {"max": 50, "verified": True, "source": "maitian-mock"},
            "body": {"max": 2000, "verified": True, "source": "maitian-mock"},
        },
        "maxTopics": 10,
        "linksAllowed": True,
        "coverKeys": ["16x9", "4x3", "3x4"],
    },
    "youtube": {
        "name": "YouTube",
        "fields": {
            "title": {"max": 100, "verified": True, "source": "maitian-skill"},
            "desc": {"max": 5000, "verified": False, "source": "platform"},
        },
        "banChars": "<>",
        "linksAllowed": True,
        "utmRequired": True,
        "coverKeys": ["16x9"],
    },
    "x": {
        "name": "X",
        "fields": {
            "text": {"max": 280, "weighted": True, "verified": True, "source": "maitian-skill"},
        },
        "linksAllowed": True,
        "coverKeys": [],
    },
    "instagram": {
        "name": "Instagram",
        "fields": {
            "caption": {"max": 2200, "verified": True, "source": "maitian-skill"},
        },
        "maxTopics": 30,
        "linksAllowed": False,
        "videoMaxSec": 1200,
        "fileMaxMB": 1024,
        "coverKeys": ["16x9", "4x3"],
    },
    "threads": {
        "name": "Threads",
        "fields": {
            "text": {"max": 500, "verified": True, "source": "maitian-skill"},
        },
        "maxTopics": 1,
        "linksAllowed": True,
        "linksMax": 5,
        "videoMaxSec": 300,
        "coverKeys": [],
    },
}

# 国内四家 + 快手：不放链接、不放引导话术、不写海外模型厂商名
TRAFFIC_BAIT = [
    "微信", "威信", "vx", "VX", "加V", "加我", "私信", "公众号",
    "评论区领", "去主页", "主页领", "主页有", "领取资料", "扣扣", "QQ群",
]

FOREIGN_AI_NAMES = [
    "Claude", "ChatGPT", "GPT-4", "GPT4", "GPT5", "OpenAI", "Anthropic",
    "Gemini", "Midjourney", "Stable Diffusion", "Sora", "Copilot", "Llama",
]


def platform_rule(platform_id):
    return PLATFORMS.get(platform_id)
