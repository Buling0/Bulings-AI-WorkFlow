from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field

from bulings.config import RunOverrides
from bulings.install import install_workflow, is_unity_project

HELP_TEXT = """用法
  bulings init --project <Unity工程> [--indie] [--svn-ignore] [--svn-clean-eol]
  bulings indie-tables --project <Unity工程> [--luban-dll <Luban.dll>]
  bulings svn-check --project <Unity工程> --file <文件或目录> [--file <路径> ...] [--svn-clean-eol]
  bulings design --project <Unity工程> --idea <灵感文件或一段文字> [--name <策划案名>] [--model <模型>]
  bulings design --project <Unity工程> --name <策划案名> --decide <选项id>[,<选项id>] [--note "补充想法"] [--model <模型>]
  bulings design --project <Unity工程> --name <策划案名> --finish [--force]
  bulings design --project <Unity工程> --name <策划案名> --history [--json]
  bulings run --project <Unity工程> (--design <策划案> | --bug <bug单链接>) [--prefab <预制体> ...] [--name <功能名>] [--dev-spec <路径>] [--feature-doc <路径>] [--no-dev-spec] [--no-feature-doc] [--no-framework] [--no-flow] [--model <模型>]
  bulings split --project <Unity工程> --design <策划案> [--name <功能名>] [--output <路径>] [--model <模型>]
  bulings kb --project <Unity工程> --action <init|update|check> [--name <功能名>] [--model <模型>]
  bulings resume --project <Unity工程> --run <slug> [--confirm-flow | --no-flow]
  bulings bug-commit --project <Unity工程> --run <slug> --file <修复文件> [--file <修复文件> ...]
  bulings bug-list --project <Unity工程> [--assignee-id <小亮用户ID>]
  bulings bug-status --project <Unity工程> --mark <单号>
  bulings bug-attachments --project <Unity工程> --mark <单号>
  bulings status --project <Unity工程> [--json]
  bulings doctor --project <Unity工程>
  bulings audit --project <Unity工程> [--json]

模式
  workflow.yaml 的 mode: work 时按任务清单做功能，至少要给一个 --prefab。
  mode: indie 时先用 design 迭代出策划案，第一次 run 再建框架（.bulings/indie/framework.json），
  然后按切片做功能；run 可以不给 --prefab。

策划案迭代（仅 mode: indie）
  --idea 起第一轮，之后用 --decide 选选项、--note 补充想法，--finish 定稿。
  --finish 要求四个维度都确认，确实要放行加 --force。
  --history 回看每轮的选项和选择（不启动 Agent，加 --json 输出机器可读结果）。
  不带 --idea/--decide/--note/--finish/--history 时只打印当前进度和可选选项。

只读命令
  status  一屏看完策划案、框架、运行和下一步（--json 输出机器可读结果）。
  doctor  检查工程、workflow.yaml、Skill、密钥、Unity MCP 和框架状态。
  audit   看工作区改动有没有碰 protectedPaths、.meta 或 codeRoots 之外的文件。

流程图门禁（工作模式）
  分析阶段会写 .bulings/runs/<功能名>/flow.md（页面交互 + 数据流），写完停在 flow 阶段。
  看完图后 resume --confirm-flow 才进入写代码；--no-flow 跳过这张图。
  关掉整条门禁：workflow.yaml 的 docs.flow.enabled: false。

环境变量
  CURSOR_API_KEY   Cursor 用户 API key

退出码
  0  完成
  1  未能启动（参数、配置、密钥或 CursorAgentError）；doctor 有 FAIL；audit 有错误级问题
  2  已开始但没有完成（Agent 失败、任务阻塞，或 tasks.json / framework.json / design.json 不合法）"""


class BulingsUsageError(Exception):
    def __init__(self, message: str, show_help: bool = False) -> None:
        super().__init__(message)
        self.show_help = show_help


class BulingsParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        translated, show_help = _translate_argparse_error(message)
        raise BulingsUsageError(translated, show_help)


@dataclass
class ParsedArgs:
    command: str | None = None
    project: str | None = None
    design: str | None = None
    bug: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    bug_title: str | None = None
    mark: str | None = None
    assignee_id: str | None = None
    prefabs: list[str] = field(default_factory=list)
    name: str | None = None
    dev_spec: str | None = None
    feature_doc: str | None = None
    no_dev_spec: bool = False
    no_feature_doc: bool = False
    no_framework: bool = False
    no_flow: bool = False
    indie: bool = False
    luban_dll: str | None = None
    svn_ignore: bool = False
    svn_clean_eol: bool = False
    confirm_flow: bool = False
    model: str | None = None
    run: str | None = None
    output: str | None = None
    action: str | None = None
    idea: str | None = None
    decide: str | None = None
    note: str | None = None
    finish: bool = False
    force: bool = False
    history: bool = False
    json: bool = False
    help: bool = False


