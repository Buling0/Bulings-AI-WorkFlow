"""Read-only Xiaoliang MCP server over newline-delimited stdio."""

from __future__ import annotations

import argparse
import json
import sys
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


def handle(project: str, request: object) -> dict | None:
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
            "serverInfo": {"name": "bulings-xiaoliang", "version": "0.1.0"},
        }
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        response["result"] = {"tools": [{**tool, "annotations": {"readOnlyHint": True}} for tool in TOOLS]}
    elif method == "tools/call":
        try:
            response["result"] = call_tool(project, params)
        except Exception:
            response["error"] = {"code": -32603, "message": "小亮查询失败，请检查工程配置和登录会话"}
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    return response


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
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
            response = handle(str(project), request)
        if response is not None:
            sys.stdout.buffer.write((json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
