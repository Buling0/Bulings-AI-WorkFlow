from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from bulings import svn_install
from bulings.config import UnityMcpConfig, load_workflow_config, workflow_file

INSTALL_STATE = Path(".bulings/install-state.json")
INDIE_DEVTOOLS = Path("Packages/com.bulings.indie-devtools")
INDIE_FOUNDATION = Path("Packages/com.bulings.indie-foundation")
CODEX_SKILLS = ("buling-ai", "buling-bug", "buling-indie")
# Published contents for files that changed after older installs without a record.
LEGACY_BUG_SKILL = "54a5a5c2681d32c070b8796c0d0082d877728d908d7d4df15dfa863707c8e18c"
LEGACY_SKILL_HASHES = {
    ".agents/skills/buling-bug/SKILL.md": LEGACY_BUG_SKILL,
    ".cursor/skills/buling-bug/SKILL.md": LEGACY_BUG_SKILL,
    ".cursor/skills/buling-bug/svn_changelist.py": "716aa10f33fc3abfcbe4f812348025734539f7cec469d69fac6807ce7026decf",
    ".cursor/skills/indie-feature/SKILL.md": "cb73bd29369ff137ad4d8e2f92a2f9e20da84bc506f1886ca1a00e4c8cb33de1",
    ".cursor/skills/indie-feature/slice-spec-template.md": "da0b3db90b0c9b9349e3dabe0a8569b81ae097189384481228b5ae2025c4b9b8",
    ".cursor/skills/indie-feature/feature-doc-template.md": "4d0b311074b04725a5f4029febfcdd510f8b4cb08aa211e6133b9fd1e04e7209",
}


@dataclass(frozen=True)
class InstallResult:
    config_written: bool
    mcp_written: bool = False
    svn_messages: tuple[str, ...] = ()
    indie_tools_installed: bool = False


def package_root() -> Path:
    start = Path(__file__).resolve().parent
    for candidate in (start.parent, *start.parents):
        skills = candidate / "pack" / "skills"
        example = candidate / "pack" / "profiles" / "workflow.example.yaml"
        if skills.is_dir() and example.is_file():
            return candidate
    raise FileNotFoundError("找不到 pack/skills。请在仓库根目录执行 pip install -e .")


def is_unity_project(project_root: str | os.PathLike[str]) -> bool:
    root = Path(project_root)
    return (root / "Assets").is_dir() and (root / "ProjectSettings").is_dir()


