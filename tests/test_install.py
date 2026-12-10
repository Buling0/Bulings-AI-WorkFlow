import tempfile
from pathlib import Path

import pytest

from bulings.install import install_workflow


def _unity_project(root: Path) -> None:
    (root / "Assets").mkdir()
    (root / "ProjectSettings").mkdir()


def test_init_preserves_edited_skills_and_keeps_existing_workflow() -> None:
    with tempfile.TemporaryDirectory(prefix="bulings-install-") as directory:
        project = Path(directory)
        _unity_project(project)

        first = install_workflow(project)
        assert first.config_written is True
        skill_path = project / ".cursor" / "skills" / "work-feature" / "SKILL.md"
        indie_path = project / ".cursor" / "skills" / "indie-feature" / "SKILL.md"
        config_path = project / ".bulings" / "workflow.yaml"
        assert skill_path.is_file()
        assert indie_path.is_file()
        assert "mode: work" in config_path.read_text(encoding="utf-8")
        assert "独游" in config_path.read_text(encoding="utf-8")
        assert "GameDesigns" in config_path.read_text(encoding="utf-8")
        assert "策划案" in skill_path.read_text(encoding="utf-8")
        assert "建立框架" in indie_path.read_text(encoding="utf-8")
        for name in ("frameworks.md", "framework-template.md", "slice-spec-template.md", "feature-doc-template.md"):
            assert (indie_path.parent / name).is_file()
        design_skill = project / ".cursor" / "skills" / "indie-design" / "SKILL.md"
        assert design_skill.is_file()
        assert "选项" in design_skill.read_text(encoding="utf-8")
        for name in ("dimensions.md", "design-template.md"):
            assert (design_skill.parent / name).is_file()

        config_path.write_text("mode: indie\n", encoding="utf-8")
        original = skill_path.read_bytes()
        skill_path.write_text("local edit\n", encoding="utf-8")

        with pytest.raises(RuntimeError, match=r"work-feature/SKILL\.md"):
            install_workflow(project)
        assert skill_path.read_text(encoding="utf-8") == "local edit\n"
        skill_path.write_bytes(original)

        second = install_workflow(project)
        assert second.config_written is False
        assert config_path.read_text(encoding="utf-8") == "mode: indie\n"
        installed_skill = skill_path.read_text(encoding="utf-8")
        assert "策划案" in installed_skill
        command_path = project / ".cursor" / "commands" / "BulingAI.md"
        entry_skill = project / ".cursor" / "skills" / "buling-ai" / "SKILL.md"
        assert command_path.is_file()
        assert "buling-ai/SKILL.md" in command_path.read_text(encoding="utf-8")
        assert entry_skill.is_file()
        assert "disable-model-invocation: true" in entry_skill.read_text(encoding="utf-8")
        for name in ("buling-ai", "buling-indie", "buling-bug"):
            cursor_skill = project / ".cursor" / "skills" / name / "SKILL.md"
            codex_skill = project / ".agents" / "skills" / name / "SKILL.md"
            assert codex_skill.read_bytes() == cursor_skill.read_bytes()
        assert (project / ".cursor" / "commands" / "BulingBug.md").is_file()
        alias = project / ".cursor" / "commands" / "BuingBug.md"
        assert ".cursor/commands/BulingBug.md" in alias.read_text(encoding="utf-8")
        bug_skill = project / ".agents" / "skills" / "buling-bug" / "SKILL.md"
        assert "/BuingBug" in bug_skill.read_text(encoding="utf-8").split("---", 2)[1]
        assert (project / ".cursor" / "commands" / "BulingIndie.md").is_file()


def test_init_upgrades_only_managed_files_and_preserves_eol(tmp_path, monkeypatch) -> None:
    from bulings import install

    project = tmp_path / "project"
    project.mkdir()
    _unity_project(project)
    relative = Path(".cursor/skills/work-feature/SKILL.md")
    source = tmp_path / "SKILL.md"
    source.write_bytes(b"version one\n")
    monkeypatch.setattr(install, "project_skill_files", lambda pack: {relative: source})

    target = project / relative
    target.parent.mkdir(parents=True)
    # A legacy installation with identical content can be adopted without rewriting it.
    target.write_bytes(b"version one\r\n")
    extra = target.with_name("project-rules.md")
    extra.write_bytes(b"project rules\n")
    before = target.stat().st_mtime_ns
    install_workflow(project)
    assert target.stat().st_mtime_ns == before

    source.write_bytes(b"version two\n")
    install_workflow(project)
    assert target.read_bytes() == b"version two\r\n"
    assert extra.read_bytes() == b"project rules\n"
    before = target.stat().st_mtime_ns
    install_workflow(project)
    assert target.stat().st_mtime_ns == before


def test_init_rejects_a_directory_that_is_not_a_unity_project() -> None:
    with tempfile.TemporaryDirectory(prefix="bulings-not-unity-") as directory:
        with pytest.raises(RuntimeError, match="Unity 工程"):
            install_workflow(directory)


