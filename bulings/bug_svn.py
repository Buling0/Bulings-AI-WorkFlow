"""用户验收后，按明确指定的文件提交单个 bug 的修复。"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit


def _commit_message(content: str, title: str | None = None) -> str:
    match = re.search(r"^来源链接：(https?://[^\s]+)$", content, re.MULTILINE)
    if not match:
        raise ValueError("无法从 bug 输入中读取链接")
    link = match.group(1)
    marker = "用户粘贴的原始 bug 单内容：\n"
    raw = content.split(marker, 1)[1].split("\n\n", 1)[0].strip() if marker in content else ""
    # 聊天复制出的 Markdown 硬换行和链接转义不是提交信息的一部分。
    raw = re.sub(r"\\\s*\n", "\n", raw)
    raw = re.sub(r"\\([:.])", r"\1", raw).strip()
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    identifier = urlsplit(link).path.rstrip("/").rsplit("/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", identifier):
        raise ValueError("无法从链接确定 bug 单号")
    if lines and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", lines[0]) and lines[0] != identifier:
        raise ValueError("bug 单号与链接不一致")
    candidates = [line for line in lines if line != identifier and not line.startswith(("http://", "https://"))]
    resolved_title = (title or (candidates[0] if len(candidates) == 1 else "")).strip()
    if not resolved_title or "\n" in resolved_title or "\r" in resolved_title:
        raise ValueError("缺少明确的 bug 标题，请使用 --bug-title 补充")
    return f"{identifier}\n{resolved_title}\n{link}"


def commit_verified_bug(project: str, slug: str | None, files: list[str], title: str | None = None) -> int:
    root = Path(project).resolve()
    if not slug or not re.fullmatch(r"[\w.-]+", slug) or slug in {".", ".."} or not files:
        print("请指定 --run 和至少一个 --file；执行此命令表示你已验证该 bug 修复成功。", file=sys.stderr)
        return 1
    try:
        state = json.loads((root / ".bulings" / "runs" / slug / "state.json").read_text(encoding="utf-8"))
        if state.get("phase") != "done":
            raise ValueError("该运行尚未完成，不能提交")
        source = Path(state.get("designPath", "")).resolve()
        source.relative_to((root / ".bulings" / "bug-inputs").resolve())
        content = source.read_text(encoding="utf-8")
        message = _commit_message(content, title)
        targets = []
        for name in files:
            target = (root / name).resolve()
            target.relative_to(root)
            if not target.is_file():
                raise ValueError(f"提交目标必须是存在的文件：{name}")
            targets.append(str(target))
        with tempfile.TemporaryDirectory(prefix="bulings-svn-message-") as directory:
            message_file = Path(directory) / "message.txt"
            message_file.write_text(message, encoding="utf-8", newline="\n")
            result = subprocess.run(["svn", "commit", "--depth", "empty", "--encoding", "UTF-8", "--file", str(message_file), "--", *targets], cwd=root)
            return result.returncode
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"SVN 提交失败：{error}", file=sys.stderr)
        return 1
