"""提交明确指定的 SVN 文件，工单信息固定为三行。"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit


def ticket_message(mark: str, title: str, url: str) -> str:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark):
        raise ValueError("工单编号无效")
    if not title.strip() or "\n" in title or "\r" in title:
        raise ValueError("标题必须为非空的单行文本")
    parsed = urlsplit(url)
    numeric_task = re.fullmatch(r"https://www\.zhugeliang\.work/task/[0-9]+/?", url)
    matches_mark = parsed.path.rstrip("/").split("/")[-1].upper() == mark.upper()
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or not (matches_mark or numeric_task)
            or any(c.isspace() for c in url)):
        raise ValueError("链接必须是不含凭据或参数且与工单编号匹配的 HTTP(S) 链接")
    return f"{mark}\n{title.strip()}\n{url}"


def commit(project: str, mark: str, title: str, url: str, files: list[str]) -> int:
    message = ticket_message(mark, title, url)
    root = Path(project).resolve()
    if not files:
        raise ValueError("必须指定至少一个文件")
    paths = []
    for name in files:
        target = (root / name).resolve()
        try:
            target.relative_to(root)
        except ValueError as error:
            raise ValueError("文件必须位于指定工程内") from error
        if not target.is_file():
            raise ValueError(f"只支持存在的文件：{name}")
        paths.append(str(target))
    with tempfile.TemporaryDirectory(prefix="bulings-svn-message-") as directory:
        message_file = Path(directory) / "message.txt"
        message_file.write_text(message, encoding="utf-8", newline="\n")
        command = ["svn", "commit", "--depth", "empty", "--encoding", "UTF-8",
                   "--file", str(message_file), "--", *paths]
        result = subprocess.run(
            command, cwd=root, stdout=subprocess.PIPE,
            env={**os.environ, "LC_MESSAGES": "C", "LANGUAGE": "C"},
        )
    print(result.stdout.decode(errors="replace"), end="")
    if result.returncode:
        return 1
    revision = "未知"
    try:
        match = re.search(rb"(?:^|\n)Committed revision ([0-9]+)\.\s*$", result.stdout)
        if not match:
            raise ValueError("无法识别修订号")
        revision = match.group(1).decode()
        log = subprocess.check_output(["svn", "log", "--xml", "-r", revision, "."], cwd=root)
        entry = ET.fromstring(log).find("logentry")
        if entry is None or entry.get("revision") != revision or entry.findtext("msg") != message:
            raise ValueError("日志与工单不一致")
    except (OSError, subprocess.CalledProcessError, ET.ParseError, ValueError) as error:
        print(f"{mark} 已提交，修订号 {revision}，核验失败，禁止重提：{error}", file=sys.stderr)
        return 2
    print(f"{mark} r{revision} 三行日志核验通过")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="逐单提交 SVN；执行此命令表示用户已授权提交")
    parser.add_argument("--project", required=True)
    parser.add_argument("--mark", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--file", action="append", required=True)
    args = parser.parse_args()
    try:
        return commit(args.project, args.mark, args.title, args.url, args.file)
    except (ValueError, OSError) as error:
        print(f"SVN 提交失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