def install_workflow(
    project_root: str | os.PathLike[str], *, indie: bool = False,
    svn_ignore: bool = False, svn_clean_eol: bool = False,
) -> InstallResult:
    root = Path(project_root).resolve()
    if not is_unity_project(root):
        raise RuntimeError(f"不是 Unity 工程（需要 Assets 和 ProjectSettings 目录）: {root}")

    pack = package_root() / "pack"
    skill_files = project_skill_files(pack)
    config_dest = workflow_file(root)
    state_dest = root / INSTALL_STATE
    mcp_dest = root / ".cursor" / "mcp.json"
    check_install_paths(root, [config_dest, state_dest, mcp_dest])
    config = load_workflow_config(root)
    config_written = not config_dest.exists()
    if indie and not config_written and config.mode != "indie":
        raise RuntimeError("工程已有工作模式配置。请先将 .bulings/workflow.yaml 的 mode 改为 indie。")
    indie_tools = indie or config.mode == "indie"
    files = skill_files.copy()
    starter_files: set[Path] = set()
    if indie_tools:
        for name, dest, expected in (
            ("indie-devtools", INDIE_DEVTOOLS, "package.json"),
            ("indie-foundation", INDIE_FOUNDATION, "package.json"),
            ("indie-project", Path("."), "Assets/_Game/HotUpdate/GameEntry.cs"),
        ):
            source_dir = pack / "unity" / name
            if not (source_dir / expected).is_file():
                raise RuntimeError(f"找不到独游基线：{source_dir / expected}")
            collection = {
                dest / source.relative_to(source_dir): source
                for source in source_dir.rglob("*") if source.is_file()
            }
            files.update(collection)
            if name == "indie-project":
                starter_files.update(collection)
    check_install_paths(root, [root / path for path in files])

    previous = {}
    if state_dest.exists():
        try:
            previous = json.loads(state_dest.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError) as error:
            raise RuntimeError(f"无法读取 Skill 安装记录：{INSTALL_STATE.as_posix()}") from error
        if not isinstance(previous, dict) or not all(isinstance(value, str) for value in previous.values()):
            raise RuntimeError(f"Skill 安装记录格式无效：{INSTALL_STATE.as_posix()}")

    updates: dict[Path, tuple[str | None, bytes]] = {}
    installed = {}
    conflicts = []
    for path, source in files.items():
        data = source.read_bytes()
        fingerprint = skill_fingerprint(data)
        installed[path.as_posix()] = fingerprint
        target = root / path
        if path in starter_files and (path.as_posix() in previous or target.exists()):
            continue
        if not target.exists():
            updates[target] = (None, data)
            continue
        existing = target.read_bytes()
        existing_fingerprint = skill_fingerprint(existing)
        if existing_fingerprint == fingerprint:
            continue
        known = previous.get(path.as_posix(), LEGACY_SKILL_HASHES.get(path.as_posix()))
        if existing_fingerprint != known:
            conflicts.append(path.as_posix())
            continue

        updates[target] = (existing_fingerprint, data)
    if conflicts:
        raise RuntimeError("发现本地修改或无法确认来源的同名文件，请核对后再更新：\n" + "\n".join(sorted(conflicts)))

    svn_messages = []
    if svn_install.in_working_copy(root):
        try:
            folders = [Path(name) for name in (".cursor", ".agents", ".bulings") if (root / name).exists()]
            entries = svn_install.status(root, folders, recursive=True)
            paths = set(skill_files) | {INSTALL_STATE, config_dest.relative_to(root), mcp_dest.relative_to(root)}
            candidates = generated_paths(root, set(skill_files))
            svn_messages.extend(
                svn_install.inspect_paths(root, sorted(paths | candidates), entries, clean_eol=svn_clean_eol)
            )
            svn_messages.extend(svn_install.ignore_generated(root, candidates, entries, apply=svn_ignore))
        except RuntimeError as error:
            if svn_ignore or svn_clean_eol:
                raise
            svn_messages.append(str(error))
    elif svn_ignore or svn_clean_eol:
        raise RuntimeError("目标工程不在 SVN 工作副本中。")

    for target, (expected, data) in updates.items():
        existing = target.read_bytes() if target.exists() else None
        if existing is not None and skill_fingerprint(existing) == skill_fingerprint(data):
            continue
        if (skill_fingerprint(existing) if existing is not None else None) != expected:
            raise RuntimeError(f"安装期间文件发生改动：{target.relative_to(root).as_posix()}")
        if existing is not None:
            # Use the latest checkout line endings, including any SVN repair above.
            data = svn_install.normalize_eol(data)
            if b"\r\n" in existing and b"\n" not in existing.replace(b"\r\n", b""):
                data = data.replace(b"\n", b"\r\n")
        write_install_file(target, data)

    state_data = (json.dumps(previous | installed, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if not state_dest.exists() or state_dest.read_bytes() != state_data:
        write_install_file(state_dest, state_data)
    if config_written:
        if config_dest.exists():
            raise RuntimeError("安装期间出现了项目配置，请检查 mode 后重试。")
        template = (pack / "profiles" / "workflow.example.yaml").read_bytes()
        if indie:
            template = template.replace(b"mode: work", b"mode: indie", 1)
        write_install_file(config_dest, template)
        config = load_workflow_config(root)

    mcp_written = install_unity_mcp(root, config.unity_mcp)
    install_bug_batch_hooks(root)
    return InstallResult(config_written, mcp_written, tuple(svn_messages), indie_tools)


def project_skill_files(pack: Path) -> dict[Path, Path]:
    skills = pack / "skills"
    files = {
        Path(".cursor/skills") / source.relative_to(skills): source
        for source in skills.rglob("*")
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc"
    }
    files.update({
        Path(".cursor/commands") / source.name: source
        for source in (pack / "commands").glob("*.md")
        if source.is_file()
    })
    for name in CODEX_SKILLS:
        files[Path(".agents/skills") / name / "SKILL.md"] = skills / name / "SKILL.md"
    files[Path(".cursor/skills/buling-bug/xiaoliang.py")] = Path(__file__).with_name("xiaoliang.py")
    files[Path(".cursor/skills/buling-bug/xiaoliang_mcp.py")] = Path(__file__).with_name("xiaoliang_mcp.py")
    return files


def install_bug_batch_hooks(root: Path) -> None:
    """Merge the batch completion hooks without replacing existing user hooks."""
    targets = [root / ".codex/hooks.json", root / ".cursor/hooks.json"]
    check_install_paths(root, targets)
    base = "python .cursor/skills/buling-bug/batch_progress.py --project . hook"
    adapters = [
        {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": f"{base} codex prompt"}]}],
         "Stop": [{"hooks": [{"type": "command", "command": f"{base} codex stop"}]}],
         "Interrupt": [{"hooks": [{"type": "command", "command": f"{base} codex interrupt"}]}]},
        {"beforeSubmitPrompt": [{"command": f"{base} cursor prompt"}],
         "stop": [{"command": f"{base} cursor stop", "loop_limit": 30}]},
    ]
    for index, (target, specs) in enumerate(zip(targets, adapters)):
        original = target.read_bytes() if target.exists() else None
        try:
            document = json.loads(original.decode("utf-8-sig")) if original is not None else ({"version": 1} if index else {})
            hooks = document.setdefault("hooks", {})
            if not isinstance(hooks, dict):
                raise ValueError("hooks")
            changed = False
            for event, handlers in specs.items():
                existing = hooks.setdefault(event, [])
                if not isinstance(existing, list):
                    raise ValueError(event)
                for handler in handlers:
                    if handler not in existing:
                        existing.append(handler)
                        changed = True
        except (ValueError, TypeError, AttributeError) as error:
            raise RuntimeError(f"无法合并批量修复 Hook：{target}") from error
        if changed:
            data = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            if target.exists() and target.read_bytes() != original:
                raise RuntimeError(f"Hook 配置在安装期间发生改动：{target}")
            write_install_file(target, data)


def generated_paths(root: Path, files: set[Path]) -> set[Path]:
    caches = {path.parent / "__pycache__" for path in files if path.suffix == ".py"}
    paths = files | caches | {INSTALL_STATE, Path(".bulings/runs"), Path(".bulings/bug-batches"), Path(".agents/skills/xiaoliang-pm/.session")}
    skill_dirs = {Path(*path.parts[:3]) for path in files if path.parts[1] == "skills"}
    containers = {Path(".cursor/skills"), Path(".cursor/commands"), Path(".agents/skills")}
    owned_dirs = {parent for path in files for parent in path.parents} | caches
    for path in skill_dirs | containers:
        directory = root / path
        if not directory.exists() or all(
            not child.is_symlink() and (
                child.relative_to(root) in (owned_dirs if child.is_dir() else files)
                or (child.suffix == ".pyc" and child.parent.relative_to(root) in caches)
            )
            for child in directory.rglob("*")
        ):
            paths.add(path)
    return paths


def check_install_paths(root: Path, targets: list[Path]) -> None:
    for target in targets:
        parents = target.relative_to(root).parents
        if any(
            (root / parent).is_symlink() or ((root / parent).exists() and not (root / parent).is_dir())
            for parent in parents if parent != Path(".")
        ) or target.resolve() != target or (target.exists() and not target.is_file()):
            raise RuntimeError(f"安装路径被占用：{target.relative_to(root).as_posix()}")


def skill_fingerprint(data: bytes) -> str:
    return hashlib.sha256(svn_install.normalize_eol(data)).hexdigest()


def write_install_file(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".bulings-install-", dir=target.parent, delete=False) as file:
        pending = Path(file.name)
    try:
        pending.write_bytes(data)
        if target.exists():
            pending.chmod(target.stat().st_mode)
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def mcp_server_entry(mcp: UnityMcpConfig) -> dict[str, object] | None:
    if mcp.command.strip():
        return {"command": mcp.command, "args": list(mcp.args)}
    if mcp.url.strip():
        return {"url": mcp.url}
    return None


def install_unity_mcp(root: Path, mcp: UnityMcpConfig) -> bool:
    """把 Unity MCP 合并写入 <工程>/.cursor/mcp.json，只动 mcp.server 这一项。

    已存在同名条目时不覆盖（用户可能手改过）；文件无法解析时不动它。
    """
    entry = mcp_server_entry(mcp)
    if not mcp.enabled or entry is None:
        return False
    target = root / ".cursor" / "mcp.json"
    data: dict[str, object] = {}
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return False
        if not isinstance(loaded, dict):
            return False
        data = loaded
    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
    if not isinstance(servers, dict) or mcp.server in servers:
        return False
    servers[mcp.server] = entry
    data["mcpServers"] = servers
    write_install_file(target, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return True
