"""将 Markdown 发布素材确定性地组装为 publish.json。"""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

PLATFORMS = ("xhs", "douyin", "bilibili")
_TOP_REQUIRED = ("version", "id", "episode", "name", "video", "durationSec", "requiredTags")
_TOP_OPTIONAL = ("subtitle", "schedule")
_PLATFORM_FIELDS = {
    "xhs": {"covers", "title", "body", "topics"},
    "douyin": {"covers", "title", "body", "topics"},
    "bilibili": {"covers", "title", "desc", "tags"},
}


class MakeError(ValueError):
    """输入契约错误，携带素材路径和行号。"""

    def __init__(self, path: Path, line: int, reason: str):
        self.path = path
        self.line = max(1, line)
        self.reason = reason
        super().__init__(f"{path}:{self.line}: {reason}")


def _error(path: Path, line: int, reason: str) -> MakeError:
    return MakeError(path, line, reason)


def _split_list(value: str, path: Path, line: int, field: str) -> list[str]:
    parts = re.split(r"[,，]", value)
    if not value.strip() or any(not item.strip() for item in parts):
        raise _error(path, line, f"{field} 列表不能为空或包含空项")
    result = [item.strip() for item in parts]
    if any(item in {"#", "@"} for item in result):
        raise _error(path, line, f"{field} 列表包含无效项")
    if len(set(result)) != len(result):
        raise _error(path, line, f"{field} 列表包含重复项")
    return result


def _relative_path(value: str, path: Path, line: int, field: str) -> str:
    value = value.strip()
    if not value:
        raise _error(path, line, f"{field} 不能为空")
    normalized = value.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise _error(path, line, f"{field} 必须是相对路径")
    if any(part == ".." for part in normalized.split("/")):
        raise _error(path, line, f"{field} 不得包含 .. 路径段")
    return normalized


def _scalar(line_text: str, path: Path, line: int) -> tuple[str, str]:
    if ":" not in line_text:
        raise _error(path, line, "应为 键: 值 格式")
    raw_key, value = line_text.split(":", 1)
    key = raw_key.strip()
    if not key or raw_key != key or any(char.isspace() for char in key):
        raise _error(path, line, "键名格式无效")
    return key, value.strip()


def _number(value: str, path: Path, line: int, field: str, integer: bool = False) -> int | float:
    pattern = r"\d+" if integer else r"\d+(?:\.\d+)?"
    if not re.fullmatch(pattern, value):
        raise _error(path, line, f"{field} 必须是非负数字")
    if integer or "." not in value:
        return int(value)
    number = float(value)
    if not math.isfinite(number):
        raise _error(path, line, f"{field} 数值过大，无法安全写入 JSON")
    return number


def _parse_multiline(lines: list[str], index: int, path: Path, field: str) -> tuple[str, int]:
    values: list[str] = []
    first = index
    while index < len(lines):
        raw = lines[index]
        if raw.startswith("## ") or (raw and not raw.startswith(" ")):
            break
        if raw and not raw.startswith("  "):
            raise _error(path, index + 1, f"{field} 多行正文必须使用至少两个空格缩进")
        values.append(raw[2:] if raw.startswith("  ") else "")
        index += 1
    while values and values[-1] == "":
        values.pop()
    if not values or not "".join(values).strip():
        raise _error(path, first + 1, f"{field} 多行值不能为空")
    return "\n".join(values), index


