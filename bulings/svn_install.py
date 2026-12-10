"""Inspect the local SVN working copy and handle generated workflow files."""

from __future__ import annotations

import base64
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def normalize_eol(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def svn(root: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(
            ["svn", *args], cwd=root, capture_output=True, check=False, timeout=30,
        )
    except FileNotFoundError as error:
        raise RuntimeError("找不到 svn 命令，请安装 SVN 命令行客户端。") from error
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"SVN {args[0]} 超时。") from error
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"SVN {args[0]} 失败：{detail}")
    return result.stdout


def in_working_copy(root: Path) -> bool:
    return any((directory / ".svn").is_dir() for directory in (root, *root.parents))


def target_arg(path: Path) -> str:
    return path.as_posix() + "@" if "@" in path.as_posix() else path.as_posix()


def status(root: Path, paths: list[Path], *, recursive: bool = False) -> dict[Path, dict[str, str]]:
    if not paths:
        return {}
    args = ["status", "--xml", "--verbose", "--no-ignore", "--ignore-externals"]
    if not recursive:
        args.extend(("--depth", "empty"))
    document = ET.fromstring(svn(root, *args, "--", *(target_arg(path) for path in paths)))
    entries = {
        Path(entry.attrib["path"]): detail.attrib
        for entry in document.iter("entry")
        if (detail := entry.find("wc-status")) is not None
    }
    for group in document.findall("changelist"):
        for entry in group.findall("entry"):
            entries[Path(entry.attrib["path"])]["changelist"] = group.attrib["name"]
    return entries


def inspect_paths(
    root: Path, paths: list[Path], entries: dict[Path, dict[str, str]], *, clean_eol: bool = False,
) -> list[str]:
    messages = []
    for path in paths:
        item = entries.get(path, {})
        change = item.get("item")
        props = item.get("props")
        name = path.as_posix()
        if props in {"modified", "conflicted"}:
            messages.append(f"{name}：SVN 属性有变化，用 svn diff --properties-only 查看。")
        if change == "unversioned":
            messages.append(f"{name}：未跟踪，没有 SVN 基线可对比。")
        elif change == "normal" and props in {"none", "normal"} and item.get("changelist"):
            messages.append(f"{name}：在本地更改列表 {item['changelist']} 中，文件和属性均无修改。")
        elif change in {"added", "deleted", "missing", "replaced", "conflicted", "obstructed", "incomplete"}:
            messages.append(f"{name}：SVN 状态为 {change}，需单独核对。")
        elif change == "modified" and item.get("tree-conflicted") != "true":
            path_in_wc = root / path
            if path_in_wc.is_file() and not path_in_wc.is_symlink():
                working = path_in_wc.read_bytes()
                base = svn(root, "cat", "-r", "BASE", "--", target_arg(path))
                if working != base and b"\0" not in working and normalize_eol(working) == normalize_eol(base):
                    try:
                        working.decode("utf-8")
                    except UnicodeDecodeError:
                        messages.append(f"{name}：文本有变更，请检查文件编码和换行。")
                        continue
                    if clean_eol and props in {"none", "normal"} and path_in_wc.read_bytes() == working:
                        path_in_wc.write_bytes(base)
                        messages.append(f"{name}：已恢复 SVN 基线的换行格式。")
                    else:
                        messages.append(f"{name}：内容差异仅为 LF/CRLF 换行。")
                elif not svn(root, "diff", "--ignore-properties", "--", target_arg(path)):
                    messages.append(f"{name}：SVN 未生成文本差异，请检查文件类型及工作副本状态。")
                else:
                    messages.append(f"{name}：文件有内容变更。")
    return messages


def ignore_generated(
    root: Path, paths: set[Path], entries: dict[Path, dict[str, str]], *, apply: bool,
) -> list[str]:
    messages = []
    groups: dict[Path, list[str]] = {}
    blocked: set[Path] = set()
    covered: set[Path] = set()
    for path in sorted(paths, key=lambda path: (len(path.parts), path.as_posix())):
        if any(parent in covered for parent in path.parents):
            continue
        item = entries.get(path, {}).get("item")
        if item == "ignored":
            covered.add(path)
            continue
        if item not in {None, "unversioned"}:
            continue
        parent = path.parent
        unversioned = [
            ancestor for ancestor in path.parents
            if ancestor != Path(".") and entries.get(ancestor, {}).get("item") not in {"normal", "modified"}
        ]
        if unversioned:
            ancestor = unversioned[-1]
            if entries.get(ancestor, {}).get("item") != "ignored":
                blocked.add(ancestor)
            continue
        if entries.get(parent, {}).get("tree-conflicted") == "true":
            blocked.add(parent)
            continue
        groups.setdefault(parent, []).append(path.name)
        covered.add(path)

    for parent, names in groups.items():
        props = ET.fromstring(svn(root, "proplist", "--xml", "--verbose", "--", target_arg(parent)))
        prop = props.find(".//property[@name='svn:ignore']")
        current = b""
        if prop is not None:
            value = prop.text or ""
            current = base64.b64decode(value) if prop.get("encoding") == "base64" else value.encode("utf-8")
        additions = [name for name in names if name.encode("utf-8") not in current.splitlines()]
        if not additions:
            continue
        if apply:
            # SVN rejects svn:ignore values containing mixed line endings.
            current = normalize_eol(current).replace(b"\r", b"\n")
            separator = b"" if not current or current.endswith(b"\n") else b"\n"
            value = current + separator + ("\n".join(additions) + "\n").encode("utf-8")
            with tempfile.NamedTemporaryFile(prefix="bulings-svn-ignore-", delete=False) as file:
                pending = Path(file.name)
            try:
                pending.write_bytes(value)
                svn(root, "propset", "svn:ignore", "--encoding", "UTF-8", "--file", str(pending),
                    "--", target_arg(parent))
            finally:
                pending.unlink(missing_ok=True)
        action = "已追加 svn:ignore" if apply else "可追加 svn:ignore"
        messages.append(f"{parent.as_posix()}：{action}（{', '.join(additions)}）。")
    for parent in sorted(blocked):
        messages.append(f"{parent.as_posix()}：父目录不可设置精确的 svn:ignore，已保留现状。")
    return messages
