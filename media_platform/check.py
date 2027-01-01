"""校验一期发布工程。

输入是 mdldm-maitian 那套 publish.json（version 1），旧版本号的工程直接拒。
输出一串 Finding：level 取 error / warn / info。
  error —— 会被拦，发布前必须改
  warn  —— 提醒，多半是规则没复核（verified=False）或封面缺首选比例
  info  —— 记录（比如某平台标了 skip）
"""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .mp4 import probe as probe_mp4
from .rules import FOREIGN_AI_NAMES, PLATFORMS, TRAFFIC_BAIT

URL_RE = re.compile(r"https?://[^\s)）]+|www\.[^\s)）]+", re.I)


@dataclass
class Finding:
    level: str
    platform: str
    message: str

    def line(self):
        icon = {"error": "❌", "warn": "⚠️", "info": "·"}[self.level]
        scope = f"[{self.platform}] " if self.platform else ""
        return f"{icon} {scope}{self.message}"


@dataclass
class Report:
    findings: list
    rows: list  # [(平台名, "标题 24/20", "封面 3x4", "待你点发布")]
    name: str = ""
    pid: str = ""

    @property
    def errors(self):
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self):
        return [f for f in self.findings if f.level == "warn"]

    @property
    def ok(self):
        return not self.errors

    def text(self):
        out = [f"工程：{self.name}（{self.pid}）"] if (self.name or self.pid) else []
        for row in self.rows:
            out.append("  " + "  ".join(row))
        for f in self.findings:
            out.append(f.line())
        if self.ok:
            tail = f"✅ 校验通过" + (f"（{len(self.warnings)} 条提醒）" if self.warnings else "")
        else:
            tail = f"校验未通过：{len(self.errors)} 个问题" + (f"，{len(self.warnings)} 条提醒" if self.warnings else "")
        out.append(tail)
        return "\n".join(out)


def text_len(value, weighted=False):
    """按 Unicode 码点计数，与麦田插件 bundle.js 的 len = [...s].length 一致。

    weighted=True 给 X 用：CJK 及全角区按 2 字符算（麦田 SKILL.md：中文按 2 字符计）。
    """
    if not isinstance(value, str):
        return 0
    if not weighted:
        return len(value)
    total = 0
    for ch in value:
        total += 2 if ord(ch) >= 0x2E80 else 1
    return total


def _walk_files(root):
    found = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath) / name
            found.add(full.relative_to(root).as_posix())
    return found


def _norm(path):
    p = str(path).replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p


def _platform_texts(payload):
    """把一个平台块里所有可能承载正文的字段摊平，用于引流/链接扫描。"""
    parts = []
    for key in ("title", "shortTitle", "desc", "body", "text", "caption", "description"):
        value = payload.get(key)
        if isinstance(value, str):
            parts.append((key, value))
    return parts