def parse_markdown(text: str, source: str | Path = "素材.md") -> dict[str, Any]:
    path = Path(source)
    lines = text.splitlines()
    if not lines or lines[0] != "# 发布素材":
        raise _error(path, 1, "文件必须以 # 发布素材 开始")
    top: dict[str, Any] = {}
    top_lines: dict[str, int] = {}
    covers: dict[str, str] = {}
    cover_lines: dict[str, int] = {}
    covers_section_line: int | None = None
    skip_section_line: int | None = None
    platforms: dict[str, dict[str, Any]] = {}
    platform_lines: dict[str, int] = {}
    section: str | None = None
    i = 1
    while i < len(lines):
        raw = lines[i]
        lineno = i + 1
        if not raw.strip():
            i += 1
            continue
        if raw.startswith("## "):
            title = raw[3:].strip()
            if title not in ("covers", "skip", *PLATFORMS):
                raise _error(path, lineno, f"未知平台或区块：{title}")
            if title == "covers" and covers_section_line is not None:
                raise _error(path, lineno, "重复 covers 区块")
            if title == "skip" and skip_section_line is not None:
                raise _error(path, lineno, "重复 skip 区块")
            if title not in ("covers", "skip") and title in platform_lines:
                raise _error(path, lineno, f"重复平台块：{title}")
            if title == "covers" and platforms:
                raise _error(path, lineno, "covers 区块必须位于平台块之前")
            if title != "covers" and covers_section_line is None:
                raise _error(path, lineno, "平台块之前必须先声明 covers 区块")
            section = title
            if title == "covers":
                covers_section_line = lineno
            elif title == "skip":
                skip_section_line = lineno
            else:
                platform_lines[title] = lineno
                platforms[title] = {}
            i += 1
            continue
        if section == "covers":
            key, value = _scalar(raw, path, lineno)
            if key in covers:
                raise _error(path, lineno, f"重复封面 key：{key}（首次定义于第 {cover_lines[key]} 行）")
            covers[key] = _relative_path(value, path, lineno, "封面路径")
            cover_lines[key] = lineno
            i += 1
            continue
        if section == "skip":
            key, value = _scalar(raw, path, lineno)
            if key not in PLATFORMS:
                raise _error(path, lineno, f"skip 中未知平台：{key}")
            if key in platforms:
                raise _error(path, lineno, f"平台同时发布和 skip：{key}")
            if not value:
                raise _error(path, lineno, "skip 原因不能为空")
            platforms[key] = {"skip": value}
            platform_lines[key] = lineno
            i += 1
            continue
        if section in PLATFORMS:
            key, value = _scalar(raw, path, lineno)
            if key not in _PLATFORM_FIELDS[section]:
                raise _error(path, lineno, f"{section} 区块未知字段：{key}")
            if key in platforms[section]:
                raise _error(path, lineno, f"重复字段：{key}（首次定义于第 {platforms[section][key][1]} 行）")
            if value == "|" and key in ("body", "desc"):
                value, i = _parse_multiline(lines, i + 1, path, key)
                platforms[section][key] = (value, lineno)
                continue
            if not value:
                raise _error(path, lineno, f"{key} 不能为空")
            platforms[section][key] = (value, lineno)
            i += 1
            continue
        key, value = _scalar(raw, path, lineno)
        if key not in (*_TOP_REQUIRED, *_TOP_OPTIONAL):
            raise _error(path, lineno, f"未知顶层字段：{key}")
        if key in top:
            raise _error(path, lineno, f"重复字段：{key}（首次定义于第 {top_lines[key]} 行）")
        if not value:
            raise _error(path, lineno, f"{key} 不能为空")
        top[key] = value
        top_lines[key] = lineno
        i += 1

    last_line = max(1, len(lines))
    for field in _TOP_REQUIRED:
        if field not in top:
            raise _error(path, last_line, f"缺少顶层字段：{field}")
    if "version" in top and top["version"] != "1":
        raise _error(path, top_lines["version"], "version 必须是 1")
    top["episode"] = _number(top["episode"], path, top_lines["episode"], "episode", integer=True)
    top["durationSec"] = _number(top["durationSec"], path, top_lines["durationSec"], "durationSec")
    top["requiredTags"] = _split_list(top["requiredTags"], path, top_lines["requiredTags"], "requiredTags")
    top["video"] = _relative_path(top["video"], path, top_lines["video"], "video")
    if "subtitle" in top:
        top["subtitle"] = _relative_path(top["subtitle"], path, top_lines["subtitle"], "subtitle")
    if not covers:
        raise _error(path, last_line, "缺少 ## covers 区块或封面")
    if not platforms:
        raise _error(path, last_line, "至少需要一个平台块")

    output: dict[str, Any] = {"version": 1, "id": top["id"], "episode": top["episode"], "name": top["name"], "video": top["video"], "durationSec": top["durationSec"], "requiredTags": top["requiredTags"]}
    for key in ("subtitle", "schedule"):
        if key in top:
            output[key] = top[key]
    output["covers"] = covers
    out_platforms: dict[str, Any] = {}
    for pid in PLATFORMS:
        if pid not in platforms:
            continue
        values = platforms[pid]
        if "skip" in values:
            out_platforms[pid] = values
            continue
        for field in ("title", "body" if pid != "bilibili" else "desc"):
            if field not in values:
                raise _error(path, platform_lines[pid], f"{pid} 缺少字段：{field}")
        for field in ("covers", "topics" if pid != "bilibili" else "tags"):
            if field not in values:
                raise _error(path, platform_lines[pid], f"{pid} 缺少字段：{field}")
        mapped: dict[str, Any] = {}
        for field in ("covers", "title", "body", "topics") if pid != "bilibili" else ("covers", "title", "desc", "tags"):
            value, row = values[field]
            if field in ("covers", "topics", "tags"):
                items = _split_list(value, path, row, f"{pid}.{field}")
                if field == "covers":
                    for item in items:
                        if item not in covers:
                            raise _error(path, row, f"{pid} 引用了未声明的封面：{item}")
                mapped[field] = items
            else:
                mapped[field] = value
        out_platforms[pid] = mapped
    output["platforms"] = out_platforms
    return output


def make_publish(source: str | Path, out_dir: str | Path) -> Path:
    source_path = Path(source)
    target_dir = Path(out_dir)
    text = source_path.read_text(encoding="utf-8")
    payload = parse_markdown(text, source_path)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "publish.json"
    fd, temporary = tempfile.mkstemp(prefix=".publish-", suffix=".json", dir=str(target_dir), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return target