def main(argv: list[str] | None = None) -> int:
    try:
        return dispatch(sys.argv[1:] if argv is None else argv)
    except BulingsUsageError as error:
        print(error, file=sys.stderr)
        if error.show_help:
            print_help()
        return 1
    except Exception as error:
        if _is_cursor_agent_error(error):
            retryable = str(getattr(error, "is_retryable", False)).lower()
            message = getattr(error, "message", None) or str(error)
            print(f"启动失败：{message}，可重试={retryable}", file=sys.stderr)
            return 1
        print(str(error), file=sys.stderr)
        return 1


def entry() -> None:
    sys.exit(main())


def dispatch(argv: list[str]) -> int:
    if argv and argv[0] == "delivery":
        from bulings.delivery.cli import dispatch_delivery

        return dispatch_delivery(argv[1:])

    args = parse_args(argv)
    if args.help or not args.command:
        print_help()
        return 0 if args.help else 1

    if not args.project:
        print("缺少 --project <Unity工程>", file=sys.stderr)
        return 1
    project = os.path.abspath(args.project)

    if args.indie and args.command != "init":
        raise BulingsUsageError("--indie 仅适用于 init")
    if args.luban_dll is not None and args.command != "indie-tables":
        raise BulingsUsageError("--luban-dll 仅适用于 indie-tables")
    if args.svn_ignore and args.command != "init":
        raise BulingsUsageError("--svn-ignore 仅适用于 init")
    if args.svn_clean_eol and args.command not in {"init", "svn-check"}:
        raise BulingsUsageError("--svn-clean-eol 仅适用于 init 和 svn-check")
    if args.command == "init":
        return init_command(project, indie=args.indie, svn_ignore=args.svn_ignore, svn_clean_eol=args.svn_clean_eol)
    if args.command == "indie-tables":
        from bulings.indie_tables import export_tables

        for path in export_tables(project, args.luban_dll):
            print(f"Luban 配置：{path.as_posix()}")
        return 0
    if args.command == "svn-check":
        return svn_check_command(args, project)
    if args.command == "run":
        return run_command(args, project)
    if args.command == "design":
        return design_command(args, project)
    if args.command == "split":
        return split_command(args, project)
    if args.command == "kb":
        return kb_command(args, project)
    if args.command == "resume":
        return resume_command(args, project)
    if args.command == "bug-commit":
        from bulings.bug_svn import commit_verified_bug
        return commit_verified_bug(project, args.run, args.files, args.bug_title)
    if args.command == "bug-list":
        from bulings.xiaoliang import list_assigned_bugs

        print(json.dumps(list_assigned_bugs(project, args.assignee_id), ensure_ascii=False))
        return 0
    if args.command == "bug-status":
        from bulings.xiaoliang import XiaoliangError, update_from_session
        try:
            print(update_from_session(project, args.mark or ""))
            return 0
        except XiaoliangError as error:
            print(str(error), file=sys.stderr)
            return 1
    if args.command == "bug-attachments":
        from bulings.xiaoliang import XiaoliangError, download_attachment, list_attachments
        from pathlib import Path
        import tempfile
        try:
            files = list_attachments(project, args.mark or "")
            if not files:
                print("工单没有附件。")
                return 0
            folder = Path(tempfile.mkdtemp(prefix="bulings-attachments-"))
            failed = False
            for index, item in enumerate(files, 1):
                if not isinstance(item, dict):
                    print(f"附件 {index} 数据无效", file=sys.stderr)
                    failed = True
                    continue
                suffix = Path(str(item.get("name", ""))).suffix.lower()
                suffix = suffix if re.fullmatch(r"\.[a-z0-9]{1,8}", suffix) else ".bin"
                try:
                    target = download_attachment(item, folder / f"attachment-{index}{suffix}")
                    print(f"附件 {index}: {target}")
                except XiaoliangError as error:
                    print(f"附件 {index}: {error}", file=sys.stderr)
                    failed = True
            print("附件保存在临时目录，可能含敏感信息；使用后按项目规则清理。")
            return 2 if failed else 0
        except XiaoliangError as error:
            print(str(error), file=sys.stderr)
            return 1
    if args.command == "status":
        return status_command(args, project)
    if args.command == "doctor":
        return doctor_command(args, project)
    if args.command == "audit":
        return audit_command(args, project)

    print(f"未知命令: {args.command}", file=sys.stderr)
    print_help()
    return 1


