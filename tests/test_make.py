import json
import tempfile
import unittest
from pathlib import Path

from media_platform.make import MakeError, make_publish, parse_markdown


GOOD = """# 发布素材
version: 1
id: demo
episode: 1
name: 示例
video: video.mp4
durationSec: 12
requiredTags: 账号

## covers
3x4: cover.png

## xhs
covers: 3x4
title: 标题
body: 正文
topics: 账号, 足球
"""


class MakeTests(unittest.TestCase):
    def test_success_and_deterministic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "素材.md"
            out = root / "工程"
            source.write_text(GOOD, encoding="utf-8")
            target = make_publish(source, out)
            first = target.read_bytes()
            make_publish(source, out)
            self.assertEqual(first, target.read_bytes())
            payload = json.loads(first)
            self.assertEqual(payload["version"], 1)
            self.assertEqual(payload["platforms"]["xhs"]["covers"], ["3x4"])

    def test_skip_unknown_platform_and_bad_lists(self):
        text = GOOD[:GOOD.index("## xhs")] + "## skip\nxhs: 本期跳过\n"
        payload = parse_markdown(text)
        self.assertEqual(payload["platforms"]["xhs"], {"skip": "本期跳过"})
        with self.assertRaisesRegex(MakeError, r":13: .*未知平台"):
            parse_markdown(GOOD.replace("## xhs", "## weibo"), "素材.md")
        with self.assertRaisesRegex(MakeError, r"列表.*空项"):
            parse_markdown(GOOD.replace("topics: 账号, 足球", "topics: 账号,,足球"), "素材.md")

    def test_rejects_whitespace_in_field_names(self):
        for malformed in ("name : 示例", " name: 示例"):
            with self.assertRaisesRegex(MakeError, r"键名格式无效"):
                parse_markdown(GOOD.replace("name: 示例", malformed), "素材.md")

    def test_rejects_empty_covers_and_repeated_skip_sections(self):
        empty_covers = GOOD.replace("3x4: cover.png\n", "")
        with self.assertRaises(MakeError) as raised:
            parse_markdown(empty_covers, "素材.md")
        self.assertRegex(
            str(raised.exception),
            rf"素材\.md:{len(empty_covers.splitlines())}: 缺少 ## covers 区块或封面",
        )

        repeated_skip = GOOD[:GOOD.index("## xhs")] + "## skip\nxhs: 暂停\n## skip\ndouyin: 暂停\n"
        with self.assertRaisesRegex(MakeError, r"重复 skip 区块"):
            parse_markdown(repeated_skip, "素材.md")

    def test_missing_duplicate_and_cover_path_errors(self):
        with self.assertRaisesRegex(MakeError, r":16: 缺少顶层字段：name"):
            parse_markdown(GOOD.replace("name: 示例\n", ""), "素材.md")
        with self.assertRaisesRegex(MakeError, r"重复字段：id"):
            parse_markdown(GOOD.replace("id: demo\n", "id: demo\nid: again\n"), "素材.md")
        with self.assertRaisesRegex(MakeError, r"相对路径"):
            parse_markdown(GOOD.replace("3x4: cover.png", "3x4: /cover.png"), "素材.md")

    def test_rejects_duration_that_would_become_infinity(self):
        text = GOOD.replace("durationSec: 12", "durationSec: " + "9" * 400 + ".0")
        with self.assertRaisesRegex(MakeError, r"durationSec 数值过大"):
            parse_markdown(text, "素材.md")

    def test_failed_make_does_not_leave_partial_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "素材.md"
            out = root / "工程"
            source.write_text(GOOD.replace("version: 1", "version: 2"), encoding="utf-8")
            with self.assertRaises(MakeError):
                make_publish(source, out)
            self.assertFalse((out / "publish.json").exists())


if __name__ == "__main__":
    unittest.main()
