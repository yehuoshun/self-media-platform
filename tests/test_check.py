import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from media_platform.check import check_project, text_len  # noqa: E402


def box(btype, payload=b""):
    return (8 + len(payload)).to_bytes(4, "big") + btype + payload


def mvhd(timescale=1000, duration=60000):
    body = bytes([0, 0, 0, 0])
    body += (0).to_bytes(4, "big") * 2
    body += timescale.to_bytes(4, "big")
    body += duration.to_bytes(4, "big")
    return box(b"mvhd", body)


def make_mp4(path, faststart=True, duration_ms=60000):
    ftyp = box(b"ftyp", b"isom" + b"\x00\x00\x02\x00" + b"isomiso2")
    moov = box(b"moov", mvhd(1000, duration_ms))
    mdat = box(b"mdat", b"\x00" * 32)
    Path(path).write_bytes(ftyp + (moov + mdat if faststart else mdat + moov))


class GateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        (self.dir / "封面").mkdir()
        for name in ("cover-3x4.png", "cover-4x3.png", "cover-16x9.jpg"):
            (self.dir / "封面" / name).write_bytes(b"fake")
        make_mp4(self.dir / "成片.mp4")
        self.doc = {
            "version": 1,
            "id": "ep1",
            "name": "测试期",
            "video": "成片.mp4",
            "covers": {
                "3x4": "封面/cover-3x4.png",
                "4x3": "封面/cover-4x3.png",
                "16x9": "封面/cover-16x9.jpg",
            },
            "platforms": {},
        }

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self, account=None):
        (self.dir / "publish.json").write_text(
            json.dumps(self.doc, ensure_ascii=False), encoding="utf-8"
        )
        return check_project(self.dir, account=account)

    def messages(self, report, level="error"):
        return [f.message for f in report.findings if f.level == level]

    # ---------- 结构 ----------

    def test_clean_project_passes(self):
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok, self.messages(report))

    def test_all_three_platforms_pass(self):
        self.doc["platforms"] = {
            "xhs": {"title": "标题", "body": "正文", "topics": ["a"], "covers": ["3x4"]},
            "douyin": {"title": "标题", "body": "正文", "topics": ["a"], "covers": ["4x3"]},
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]},
        }
        report = self.run_check()
        self.assertTrue(report.ok, self.messages(report))
        self.assertEqual(len(report.rows), 3)

    def test_moov_at_tail_is_blocked(self):
        make_mp4(self.dir / "成片.mp4", faststart=False)
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("faststart" in m for m in self.messages(report)))

    def test_missing_video_file(self):
        self.doc["video"] = "没有这个.mp4"
        report = self.run_check()
        self.assertTrue(any("找不到成片" in m for m in self.messages(report)))

    def test_missing_cover_file(self):
        (self.dir / "封面" / "cover-16x9.jpg").unlink()
        report = self.run_check()
        self.assertTrue(any("covers.16x9" in m for m in self.messages(report)))

    def test_declared_duration_mismatch_warns(self):
        # 成片 60 秒、publish.json 写 300 秒 → 提醒（多半是传错片）
        self.doc["durationSec"] = 300
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("durationSec" in m for m in self.messages(report, "warn")))

    def test_declared_duration_matches(self):
        self.doc["durationSec"] = 60
        report = self.run_check()
        self.assertFalse(any("durationSec" in m for m in self.messages(report, "warn")))

    def test_bad_version(self):
        self.doc["version"] = 2
        report = self.run_check()
        self.assertTrue(any("version" in m for m in self.messages(report)))

    def test_unknown_platform_warns_only(self):
        self.doc["platforms"] = {"tiktok": {"title": "x"}}
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("未知平台" in m for m in self.messages(report, "warn")))

    # ---------- 字数 ----------

    def test_xhs_title_over_limit_is_error(self):
        self.doc["platforms"] = {
            "xhs": {"title": "一" * 21, "body": "正文", "topics": [], "covers": ["3x4"]}
        }
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("超过上限 20" in m for m in self.messages(report)))

    def test_douyin_title_over_limit_is_error(self):
        self.doc["platforms"] = {
            "douyin": {"title": "一" * 31, "body": "正文", "topics": [], "covers": ["4x3"]}
        }
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("超过上限 30" in m for m in self.messages(report)))

    def test_unverified_limit_only_warns(self):
        # B站标题上限 80 未复核：超了报 ⚠️，不拦发布
        self.doc["platforms"] = {
            "bilibili": {"title": "一" * 81, "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("超过上限 80" in m for m in self.messages(report, "warn")))

    def test_text_len_counts_code_points(self):
        self.assertEqual(text_len("中文ab"), 4)
        self.assertEqual(text_len("🎬"), 1)          # 码点，不是 UTF-16 长度 2
        self.assertEqual(text_len("中文", weighted=True), 4)
        self.assertEqual(text_len("ab", weighted=True), 2)

    # ---------- 话题 / 链接 / 引流 ----------

    def test_douyin_too_many_topics(self):
        self.doc["platforms"] = {
            "douyin": {"title": "标题", "body": "正文", "topics": ["a"] * 6, "covers": ["4x3"]}
        }
        report = self.run_check()
        self.assertTrue(any("最多 5 个" in m for m in self.messages(report)))

    def test_link_blocked_on_xhs(self):
        self.doc["platforms"] = {
            "xhs": {"title": "标题", "body": "看这里 https://example.com/x", "topics": [], "covers": ["3x4"]}
        }
        report = self.run_check()
        self.assertTrue(any("不放外链" in m for m in self.messages(report)))

    def test_link_allowed_on_bilibili_but_needs_utm(self):
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "https://example.com/x", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("utm_campaign" in m for m in self.messages(report, "warn")))

    def test_foreign_ai_name_on_douyin(self):
        self.doc["platforms"] = {
            "douyin": {"title": "用 Claude 做的", "body": "正文", "topics": [], "covers": ["4x3"]}
        }
        report = self.run_check()
        self.assertTrue(any("Claude" in m for m in self.messages(report)))

    def test_traffic_bait_on_douyin(self):
        self.doc["platforms"] = {
            "douyin": {"title": "看这条视频", "body": "想要的私信我", "topics": [], "covers": ["4x3"]}
        }
        report = self.run_check()
        self.assertTrue(any("私信" in m for m in self.messages(report)))

    def test_skip_is_info_not_error(self):
        self.doc["platforms"] = {"xhs": {"skip": "已经发过"}}
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any(f.level == "info" for f in report.findings))

    def test_required_tag_first(self):
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#别人", "#账号"], "covers": ["16x9"]}
        }
        report = self.run_check(account="账号")
        self.assertTrue(any("第一个标签" in m for m in self.messages(report, "warn")))

    def test_cli_json_shape(self):
        self.doc["platforms"] = {"bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}}
        report = self.run_check()
        self.assertEqual(report.name, "测试期")
        self.assertEqual(report.pid, "ep1")
        self.assertEqual(len(report.rows), 1)

    # ---------- 畸形 publish.json 不崩 ----------

    def test_platform_block_not_object_is_error(self):
        self.doc["platforms"] = {"xhs": "hello"}
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("不是对象" in m for m in self.messages(report)))

    def test_platforms_not_object_is_error(self):
        self.doc["platforms"] = ["xhs"]
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("platforms 不是对象" in m for m in self.messages(report)))

    def test_covers_not_object_is_error(self):
        self.doc["covers"] = ["封面/cover-3x4.png"]
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("covers 不是对象" in m for m in self.messages(report)))

    def test_duration_not_number_warns(self):
        self.doc["durationSec"] = "sixty"
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("durationSec 不是数字" in m for m in self.messages(report, "warn")))

    def test_topics_not_list_is_error(self):
        self.doc["platforms"] = {"douyin": {"title": "标题", "topics": "abc", "covers": ["4x3"]}}
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("topics 不是列表" in m for m in self.messages(report)))

    def test_platform_covers_not_list_is_error(self):
        self.doc["platforms"] = {"xhs": {"title": "标题", "covers": "3x4"}}
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("covers 不是列表" in m for m in self.messages(report)))

    def test_hidden_cover_file_found(self):
        (self.dir / ".hidden.png").write_bytes(b"fake")
        self.doc["covers"]["3x4"] = "./.hidden.png"
        self.doc["platforms"] = {"xhs": {"title": "标题", "body": "正文", "topics": [], "covers": ["3x4"]}}
        report = self.run_check()
        self.assertTrue(report.ok, self.messages(report))

    def test_cover_key_not_string_is_error(self):
        self.doc["platforms"] = {"xhs": {"title": "标题", "covers": [{"a": 1}]}}
        report = self.run_check()
        self.assertFalse(report.ok)
        self.assertTrue(any("不是比例 key" in m for m in self.messages(report)))

    def test_required_tags_not_list_warns(self):
        self.doc["requiredTags"] = "账号"
        self.doc["platforms"] = {
            "bilibili": {"title": "标题", "desc": "简介", "tags": ["#账号"], "covers": ["16x9"]}
        }
        report = self.run_check()
        self.assertTrue(report.ok)
        self.assertTrue(any("requiredTags 不是列表" in m for m in self.messages(report, "warn")))

    def test_required_tag_first_on_xhs_topics(self):
        self.doc["platforms"] = {
            "xhs": {"title": "标题", "body": "正文", "topics": ["别人"], "covers": ["3x4"]}
        }
        report = self.run_check(account="账号")
        self.assertTrue(any("第一个标签" in m for m in self.messages(report, "warn")))

    def test_required_tag_first_on_douyin_topics(self):
        self.doc["platforms"] = {
            "douyin": {"title": "标题", "body": "正文", "topics": ["#账号"], "covers": ["4x3"]}
        }
        report = self.run_check(account="账号")
        self.assertFalse(any("第一个标签" in m for m in self.messages(report, "warn")))


if __name__ == "__main__":
    unittest.main()