def test_indie_init_installs_packages_and_preserves_game_files(tmp_path, capsys) -> None:
    import json

    from bulings.cli import main
    from bulings.config import load_workflow_config

    _unity_project(tmp_path)
    args = ["init", "--project", str(tmp_path)]
    assert main([*args, "--indie"]) == 0
    assert "Tools > Bulings" in capsys.readouterr().out
    assert load_workflow_config(tmp_path).mode == "indie"
    for name in ("com.bulings.indie-foundation", "com.bulings.indie-devtools"):
        metadata = tmp_path / "Packages" / name / "package.json"
        assert json.loads(metadata.read_text(encoding="utf-8"))["name"] == name
    game_entry = tmp_path / "Assets/_Game/HotUpdate/GameEntry.cs"
    table = tmp_path / "GameData/Data/demo.csv"
    assert "GameEntry" in game_entry.read_text(encoding="utf-8")
    game_entry.write_bytes(b"// project owned game entry\n")
    table.unlink()
    assert main(args) == 0
    assert game_entry.read_bytes() == b"// project owned game entry\n"
    assert not table.exists()


def test_indie_init_does_not_switch_an_existing_work_project(tmp_path) -> None:
    _unity_project(tmp_path)
    install_workflow(tmp_path)
    with pytest.raises(RuntimeError, match="已有工作模式配置"):
        install_workflow(tmp_path, indie=True)
    assert not (tmp_path / "Packages/com.bulings.indie-foundation").exists()


def test_init_merges_unity_mcp_without_overwriting() -> None:
    import json

    with tempfile.TemporaryDirectory(prefix="bulings-mcp-") as directory:
        project = Path(directory)
        _unity_project(project)
        mcp_path = project / ".cursor" / "mcp.json"
        mcp_path.parent.mkdir()
        mcp_path.write_text(json.dumps({"mcpServers": {"other": {"url": "http://x"}}}), encoding="utf-8")

        first = install_workflow(project)
        assert first.mcp_written is True
        servers = json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]
        assert servers["other"] == {"url": "http://x"}
        assert servers["unity"]["url"].startswith("http://")
        assert (project / ".cursor" / "skills" / "client-split" / "SKILL.md").is_file()

        servers["unity"] = {"url": "http://custom"}
        mcp_path.write_text(json.dumps({"mcpServers": servers}), encoding="utf-8")
        assert install_workflow(project).mcp_written is False
        assert json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]["unity"] == {"url": "http://custom"}


def test_init_skips_mcp_when_disabled() -> None:
    with tempfile.TemporaryDirectory(prefix="bulings-mcp-off-") as directory:
        project = Path(directory)
        _unity_project(project)
        (project / ".bulings").mkdir()
        (project / ".bulings" / "workflow.yaml").write_text("unity:\n  mcp:\n    enabled: false\n", encoding="utf-8")
        assert install_workflow(project).mcp_written is False
        assert not (project / ".cursor" / "mcp.json").exists()


def test_mcp_entry_prefers_stdio_command_over_url() -> None:
    from bulings.config import UnityMcpConfig
    from bulings.install import mcp_server_entry

    stdio = mcp_server_entry(UnityMcpConfig(command="uvx unity-mcp", args=["--port", "8080"], url="http://ignored"))
    assert stdio == {"command": "uvx unity-mcp", "args": ["--port", "8080"]}
    assert mcp_server_entry(UnityMcpConfig(command="", url="http://x/mcp")) == {"url": "http://x/mcp"}
    assert mcp_server_entry(UnityMcpConfig(command="  ", url="   ")) is None


def test_init_writes_stdio_entry_from_config_and_custom_server_name() -> None:
    import json

    with tempfile.TemporaryDirectory(prefix="bulings-mcp-stdio-") as directory:
        project = Path(directory)
        _unity_project(project)
        (project / ".bulings").mkdir()
        (project / ".bulings" / "workflow.yaml").write_text(
            "unity:\n"
            "  mcp:\n"
            "    enabled: true\n"
            "    server: unity_editor\n"
            "    command: uvx\n"
            "    args: [unity-mcp, --port, '8080']\n",
            encoding="utf-8",
        )
        assert install_workflow(project).mcp_written is True
        servers = json.loads((project / ".cursor" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        assert servers["unity_editor"] == {"command": "uvx", "args": ["unity-mcp", "--port", "8080"]}


def test_init_leaves_a_broken_mcp_json_alone() -> None:
    with tempfile.TemporaryDirectory(prefix="bulings-mcp-broken-") as directory:
        project = Path(directory)
        _unity_project(project)
        mcp_path = project / ".cursor" / "mcp.json"
        mcp_path.parent.mkdir()
        mcp_path.write_text("{ not json", encoding="utf-8")

        assert install_workflow(project).mcp_written is False
        assert mcp_path.read_text(encoding="utf-8") == "{ not json"
