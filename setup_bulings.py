"""Prepare the repository Python environment for Windows one-click setup."""

from __future__ import annotations

import argparse
import subprocess
import sys
import venv
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="一键配置 Bulings 对话技能")
    parser.add_argument("project", nargs="?", help="Unity 工程路径")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--mcp-only", action="store_true", help="仅注册 MCP，保留工程 Skill")
    options.add_argument("--login", action="store_true", help="重新启动小亮扫码登录")
    options.add_argument("--skip-xiaoliang", action="store_true", help="只安装基础 Skill")
    parser.add_argument("--indie", action="store_true", help="新工程使用独游模式并安装调试工具包")
    parser.add_argument("--svn-ignore", action="store_true", help="追加本地生成物的 SVN 忽略规则")
    parser.add_argument("--svn-clean-eol", action="store_true", help="修复安装文件仅有的 SVN 换行差异")
    try:
        args = parser.parse_args()
        path = args.project or input("Unity 工程路径：").strip().strip('"')
        if not path:
            parser.error("请输入 Unity 工程路径。")
        project = Path(path).resolve()
        if not all((project / folder).is_dir() for folder in ("Assets", "ProjectSettings")):
            parser.error(f"目标目录必须包含 Assets 和 ProjectSettings：{project}")

        repo = Path(__file__).resolve().parent
        environment = repo / ".venv"
        python = environment / "Scripts" / "python.exe"
        if not python.is_file():
            print("正在创建工作流 Python 环境。", flush=True)
            venv.create(environment)
        check = 'import sys; sys.exit(sys.version_info < (3, 10))'
        if subprocess.run([str(python), "-c", check], cwd=repo).returncode:
            parser.error("仓库里的 .venv 需要使用 Python 3.10 或更新版本。")
        module_check = [str(python), "-c", "import importlib.util, sys; sys.exit(importlib.util.find_spec(sys.argv[1]) is None)"]
        required = {"yaml": "PyYAML"}
        if subprocess.run([str(python), "-c", "import sys; sys.exit(sys.version_info < (3, 11))"]).returncode:
            required["tomli"] = "tomli"
        missing = [pkg for mod, pkg in required.items() if subprocess.run([*module_check, mod], cwd=repo).returncode]
        if missing:
            print("正在安装工作流依赖。", flush=True)
            if subprocess.run([*module_check, "pip"], cwd=repo).returncode:
                subprocess.run([str(python), "-m", "ensurepip"], cwd=repo, check=True)
            subprocess.run([str(python), "-m", "pip", "install", *missing], cwd=repo, check=True)

        command = [str(python), "-m", "bulings.setup", "--project", str(project)]
        if args.mcp_only:
            command.append("--mcp-only")
        if args.login:
            command.append("--login")
        if args.skip_xiaoliang:
            command.append("--skip-xiaoliang")
        if args.indie:
            command.append("--indie")
        if args.svn_ignore:
            command.append("--svn-ignore")
        if args.svn_clean_eol:
            command.append("--svn-clean-eol")
        return subprocess.run(command, cwd=repo).returncode
    except SystemExit as error:
        return 1 if error.code else 0
    except (OSError, subprocess.CalledProcessError, EOFError, KeyboardInterrupt) as error:
        print(f"配置未完成（{type(error).__name__}）。请检查上方提示。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
