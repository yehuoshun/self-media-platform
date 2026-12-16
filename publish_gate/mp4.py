"""MP4 探测：faststart 判定 + 时长，纯标准库。

faststart 的判定口径与 mdldm-maitian 的 validate.mjs 一致：
按顺序找第一个 moov / mdat，如果先撞上 mdat，说明 moov 在文件尾，
小红书会报「无视频流信息」、抖音不出表单。
"""

import os

_DURATION_MISSING = None


def _boxes(path):
    """按顺序列出 top-level box：(type, offset, size, header_len)。"""
    boxes = []
    total = os.path.getsize(path)
    pos = 0
    with open(path, "rb") as f:
        while pos + 8 <= total:
            f.seek(pos)
            head = f.read(8)
            if len(head) < 8:
                break
            size = int.from_bytes(head[:4], "big")
            btype = head[4:8].decode("latin-1", "replace")
            header = 8
            if size == 1:  # 64 位长度
                ext = f.read(8)
                if len(ext) < 8:
                    break
                size = int.from_bytes(ext, "big")
                header = 16
            elif size == 0:  # 到文件尾
                size = total - pos
            if size < header:
                break
            boxes.append((btype, pos, size, header))
            pos += size
    return boxes


def _mvhd_duration(path, moov_offset, moov_size, header_len):
    """在 moov 里找 mvhd，返回秒数；读不到返回 None。"""
    start = moov_offset + header_len
    end = moov_offset + moov_size
    with open(path, "rb") as f:
        pos = start
        while pos + 8 <= end:
            f.seek(pos)
            head = f.read(8)
            if len(head) < 8:
                return None
            size = int.from_bytes(head[:4], "big")
            btype = head[4:8].decode("latin-1", "replace")
            hdr = 8
            if size == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    return None
                size = int.from_bytes(ext, "big")
                hdr = 16
            elif size == 0:
                size = end - pos
            if size < hdr:
                return None
            if btype == "mvhd":
                body = f.read(min(size - hdr, 120))
                if len(body) < 20:
                    return None
                version = body[0]
                if version == 1:
                    if len(body) < 32:
                        return None
                    timescale = int.from_bytes(body[20:24], "big")
                    duration = int.from_bytes(body[24:32], "big")
                else:
                    timescale = int.from_bytes(body[12:16], "big")
                    duration = int.from_bytes(body[16:20], "big")
                if timescale:
                    return duration / timescale
                return None
            pos += size
    return None


def probe(path):
    """返回 {faststart, moov_first, duration_sec, error}。"""
    result = {"faststart": None, "moov_first": None, "duration_sec": None, "error": None}
    if not os.path.isfile(path):
        result["error"] = "文件不存在"
        return result
    try:
        boxes = _boxes(path)
    except OSError as exc:
        result["error"] = str(exc)
        return result
    order = [b for b in boxes if b[0] in ("moov", "mdat")]
    if not order:
        result["error"] = "没找到 moov/mdat，可能不是 MP4"
        return result
    first = order[0][0]
    result["moov_first"] = first == "moov"
    result["faststart"] = first == "moov"
    for btype, offset, size, header in boxes:
        if btype == "moov":
            result["duration_sec"] = _mvhd_duration(path, offset, size, header)
            break
    return result
