"""管理单个工单的 SVN 本地更改列表。"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


class ChangelistError(Exception):
    pass


def assign(project: str, mark: str, files: list[str], run=subprocess.run, *, release_clean: bool = False) -> int:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark) or not files:
        raise ChangelistError("请指定有效单号和至少一个文件")
    root = Path(project).resolve()
    targets = []
    for name in files:
        target = (root / name).resolve()
        try:
            relative = target.relative_to(root)
        except ValueError as error:
            raise ChangelistError("文件不在指定工程中") from error
        if not target.is_file():
            raise ChangelistError(f"只支持已存在的文件：{name}")
        if relative.parts[0].lower() in {".svn", ".git"}:
            raise ChangelistError("不能分组版本控制内部文件")
        svn_target = str(target) + ("@" if "@" in str(target) else "")
        result = run(["svn", "status", "--xml", "--verbose", "--", svn_target], cwd=root, capture_output=True)
        if result.returncode:
            raise ChangelistError(f"无法读取 SVN 状态：{name}")
        try:
            xml = ET.fromstring(result.stdout)
            entry = xml.find(".//entry")
            status = entry.find("wc-status") if entry is not None else None
            changelist = xml.find(".//changelist")
            existing = changelist.get("name") if changelist is not None else None
        except ET.ParseError as error:
            raise ChangelistError(f"无法解析 SVN 状态：{name}") from error
        clean = (
            status is not None and status.get("item") == "normal"
            and status.get("props") in {"none", "normal"} and status.get("tree-conflicted") != "true"
        )
        if release_clean:
            if clean and existing == mark:
                targets.append(svn_target)
            continue
        if status is None or status.get("item") not in {"normal", "modified"} or status.get("props") not in {"none", "normal"} or status.get("tree-conflicted") == "true":
            raise ChangelistError(f"文件未受版本控制或存在冲突、属性更改：{name}")
        if existing and existing != mark:
            raise ChangelistError(f"文件已属于其他更改列表，不能自动转移：{name}")
        if status.get("item") != "normal":
            raise ChangelistError(f"文件已有未归属的修改，不能自动分组：{name}")
        targets.append(svn_target)
    if not targets:
        return 0
    operation = ["--remove", "--changelist", mark] if release_clean else [mark]
    result = run(["svn", "changelist", *operation, "--", *targets], cwd=root)
    if result.returncode:
        raise ChangelistError("设置更改列表失败，请检查 SVN 状态")
    return len(targets)


def main() -> int:
    parser = argparse.ArgumentParser(description="修改前将干净文件关联到工单的 SVN 更改列表")
    parser.add_argument("--project", required=True)
    parser.add_argument("--mark", required=True)
    parser.add_argument("--file", required=True, action="append")
    parser.add_argument("--release-clean", action="store_true", help="移除本工单中指定的无改动文件的标签")
    args = parser.parse_args()
    try:
        count = assign(args.project, args.mark, args.file, release_clean=args.release_clean)
        if args.release_clean:
            print(f"已从 {args.mark} 移除 {count} 个无改动文件的标签")
        else:
            print(f"已关联 {count} 个文件到 {args.mark}")
        return 0
    except (ChangelistError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