def init_command(
    project: str, *, indie: bool = False, svn_ignore: bool = False, svn_clean_eol: bool = False,
) -> int:
    if not is_unity_project(project):
        print(f"不是 Unity 工程（需要 Assets 和 ProjectSettings 目录）: {project}", file=sys.stderr)
        return 1
    result = install_workflow(project, indie=indie, svn_ignore=svn_ignore, svn_clean_eol=svn_clean_eol)
    print(f"已安装 Skill 到 {os.path.join(project, '.cursor', 'skills')}")
    print(f"已安装 Codex 工作、独游和 bug 修复 Skill 到 {os.path.join(project, '.agents', 'skills')}")
    print(f"已安装快捷指令到 {os.path.join(project, '.cursor', 'commands')}（对话里输入 /BulingAI）")
    if result.indie_tools_installed:
        print("已安装独游工具包。Unity 菜单：Tools > Bulings。")
    if result.mcp_written:
        print(f"已写入 Unity MCP 配置 {os.path.join(project, '.cursor', 'mcp.json')}（需要在 Unity 里启动对应的 MCP 服务）")
    config_path = os.path.join(project, ".bulings", "workflow.yaml")
    if result.config_written:
        print(f"已写入 {config_path}")
    else:
        print(f"已保留现有 {config_path}")
    for message in result.svn_messages:
        print(message)
    return 0


def svn_check_command(args: ParsedArgs, project: str) -> int:
    from pathlib import Path

    from bulings import svn_install

    root = Path(project).resolve()
    if not args.files:
        raise BulingsUsageError("请通过 --file 指定要核对的 SVN 文件或目录")
    if not svn_install.in_working_copy(root):
        raise BulingsUsageError("目标工程不在 SVN 工作副本中。")
    paths = []
    for name in args.files:
        path = root / name
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or path.is_symlink():
            raise BulingsUsageError(f"请指定工作副本内的普通路径：{name}")
        relative = resolved.relative_to(root)
        if any(part in {".svn", ".git"} for part in relative.parts):
            raise BulingsUsageError(f"请指定工作副本内的普通路径：{name}")
        if relative not in paths:
            paths.append(relative)
    entries = svn_install.status(root, paths)
    messages = svn_install.inspect_paths(root, paths, entries, clean_eol=args.svn_clean_eol)
    for message in messages:
        print(message)
    if not messages:
        print("指定路径没有检测到 SVN 内容或属性修改。")
    return 0


def run_command(args: ParsedArgs, project: str) -> int:
    if not args.design and not args.bug:
        print("缺少 --design <策划案> 或 --bug <bug单链接>", file=sys.stderr)
        return 1
    if args.design and args.bug:
        print("--design 和 --bug 只能二选一", file=sys.stderr)
        return 1
    from bulings.runner import RunCommand, run_workflow

    if args.bug:
        from bulings.runner import run_bug_batch
        return run_bug_batch(project, args.bug, args.prefabs, args.model, args.no_flow)
    return run_workflow(
        RunCommand(
            project=project,
            design=args.design,
            bug_url=None,
            prefabs=args.prefabs,
            name=args.name,
            overrides=RunOverrides(
                model=args.model,
                dev_spec_path=args.dev_spec,
                feature_doc_path=args.feature_doc,
                no_dev_spec=args.no_dev_spec,
                no_feature_doc=args.no_feature_doc,
                no_framework=args.no_framework,
                no_flow=args.no_flow,
            ),
        )
    )


def design_command(args: ParsedArgs, project: str) -> int:
    if not (args.idea or args.decide or args.note or args.finish or args.history or args.name):
        print("至少给 --idea <灵感文件或文字>、--name <策划案名>、--history 或 --decide <选项 id> 其中之一", file=sys.stderr)
        return 1
    from bulings.runner import DesignCommand, design_workflow

    return design_workflow(
        DesignCommand(
            project=project,
            idea=args.idea,
            name=args.name,
            decide=args.decide,
            note=args.note,
            finish=args.finish,
            force=args.force,
            history=args.history,
            json=args.json,
            model=args.model,
        )
    )


def split_command(args: ParsedArgs, project: str) -> int:
    if not args.design:
        print("缺少 --design <策划案>", file=sys.stderr)
        return 1
    from bulings.runner import SplitCommand, split_workflow

    return split_workflow(
        SplitCommand(project=project, design=args.design, name=args.name, output=args.output, model=args.model)
    )


def kb_command(args: ParsedArgs, project: str) -> int:
    if not args.action:
        print("缺少 --action <init|update|check>", file=sys.stderr)
        return 1
    from bulings.runner import KnowledgeCommand, knowledge_workflow

    return knowledge_workflow(KnowledgeCommand(project=project, action=args.action, name=args.name, model=args.model))


