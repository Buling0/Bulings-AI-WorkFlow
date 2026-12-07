"""Unity 工程内本地调用小亮附件和状态接口。"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

from xiaoliang import XiaoliangError, download_attachment, list_attachments, update_from_session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["attachments", "status"])
    parser.add_argument("--project", required=True)
    parser.add_argument("--mark", required=True)
    args = parser.parse_args()
    try:
        if args.action == "status":
            print(update_from_session(args.project, args.mark))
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
