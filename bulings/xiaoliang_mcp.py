"""Read-only Xiaoliang MCP server over newline-delimited stdio."""

from __future__ import annotations

import argparse
import json
import sys
import re
import shutil
import subprocess
from pathlib import Path

if __package__:
    from .xiaoliang import XiaoliangError, get_project_ticket, list_assigned_bugs
else:
    from xiaoliang import XiaoliangError, get_project_ticket, list_assigned_bugs


TOOLS = [
    {
        "name": "list_assigned_bugs",
        "description": "查询当前 Unity 工程在小亮中待办或重新打开的缺陷和优化工单。",
        "inputSchema": {
            "type": "object",
            "properties": {"assignee_id": {"type": "string", "pattern": "^[1-9][0-9]*$"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ticket",
        "description": "按编号读取当前 Unity 工程的小亮工单详情和补充评论，例如 GAME-123。评论读取失败时返回 comments_error。",
        "inputSchema": {
            "type": "object",
            "properties": {"mark": {"type": "string", "pattern": "^[A-Za-z][A-Za-z0-9]*-[0-9]+$"}},
            "required": ["mark"],
            "additionalProperties": False,
        },
    },
]


def call_tool(project: str, params: dict) -> dict:
    arguments = params.get("arguments", {})
    try:
        if not isinstance(arguments, dict) or any(not isinstance(value, str) for value in arguments.values()):
            raise XiaoliangError("工单查询参数必须是字符串")
        name = params.get("name")
        if name == "list_assigned_bugs" and arguments.keys() <= {"assignee_id"}:
            data = list_assigned_bugs(project, **arguments)
        elif name == "get_ticket" and arguments.keys() == {"mark"}:
            data = get_project_ticket(project, **arguments)
        else:
            raise XiaoliangError("未知的小亮工具或参数不匹配")
    except XiaoliangError as error:
        return {"content": [{"type": "text", "text": str(error)}], "isError": True}
    return {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        "structuredContent": data,
    }


DOC_TOOLS = [
    {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {"uuid": {"type": "string", "pattern": "^[a-zA-Z0-9]{16,128}$"}},
            "required": ["uuid"],
            "additionalProperties": False,
        },
    }
    for name, description in [
        ("list_docs", "按小闪目录 dentryUuid 列出子节点"),
        ("read_doc", "按小闪 dentryUuid 读取文档正文或元数据"),
    ]
]


def call_docs(project: str, params: dict) -> dict:
    def failure(message):
        return {"content": [{"type": "text", "text": message}], "isError": True}

    args = params.get("arguments")
    name = params.get("name")
    if (name not in ("list_docs", "read_doc") or not isinstance(args, dict)
            or args.keys() != {"uuid"} or not isinstance(args["uuid"], str)
            or not re.fullmatch("[a-zA-Z0-9]{16,128}", args["uuid"])):
        return failure("请提供有效的小闪节点 uuid")
    skill = Path(project) / ".agents/skills/xiaoshan-docs"
    script = skill / "scripts" / ("list.mjs" if name == "list_docs" else "read.mjs")
    node = shutil.which("node")
    if not node or not script.is_file():
        return failure("请检查 Node.js 和小闪文档脚本")
    try:
        result = subprocess.run(
            [node, str(script), "--uuid", args["uuid"], "--json"], cwd=skill,
            capture_output=True, stdin=subprocess.DEVNULL, timeout=100, check=True,
        )
        data = json.loads(result.stdout)
        if not isinstance(data, dict):
            raise ValueError()
    except subprocess.TimeoutExpired:
        return failure("小闪查询超时，请检查网络")
    except (OSError, subprocess.SubprocessError, ValueError):
        return failure("小闪查询失败，请检查文档登录、权限、网络及脚本依赖")
    fields = ("parent", "count", "children", "meta", "contentMode", "text")
    data = {key: data[key] for key in fields if key in data}
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
            "structuredContent": data}


def handle(project: str, request: object, *, docs=False) -> dict | None:
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    if "id" not in request:
        return None

    response = {"jsonrpc": "2.0", "id": request["id"]}
    method = request["method"]
    params = request.get("params", {})
    if not isinstance(params, dict):
        response["error"] = {"code": -32602, "message": "Invalid params"}
    elif method == "initialize":
        version = params.get("protocolVersion")
        response["result"] = {
            "protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25") else "2025-11-25",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "bulings-xiaoshan" if docs else "bulings-xiaoliang", "version": "0.1.0"},
        }
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        response["result"] = {"tools": [{**tool, "annotations": {"readOnlyHint": True}} for tool in (DOC_TOOLS if docs else TOOLS)]}
    elif method == "tools/call":
        try:
            response["result"] = (call_docs if docs else call_tool)(project, params)
        except Exception:
            response["error"] = {"code": -32603, "message": "查询失败，请检查工程配置和登录会话"}
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    return response


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--docs", action="store_true")
    args = parser.parse_args()
    project = args.project.resolve()
    if not all((project / folder).is_dir() for folder in ("Assets", "ProjectSettings")):
        parser.error("--project 必须指向 Unity 工程")

    for line in sys.stdin.buffer:
        try:
            request = json.loads(line.decode("utf-8"))
        except (UnicodeError, ValueError):
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            response = handle(str(project), request, docs=args.docs)
        if response is not None:
            sys.stdout.buffer.write((json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
