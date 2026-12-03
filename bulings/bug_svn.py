"""用户验收后，按明确指定的文件提交单个 bug 的修复。"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


def commit_verified_bug(project: str, slug: str | None, files: list[str]) -> int:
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
        match = re.search(r"^来源链接：(https?://[^\s]+)$", content, re.MULTILINE)
        if not match:
            raise ValueError("无法从 bug 输入中读取链接")
        targets = []
        for name in files:
            target = (root / name).resolve()
            target.relative_to(root)
            if not target.is_file():
                raise ValueError(f"提交目标必须是存在的文件：{name}")
            targets.append(str(target))
        result = subprocess.run(["svn", "commit", "--depth", "empty", "-m", match.group(1), "--", *targets], cwd=root)
        return result.returncode
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"SVN 提交失败：{error}", file=sys.stderr)
        return 1
