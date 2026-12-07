"""小亮状态流转；不记录凭据或完整工单内容。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class XiaoliangError(Exception):
    pass


def request_api(method: str, endpoint: str, token: str, data: dict) -> dict:
    url = "https://api.zhugeliang.work" + endpoint
    body = None
    if method == "GET":
        url += "?" + urlencode(data)
    else:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, method=method, headers={
        "Authorization": "Bearer " + token, "Origin": "https://www.zhugeliang.work",
        "Referer": "https://www.zhugeliang.work/", "Accept": "application/json",
        "Content-Type": "application/json",
    })
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.load(response)
    except Exception as error:
        raise XiaoliangError(f"小亮接口请求失败（{type(error).__name__}）") from error
    if not isinstance(payload, dict) or payload.get("code") != 0:
        raise XiaoliangError(f"小亮接口返回错误，代码：{payload.get('code') if isinstance(payload, dict) else '无效响应'}")
    return payload.get("data")


def update_status(mark: str, token: str, api=request_api) -> str:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark):
        raise XiaoliangError("请提供有效的工单编号")
    if not token.strip():
        raise XiaoliangError("缺少小亮登录会话，请先扫码登录")
    detail = api("GET", "/project/task/detail", token, {"task_mark": mark})
    if not isinstance(detail, dict) or str(detail.get("mark", "")).upper() != mark.upper():
        raise XiaoliangError("未找到匹配的工单")
    current = detail.get("column_id") or {}
    if current.get("title") == "开发完成待测试":
        return "已经是开发完成待测试"
    try:
        task_id = detail["id"]
        project_id = detail["project_id"]["id"]
        type_id = detail["type_id"]["id"]
        source_id = current["id"]
    except (KeyError, TypeError) as error:
        raise XiaoliangError("工单缺少流转所需字段") from error
    options = api("POST", "/project/task/getProperties", token, {
        "project_id": project_id, "task_id": task_id, "field": "status_map",
        "type_id": type_id, "from_status": source_id,
    })
    statuses = options.get("status_map") if isinstance(options, dict) else None
    if not isinstance(statuses, list):
        raise XiaoliangError("无法读取该工单的可流转状态")
    source = next((s for s in statuses if isinstance(s, dict) and str(s.get("id")) == str(source_id)), None)
    targets = [s for s in statuses if isinstance(s, dict) and s.get("title") == "开发完成待测试"]
    if source is None or len(targets) != 1:
        raise XiaoliangError("当前状态或目标状态不可确定")
    target = targets[0]
    allowed = str(source.get("move_to", "")).split(",")
    flows = source.get("flow_config") or []
    flow = next((f for f in flows if str(f.get("to_status")) == str(target.get("id"))), None)
    if str(target.get("id")) not in allowed or not flow or not flow.get("current_user_can_operate"):
        raise XiaoliangError("目标状态不可流转或当前用户没有权限")
    if (flow.get("comment") or {}).get("is_visible") or (flow.get("work_time") or {}).get("is_visible") or flow.get("improve_field"):
        raise XiaoliangError("此状态流转需要额外填写信息，请人工处理")
    api("POST", "/project/task/updateStatus", token, {"task_id": task_id, "from_status": source_id, "to_status": target["id"]})
    verified = api("GET", "/project/task/detail", token, {"task_mark": mark})
    if not isinstance(verified, dict) or str((verified.get("column_id") or {}).get("id")) != str(target["id"]):
        raise XiaoliangError("更新已发送但回读未确认，请先检查工单状态，勿盲目重试")
    return "已更新为开发完成待测试"


def update_from_session(project: str, mark: str) -> str:
    path = Path(project) / ".agents" / "skills" / "xiaoliang-pm" / ".session" / "token.txt"
    try:
        token = path.read_text(encoding="utf-8-sig").strip()
    except OSError as error:
        raise XiaoliangError("未找到小亮登录会话，请先使用工程的小亮技能扫码登录") from error
    return update_status(mark, token)


def list_attachments(project: str, mark: str) -> list[dict]:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark):
        raise XiaoliangError("请提供有效的工单编号")
    path = Path(project) / ".agents" / "skills" / "xiaoliang-pm" / ".session" / "token.txt"
    try:
        token = path.read_text(encoding="utf-8-sig").strip()
    except OSError as error:
        raise XiaoliangError("未找到小亮登录会话，请先扫码登录") from error
    detail = request_api("GET", "/project/task/detail", token, {"task_mark": mark})
    if not isinstance(detail, dict) or str(detail.get("mark", "")).upper() != mark.upper():
        raise XiaoliangError("未找到匹配的工单")
    files = detail.get("files")
    if not isinstance(files, list):
        raise XiaoliangError("工单详情未提供附件列表，无法确认是否有附件")
    return files


def download_attachment(item: dict, destination: Path) -> Path:
    """只从已知小亮静态资源域读取，不转发登录凭据。"""
    url = item.get("path")
    if not isinstance(url, str):
        raise XiaoliangError("附件地址缺失")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "static.zhugeliang.work" or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise XiaoliangError("附件地址不在支持的小亮静态资源域")
    size_limit = 30 * 1024 * 1024
    if isinstance(item.get("size"), (int, float)) and item["size"] > size_limit:
        raise XiaoliangError("附件超过 30 MiB，请手动提供")
    # 不追随重定向，避免把请求发送到其他服务器。
    from urllib.request import HTTPRedirectHandler, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    try:
        with build_opener(NoRedirect).open(Request(url), timeout=30) as response:
            content = response.read(size_limit + 1)
        if len(content) > size_limit:
            raise XiaoliangError("附件超过 30 MiB，请手动提供")
        with destination.open("xb") as output:
            output.write(content)
    except XiaoliangError:
        raise
    except OSError as error:
        raise XiaoliangError(f"附件读取或保存失败（{type(error).__name__}）") from error
    return destination