def resume_command(args: ParsedArgs, project: str) -> int:
    if not args.run:
        print("缺少 --run <slug>", file=sys.stderr)
        return 1
    from bulings.runner import ResumeCommand, resume_workflow

    return resume_workflow(
        ResumeCommand(project=project, slug=args.run, confirm_flow=args.confirm_flow, no_flow=args.no_flow)
    )


def status_command(args: ParsedArgs, project: str) -> int:
    from bulings.runner import StatusCommand, status_workflow

    return status_workflow(StatusCommand(project=project, as_json=args.json))


def doctor_command(args: ParsedArgs, project: str) -> int:
    from bulings.runner import DoctorCommand, doctor_workflow

    return doctor_workflow(DoctorCommand(project=project))


def audit_command(args: ParsedArgs, project: str) -> int:
    from bulings.runner import AuditCommand, audit_workflow

    return audit_workflow(AuditCommand(project=project, json=args.json))


def parse_args(argv: list[str]) -> ParsedArgs:
    parser = _build_parser()
    namespace = parser.parse_args(argv)
    prefab_groups = namespace.prefab or []
    prefabs = [item for group in prefab_groups for item in group]
    return ParsedArgs(
        command=namespace.command,
        project=namespace.project,
        design=namespace.design,
        bug=namespace.bug or [],
        files=namespace.file or [],
        bug_title=namespace.bug_title,
        mark=namespace.mark,
        assignee_id=namespace.assignee_id,
        prefabs=prefabs,
        name=namespace.name,
        dev_spec=namespace.dev_spec,
        feature_doc=namespace.feature_doc,
        no_dev_spec=namespace.no_dev_spec,
        no_feature_doc=namespace.no_feature_doc,
        no_framework=namespace.no_framework,
        model=namespace.model,
        run=namespace.run_slug,
        output=namespace.output,
        action=namespace.action,
        idea=namespace.idea,
        decide=namespace.decide,
        note=namespace.note,
        finish=namespace.finish,
        force=namespace.force,
        history=namespace.history,
        json=namespace.json,
        confirm_flow=namespace.confirm_flow,
        no_flow=namespace.no_flow,
        indie=namespace.indie,
        luban_dll=namespace.luban_dll,
        svn_ignore=namespace.svn_ignore,
        svn_clean_eol=namespace.svn_clean_eol,
        help=namespace.help,
    )


def print_help() -> None:
    print(HELP_TEXT)


def _build_parser() -> BulingsParser:
    parser = BulingsParser(prog="bulings", add_help=False, allow_abbrev=False)
    parser.add_argument(
        "command",
        nargs="?",
        choices=["init", "run", "design", "split", "kb", "resume", "status", "doctor", "audit", "bug-commit", "bug-list", "bug-status", "bug-attachments", "svn-check", "indie-tables"],
    )
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--project")
    parser.add_argument("--design")
    parser.add_argument("--bug", dest="bug", action="append")
    parser.add_argument("--file", action="append")
    parser.add_argument("--indie", action="store_true")
    parser.add_argument("--luban-dll")
    parser.add_argument("--svn-ignore", action="store_true")
    parser.add_argument("--svn-clean-eol", action="store_true")
    parser.add_argument("--bug-title")
    parser.add_argument("--mark")
    parser.add_argument("--assignee-id")
    parser.add_argument("--name")
    parser.add_argument("--dev-spec", dest="dev_spec")
    parser.add_argument("--feature-doc", dest="feature_doc")
    parser.add_argument("--model")
    parser.add_argument("--output")
    parser.add_argument("--action")
    parser.add_argument("--run", dest="run_slug")
    parser.add_argument("--idea")
    parser.add_argument("--decide")
    parser.add_argument("--note")
    parser.add_argument("--finish", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--json", dest="json", action="store_true")
    parser.add_argument("--confirm-flow", dest="confirm_flow", action="store_true")
    parser.add_argument("--no-flow", dest="no_flow", action="store_true")
    parser.add_argument("--no-dev-spec", action="store_true")
    parser.add_argument("--no-feature-doc", action="store_true")
    parser.add_argument("--no-framework", action="store_true")
    parser.add_argument("--prefab", action="append", nargs="+", default=None)
    return parser


def _translate_argparse_error(message: str) -> tuple[str, bool]:
    invalid = re.search(r"invalid choice: '([^']*)'", message)
    if invalid:
        return f"未知命令: {invalid.group(1)}", True
    if "unrecognized arguments" in message:
        rest = message.split(":", 1)[1].strip()
        token = rest.split()[0] if rest else message
        return f"未知参数: {token}", False
    missing = re.search(r"argument (--[\w-]+): expected", message)
    if missing:
        return f"缺少 {missing.group(1)} 的参数", False
    return message, False


def _is_cursor_agent_error(error: BaseException) -> bool:
    return any(cls.__name__ == "CursorAgentError" for cls in type(error).__mro__)
