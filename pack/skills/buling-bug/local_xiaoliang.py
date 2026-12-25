"""Unity 工程内本地查询小亮工单、读取附件和更新状态。"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from xiaoliang import (
    XiaoliangError, accept_with_screenshots, download_attachment, get_project_ticket, list_assigned_bugs,
    list_attachments, update_from_session,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "detail", "attachments", "status", "accept"])
    parser.add_argument("--project", required=True)
    parser.add_argument("--assignee-id")
    parser.add_argument("--mark")
    parser.add_argument("--revision")
    parser.add_argument("--screenshot", type=Path, action="append", default=[])
    args = parser.parse_args()
    try:
        if args.action == "list":
            print(json.dumps(list_assigned_bugs(args.project, args.assignee_id), ensure_ascii=False))
            return 0
        if not args.mark:
            parser.error(f"{args.action} 需要 --mark <单号>")
        if args.action == "detail":
            print(json.dumps(get_project_ticket(args.project, args.mark), ensure_ascii=False))
            return 0
        if args.action == "status":
            print(update_from_session(args.project, args.mark))
            return 0
        if args.action == "accept":
            if not args.revision or not args.screenshot:
                parser.error("accept 需要 --revision <SVN修订号> 和 --screenshot <截图路径>")
            print(accept_with_screenshots(args.project, args.mark, args.revision, args.screenshot))
            return 0
        files = list_attachments(args.project, args.mark)
        if not files:
            print("工单没有附件。")
            return 0
        folder = Path(tempfile.mkdtemp(prefix="bulings-attachments-"))
        failed = False
        for index, item in enumerate(files, 1):
            if not isinstance(item, dict):
                print(f"附件 {index}: 数据无效", file=sys.stderr)
                failed = True
                continue
            suffix = Path(str(item.get("name", ""))).suffix.lower()
            suffix = suffix if re.fullmatch(r"\.[a-z0-9]{1,8}", suffix) else ".bin"
            try:
                print(f"附件 {index}: {download_attachment(item, folder / f'attachment-{index}{suffix}')}")
            except XiaoliangError as error:
                print(f"附件 {index}: {error}", file=sys.stderr)
                failed = True
        print("附件位于临时目录，使用后按项目规则清理；不要提交版本库。")
        return 2 if failed else 0
    except XiaoliangError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