def check_project(root, account=None):
    root = Path(root)
    if root.is_file():
        pj_path = root
        base = root.parent
    else:
        base = root
        pj_path = root / "publish.json"

    findings = []
    rows = []

    if not pj_path.is_file():
        return Report([Finding("error", "", f"找不到 {pj_path}")], rows)

    try:
        doc = json.loads(pj_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return Report([Finding("error", "", f"publish.json 不是合法 JSON：{exc}")], rows)

    add = lambda level, pid, msg: findings.append(Finding(level, pid, msg))

    files = _walk_files(base)
    name = doc.get("name") or ""
    pid = doc.get("id") or base.name

    if doc.get("version") != 1:
        add("error", "", f"不认识的 version：{doc.get('version')}（本仓只认 1）")
    if not doc.get("name"):
        add("warn", "", "缺 name（大屏和飞书卡片靠它显示）")

    covers = doc.get("covers") or {}
    if not isinstance(covers, dict):
        add("error", "", "covers 不是对象（应为 {比例: 路径}）")
        covers = {}
    declared_covers = {k: _norm(v) for k, v in covers.items()}
    for key, rel in declared_covers.items():
        if rel not in files:
            add("error", "", f"covers.{key} 指向的封面不存在：{rel}")

    video = doc.get("video")
    if not video:
        add("error", "", "缺 video（成片路径）")
    else:
        video_rel = _norm(video)
        video_abs = base / video_rel
        if video_rel not in files:
            add("error", "", f"找不到成片：{video_rel}")
        else:
            info = probe_mp4(video_abs)
            if info["error"]:
                add("warn", "", f"成片头部读取失败：{info['error']}")
            else:
                if info["faststart"] is False:
                    add("error", "", f"成片 {video_rel} 不是 faststart（moov 在文件尾），"
                                     "用 ffmpeg -c copy -movflags +faststart 重新封装")
                declared = doc.get("durationSec")
                actual = info.get("duration_sec")
                if declared and actual:
                    try:
                        declared_sec = float(declared)
                    except (TypeError, ValueError):
                        add("warn", "", f"durationSec 不是数字：{declared!r}（跳过时长比对）")
                    else:
                        if abs(declared_sec - actual) > 2:
                            add("warn", "", f"durationSec 写的是 {declared} 秒，成片实际 {actual:.0f} 秒（传错片了？）")

    required_tags = doc.get("requiredTags") or []
    if not isinstance(required_tags, list):
        add("warn", "", "requiredTags 不是列表，已忽略")
        required_tags = []
    if account and account not in required_tags:
        required_tags = list(required_tags) + [account]

    platforms = doc.get("platforms") or {}
    if not isinstance(platforms, dict):
        add("error", "", "platforms 不是对象（应为 {平台id: 块}）")
        platforms = {}
    if not platforms:
        add("error", "", "platforms 是空的，没有要发的地方")

    for platform_id, payload in platforms.items():
        rule = PLATFORMS.get(platform_id)
        if not rule:
            add("warn", platform_id, "未知平台，跳过校验（rules.py 里没登记）")
            continue
        tag = rule["name"]

        if not isinstance(payload, dict):
            add("error", tag, "这个平台块不是对象")
            continue
        if payload.get("skip"):
            add("info", tag, f"跳过：{payload['skip']}")
            continue

        # 封面：先要求引用合法，再看首选比例在不在
        cover_refs = payload.get("covers")
        if cover_refs is None:
            cover_refs = []
        elif not isinstance(cover_refs, list):
            add("error", tag, "covers 不是列表")
            cover_refs = []
        for cover_key in cover_refs:
            if not isinstance(cover_key, str):
                add("error", tag, f"封面 {cover_key!r} 不是比例 key")
            elif cover_key not in declared_covers:
                add("error", tag, f"封面 {cover_key} 没有在 covers 里定义")
        want = (rule.get("coverKeys") or [None])[0]
        if want and want in declared_covers and want not in cover_refs:
            add("error", tag, f"封面里有 {want}，但这个平台没引用它")

        # 字段长度
        field_notes = []
        for field_name, spec in (rule.get("fields") or {}).items():
            value = payload.get(field_name)
            count = text_len(value, weighted=bool(spec.get("weighted")))
            limit = spec.get("max")
            floor = spec.get("min")
            label = field_name
            if limit is not None:
                field_notes.append(f"{label} {count}/{limit}")
            else:
                field_notes.append(f"{label} {count}")
            verified = spec.get("verified", False)
            level = "error" if verified else "warn"
            suffix = "" if verified else "（上限未复核，按平台公开限制提醒）"
            if count == 0 and floor is None:
                continue
            if floor is not None and count < floor:
                add(level if verified else "warn", tag,
                    f"{label} 只有 {count} 字，至少 {floor} 字{suffix}")
            if limit is not None and count > limit:
                add(level, tag, f"{label} {count} 字，超过上限 {limit}{suffix}")

        # 话题数
        topics = payload.get("topics")
        if topics is not None and not isinstance(topics, list):
            add("error", tag, "topics 不是列表")
        max_topics = rule.get("maxTopics")
        if max_topics is not None and isinstance(topics, list) and len(topics) > max_topics:
            add("error", tag, f"话题 {len(topics)} 个，最多 {max_topics} 个（多的不会变成话题）")

        # 标签首位放账号名（B站用 tags，小红书 / 抖音用 topics）
        tags = payload.get("tags")
        if tags is not None and not isinstance(tags, list):
            add("error", tag, "tags 不是列表")
        tag_list = tags if isinstance(tags, list) and tags else topics
        if isinstance(tag_list, list) and tag_list:
            first = str(tag_list[0]).lstrip("#@")
            for want_tag in required_tags:
                if want_tag.lstrip("#@") not in first:
                    add("warn", tag, f"第一个标签是「{tag_list[0]}」，requiredTags 要求含「{want_tag}」")

        # 正文里的链接 / 引流 / 厂商名
        chunks = _platform_texts(payload)
        all_text = "\n".join(v for _k, v in chunks)
        urls = URL_RE.findall(all_text)
        if urls and not rule.get("linksAllowed"):
            add("error", tag, f"这个平台不放外链，正文里有 {len(urls)} 条：{urls[0][:40]}")
        if urls and rule.get("utmRequired"):
            missing = [u for u in urls if "utm_campaign" not in u]
            if missing:
                add("warn", tag, f"{len(missing)} 条链接没带 utm_campaign（站点转化归不到这一期）")
        if rule.get("banTrafficBait"):
            for word in TRAFFIC_BAIT:
                if word in all_text:
                    add("error", tag, f"出现引流话术「{word}」，国内平台会被限流")
        if rule.get("banForeignAiNames"):
            for word in FOREIGN_AI_NAMES:
                if re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", all_text):
                    add("error", tag, f"出现海外模型名「{word}」，用「AI / Agent」代称")

        manual = "待你点发布" if rule.get("manual") else "自动提交"
        cover_note = "封面 " + ("+".join(str(k) for k in cover_refs) or "无")
        rows.append((tag, "，".join(field_notes) or "无字段", cover_note, manual))

    return Report(findings, rows, name, pid)
