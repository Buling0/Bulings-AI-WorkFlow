"""Install the editor skills and start the project's existing Xiaoliang login."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from bulings.install import check_install_paths, install_workflow


def configure_codex_mcp(project: Path) -> None:
    target = project / ".codex" / "config.toml"
    check_install_paths(project, [target])
    server = project / ".cursor" / "skills" / "buling-bug" / "xiaoliang_mcp.py"
    entry = (
        "[mcp_servers.bulings-xiaoliang]\n"
        f"command = {json.dumps(sys.executable, ensure_ascii=False)}\n"
        f"args = {json.dumps([str(server), '--project', str(project)], ensure_ascii=False)}\n"
        "tool_timeout_sec = 120\n"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as stream:
            stream.write(entry)
    except FileExistsError:
        if target.read_text(encoding="utf-8-sig") != entry:
            print("已保留现有 .codex/config.toml。请检查小亮 MCP 配置，可按 README 合并服务。")
            return
    print("已配置 Codex 小亮 MCP。信任工程并重新打开 Codex 会话后可使用。")


def configure_xiaoliang(project: Path, *, login: bool) -> bool:
    skill = project / ".agents" / "skills" / "xiaoliang-pm"
    script = skill / "scripts" / "login.mjs"
    if not script.is_file():
        print("小亮待接入：请从团队渠道安装项目的小亮 Skill（缺少 scripts/login.mjs），再运行配置。")
        return False
    if not (skill / "scripts" / "detail.mjs").is_file():
        print("未检测到小亮详情脚本。读取工单详情需使用已授权的连接器或补齐项目脚本。")

    node = shutil.which("node")
    if node is None:
        print("小亮待接入：未找到 Node.js。安装 Node.js 后，请重新运行配置。")
        return False

    session = skill / ".session" / "token.txt"
    previous_session = session.stat() if session.is_file() else None
    if previous_session and previous_session.st_size and not login:
        print("检测到已有小亮会话文件，已跳过扫码。会话失效时用 --login 重新登录。")
        return True

    print("请按小亮登录脚本提示，用小闪扫码。", flush=True)
    result = subprocess.run([node, str(script)], cwd=project, check=False)
    current_session = session.stat() if session.is_file() else None
    if (
        result.returncode
        or not current_session
        or not current_session.st_size
        or (previous_session and current_session.st_mtime_ns == previous_session.st_mtime_ns)
    ):
        print("小亮登录未完成。修正登录脚本提示的问题后，可用 --login 重试。")
        return False
    print("小亮登录脚本已完成，项目会话文件已生成。")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="安装 Bulings 对话 Skill 并接入项目的小亮登录")
    parser.add_argument("--project", type=Path, required=True)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--login", action="store_true")
    options.add_argument("--skip-xiaoliang", action="store_true")
    parser.add_argument("--indie", action="store_true", help="新工程使用独游模式并安装调试工具包")
    parser.add_argument("--svn-ignore", action="store_true", help="追加本地生成物的 SVN 忽略规则")
    parser.add_argument("--svn-clean-eol", action="store_true", help="修复安装文件仅有的 SVN 换行差异")
    args = parser.parse_args(argv)

    project = args.project.resolve()
    try:
        result = install_workflow(project, indie=args.indie, svn_ignore=args.svn_ignore, svn_clean_eol=args.svn_clean_eol)
    except ValueError:
        print("安装未完成：请检查项目 .bulings/workflow.yaml 的格式。", file=sys.stderr)
        return 1
    except (OSError, RuntimeError) as error:
        print(f"安装未完成：{error}", file=sys.stderr)
        return 1

    print("基础 Skill 已安装。请用 Codex 或 Cursor 重新打开 Unity 工程。")
    print("Codex：$buling-ai、$buling-indie、$buling-bug；Cursor：/BulingAI、/BulingIndie、/BulingBug。")
    print("编辑器操作需接通 Unity MCP；SVN 提交需目标工作副本和提交权限。")
    if result.indie_tools_installed:
        print("已安装独游工具包。Unity 菜单：Tools > Bulings。")
    for message in result.svn_messages:
        print(message)
    if args.skip_xiaoliang or (result.indie_tools_installed and not args.login):
        return 0
    mcp_configured = True
    try:
        configure_codex_mcp(project)
    except (OSError, RuntimeError, UnicodeError) as error:
        print(f"无法写入 Codex 小亮 MCP 配置（{type(error).__name__}）。请按 README 配置。", file=sys.stderr)
        mcp_configured = False
    try:
        login_ready = configure_xiaoliang(project, login=args.login)
    except (OSError, KeyboardInterrupt):
        print("小亮登录未完成。基础 Skill 可以使用，可用 --login 重试。", file=sys.stderr)
        return 2
    return 0 if login_ready and mcp_configured else 2


if __name__ == "__main__":
    sys.exit(main())
