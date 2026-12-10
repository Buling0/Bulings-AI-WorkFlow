import subprocess
from pathlib import Path

import pytest

from bulings import indie_tables
from bulings.install import install_workflow


def test_indie_table_export_keeps_previous_assets_on_failed_generation(tmp_path, monkeypatch):
    project = tmp_path / "Game"
    for folder in ("Assets", "ProjectSettings"):
        (project / folder).mkdir(parents=True)
    install_workflow(project, indie=True)
    generator = tmp_path / "Luban.dll"
    generator.touch()
    target = project / "Assets/_Game/Resources/BulingsConfig/game_tbdemo.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b'[{"id":1}]')

    exit_code = 1

    def generate(args, *, cwd, check):
        assert args[:7] == ["dotnet", str(generator), "-t", "client", "-d", "json", "--conf"]
        assert cwd == project / "GameData"
        assert check is False
        output = Path(args[-1].split("=", 1)[1])
        (output / target.name).write_bytes(b'[{"id":2}]')
        return subprocess.CompletedProcess(args, exit_code)

    monkeypatch.setattr(indie_tables.subprocess, "run", generate)
    with pytest.raises(RuntimeError, match="Luban 导表失败"):
        indie_tables.export_tables(str(project), str(generator))
    assert target.read_bytes() == b'[{"id":1}]'

    exit_code = 0
    assert indie_tables.export_tables(str(project), str(generator)) == [target.relative_to(project)]
    assert target.read_bytes() == b'[{"id":2}]'
