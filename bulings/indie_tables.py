"""Run the project's Luban schema and publish JSON assets after successful generation."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from bulings.config import load_workflow_config
from bulings.install import check_install_paths, is_unity_project, write_install_file


def export_tables(project: str, luban_dll: str | None = None) -> list[Path]:
    root = Path(project).resolve()
    if not is_unity_project(root) or load_workflow_config(root).mode != "indie":
        raise RuntimeError("导表需要已配置为 indie 的 Unity 工程。")
    data = root / "GameData"
    config = data / "luban.conf"
    if not config.is_file():
        raise RuntimeError("找不到 GameData/luban.conf，请先安装独游基线。")
    dll = Path(luban_dll).resolve() if luban_dll else data / "Tools/Luban/Luban.dll"
    if not dll.is_file():
        raise RuntimeError(f"找不到 Luban.dll。请用 --luban-dll 指定官方 Luban v5.1.0：{dll}")

    with tempfile.TemporaryDirectory(prefix="bulings-luban-") as directory:
        generated = Path(directory)
        try:
            result = subprocess.run(
                ["dotnet", str(dll), "-t", "client", "-d", "json", "--conf", str(config),
                 "-x", f"outputDataDir={generated}"],
                cwd=data, check=False,
            )
        except FileNotFoundError as error:
            raise RuntimeError("找不到 dotnet。Luban v5.1.0 需要 .NET 8。") from error
        if result.returncode:
            raise RuntimeError(f"Luban 导表失败（退出码 {result.returncode}）。")
        files = sorted(generated.rglob("*.json"))
        if not files:
            raise RuntimeError("Luban 没有生成 JSON，请检查 client 目标和数据定义。")
        output = Path("Assets/_Game/Resources/BulingsConfig")
        targets = [output / file.relative_to(generated) for file in files]
        check_install_paths(root, [root / target for target in targets])
        for file, relative in zip(files, targets):
            target = root / relative
            content = file.read_bytes()
            if not target.exists() or target.read_bytes() != content:
                write_install_file(target, content)
        return targets
