#!/usr/bin/env python3
"""自媒体管理平台 CLI 实现；从仓库根目录运行 `python script/cli.py`。

    python script/cli.py check <工程目录或 publish.json> [--account 账号名] [--json]
    python script/cli.py rules [平台id]

退出码：0 通过（可能带提醒），1 有会被拦的问题，2 用法错。
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Windows 控制台默认 GBK，❌/⚠️ 会 UnicodeEncodeError；统一走 UTF-8
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from media_platform.check import check_project  # noqa: E402
from media_platform.rules import PLATFORMS  # noqa: E402


def cmd_check(args):
    report = check_project(args.path, account=args.account)
    if args.json:
        payload = {
            "ok": report.ok,
            "name": report.name,
            "id": report.pid,
            "platforms": [
                {"name": row[0], "fields": row[1], "covers": row[2], "publish": row[3]}
                for row in report.rows
            ],
            "findings": [
                {"level": f.level, "platform": f.platform, "message": f.message}
                for f in report.findings
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(report.text())
    return 0 if report.ok else 1


def cmd_rules(args):
    if not args.platform:
        for pid, rule in PLATFORMS.items():
            print(f"{pid:12} {rule['name']}")
        return 0
    rule = PLATFORMS.get(args.platform)
    if not rule:
        print(f"没登记的平台：{args.platform}", file=sys.stderr)
        return 2
    print(json.dumps(rule, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="media-platform", description="发布素材门禁校验")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="校验一期发布工程")
    p_check.add_argument("path", help="工程目录，或 publish.json 的路径")
    p_check.add_argument("--account", help="每个平台第一个标签要含的账号名")
    p_check.add_argument("--json", action="store_true", help="输出 JSON，给别的脚本吃")
    p_check.set_defaults(func=cmd_check)

    p_rules = sub.add_parser("rules", help="看规则表")
    p_rules.add_argument("platform", nargs="?", help="平台 id，不给就列全部")
    p_rules.set_defaults(func=cmd_rules)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
