"""小亮工单查询和状态流转。"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import socket
import time
from collections.abc import Iterator
from email.utils import formatdate
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class XiaoliangError(Exception):
    pass


def request_api(method: str, endpoint: str, token: str, data: dict) -> dict:
    url = "https://api.zhugeliang.work" + endpoint
    body = None
    if method == "GET" and data:
        url += "?" + urlencode(data)
    elif method != "GET":
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, method=method, headers={
        "Authorization": "Bearer " + token, "Origin": "https://www.zhugeliang.work",
        "Referer": "https://www.zhugeliang.work/", "Accept": "application/json",
        "Content-Type": "application/json",
    })
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.load(response)
    except HTTPError as error:
        if error.code == 401:
            raise XiaoliangError("小亮登录会话已失效，请重新扫码登录") from error
        raise XiaoliangError(f"小亮接口请求失败（HTTP {error.code}）") from error
    except URLError as error:
        if isinstance(error.reason, socket.gaierror):
            raise XiaoliangError("小亮域名解析失败，请检查 DNS 和运行环境的网络权限") from error
        raise XiaoliangError(f"小亮网络连接失败（{type(error.reason).__name__}）") from error
    except Exception as error:
        raise XiaoliangError(f"小亮接口请求失败（{type(error).__name__}）") from error
    if isinstance(payload, dict) and payload.get("code") == 1001:
        raise XiaoliangError("小亮登录会话已失效，请重新扫码登录")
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


def _session_dir(project: str) -> Path:
    return Path(project) / ".agents" / "skills" / "xiaoliang-pm" / ".session"


def _read_token(project: str) -> str:
    try:
        token = (_session_dir(project) / "token.txt").read_text(encoding="utf-8-sig").strip()
    except OSError as error:
        raise XiaoliangError("未找到小亮登录会话，请先使用工程的小亮技能扫码登录") from error
    if not token:
        raise XiaoliangError("小亮登录会话为空，请先扫码登录")
    return token


def _read_identity_file(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise
    except (OSError, UnicodeError, ValueError) as error:
        raise XiaoliangError(f"无法读取小亮身份文件 {path.name}") from error
    if not isinstance(data, dict):
        raise XiaoliangError(f"小亮身份文件 {path.name} 必须是 JSON 对象")
    return data


def _id(value: object) -> str:
    value = str(value)
    return value if re.fullmatch(r"[1-9][0-9]*", value) else ""


def _task_rows(data: object) -> list[dict]:
    rows = data.get("list") if isinstance(data, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise XiaoliangError("小亮接口未返回有效的工单列表")
    return rows


def _assigned_bug_rows(token: str, current_account: bool) -> Iterator[dict]:
    if current_account:
        yield from _task_rows(request_api("GET", "/task/undoneList", token, {}))
        return

    # taskList 受登录账号的可见权限约束，经办人按响应里的 owner_id 匹配。
    body = {"page": 1, "size": 50, "list_keyword": "", "page_start_time": int(time.time()), "only_father": 0}
    seen_pages = set()
    while True:
        rows = _task_rows(request_api("POST", "/project/task/taskList", token, dict(body)))
        if not rows:
            return
        page_ids = frozenset(_id(row.get("id")) for row in rows)
        if page_ids in seen_pages:
            raise XiaoliangError("小亮工单分页重复，无法确认完整列表")
        seen_pages.add(page_ids)
        yield from rows
        body["page"] += 1


def _project_config(project: str) -> tuple[dict, str]:
    config_path = Path(project) / ".bulings" / "xiaoliang.json"
    try:
        config = _read_identity_file(config_path)
    except FileNotFoundError:
        config = {}
    project_id = _id(config.get("projectId"))
    if not project_id:
        raise XiaoliangError("请在当前工程的 .bulings/xiaoliang.json 中设置小亮项目的数字 projectId")
    return config, project_id


def list_assigned_bugs(project: str, assignee_id: str | None = None) -> dict:
    config, project_id = _project_config(project)
    token = _read_token(project)
    try:
        user = _read_identity_file(_session_dir(project) / "user.json")
    except FileNotFoundError as error:
        raise XiaoliangError("小亮会话缺少 user.json，请重新扫码登录") from error
    except XiaoliangError as error:
        raise XiaoliangError(f"{error}，请重新扫码登录") from error
    login_id = _id(user.get("id"))
    if not login_id:
        raise XiaoliangError("小亮会话缺少登录账号 ID，请重新扫码登录")

    if assignee_id is None:
        assignee_id = config.get("assigneeId")
    selected_id = login_id if assignee_id is None else _id(assignee_id)
    if not selected_id:
        raise XiaoliangError("小亮经办人 ID 必须是正整数")

    bugs = {}
    for row in _assigned_bug_rows(token, selected_id == login_id):
        task_project = row.get("project_id")
        task_project_id = task_project.get("id") if isinstance(task_project, dict) else task_project
        if _id(task_project_id) != project_id:
            continue
        kind = row.get("type_id")
        status = row.get("column_id")
        owner = row.get("owner_id")
        kind_name = str(kind.get("name", "")).strip() if isinstance(kind, dict) else ""
        if kind_name.casefold() not in {"缺陷", "bug", "优化"}:
            continue
        if not isinstance(status, dict) or status.get("title") not in {"待办", "重新打开"}:
            continue
        if _id(owner.get("id") if isinstance(owner, dict) else owner) != selected_id:
            continue
        mark = str(row.get("mark", ""))
        task_id = _id(row.get("id"))
        title = row.get("title")
        if not task_id or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark) or not isinstance(title, str) or not title.strip():
            raise XiaoliangError("符合条件的小亮工单缺少编号、ID 或标题，无法生成完整列表")
        bugs.setdefault(mark.upper(), {
            "mark": mark,
            "title": title,
            "type": kind_name,
            "status": status["title"],
            "project": task_project.get("name", "") if isinstance(task_project, dict) else "",
            "link": f"https://www.zhugeliang.work/task/{task_id}",
        })
    return {"assigneeId": selected_id, "bugs": list(bugs.values())}


def get_project_ticket(project: str, mark: str) -> dict:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark):
        raise XiaoliangError("请提供有效的工单编号")
    _, project_id = _project_config(project)
    token = _read_token(project)
    detail = request_api("GET", "/project/task/detail", token, {"task_mark": mark})
    if not isinstance(detail, dict) or str(detail.get("mark", "")).upper() != mark.upper():
        raise XiaoliangError("未找到匹配的工单")
    ticket_project = detail.get("project_id")
    if not isinstance(ticket_project, dict) or _id(ticket_project.get("id")) != project_id:
        raise XiaoliangError("工单不属于当前配置的小亮项目")
    result = {
        field: detail[field] for field in
        ("id", "mark", "title", "description", "content", "type_id", "column_id", "project_id", "owner_id")
        if field in detail
    }
    try:
        task_id = _id(detail.get("id"))
        if not task_id:
            raise XiaoliangError("工单详情缺少数字 ID")
        data = request_api("GET", "/project/taskComment/index", token, {"task_id": task_id})
        comments = data.get("comments") if isinstance(data, dict) else None
        if not isinstance(comments, list) or any(not isinstance(comment, dict) for comment in comments):
            raise XiaoliangError("小亮接口未返回有效的评论列表")
        result["comments"] = [
            {field: comment[field] for field in ("id", "name", "ctime", "comment", "image_path") if field in comment}
            for comment in comments
        ]
    except XiaoliangError as error:
        result["comments_error"] = str(error)
    return result


def update_from_session(project: str, mark: str) -> str:
    return update_status(mark, _read_token(project))


def _upload_acceptance_image(token: str, key: str, content: bytes, mime: str) -> str:
    """Upload through the same temporary OSS credentials and bucket as task comments."""
    credentials = request_api("GET", "/oss/config", token, {})
    fields = ("accessKeyId", "accessKeySecret", "securityToken")
    if not isinstance(credentials, dict) or any(not isinstance(credentials.get(f), str) or not credentials[f] for f in fields):
        raise XiaoliangError("小亮未返回有效的截图上传授权")
    date = formatdate(usegmt=True)
    security_token = credentials["securityToken"]
    canonical = f"PUT\n\n{mime}\n{date}\nx-oss-security-token:{security_token}\n/xiaoliang-static/{key}"
    signature = base64.b64encode(hmac.new(
        credentials["accessKeySecret"].encode(), canonical.encode(), hashlib.sha1,
    ).digest()).decode()
    request = Request(f"https://xiaoliang-static.oss-cn-hangzhou.aliyuncs.com/{key}", data=content, method="PUT", headers={
        "Content-Type": mime, "Date": date, "x-oss-security-token": security_token,
        "Authorization": f"OSS {credentials['accessKeyId']}:{signature}",
    })
    from urllib.request import HTTPRedirectHandler, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    try:
        with build_opener(NoRedirect).open(request, timeout=60) as response:
            if response.status != 200:
                raise XiaoliangError("截图上传未确认")
    except (OSError, ValueError) as error:
        raise XiaoliangError(f"截图上传失败（{type(error).__name__}）") from error
    return f"https://static.zhugeliang.work/{key}"


def accept_with_screenshots(project: str, mark: str, revision: str, screenshots: list[Path]) -> str:
    """Publish verified acceptance evidence before transitioning the ticket."""
    if not _id(revision) or not 1 <= len(screenshots) <= 8:
        raise XiaoliangError("请提供 SVN 修订号及 1 至 8 张验收截图")
    ticket = get_project_ticket(project, mark)
    if "comments_error" in ticket:
        raise XiaoliangError(f"无法核对已有评论：{ticket['comments_error']}")
    task_id = _id(ticket.get("id"))
    if not task_id:
        raise XiaoliangError("工单缺少数字 ID")
    images = {}
    for path in screenshots:
        try:
            with path.open("rb") as stream:
                content = stream.read(10 * 1024 * 1024 + 1)
        except OSError as error:
            raise XiaoliangError("验收截图不可读") from error
        if not content or len(content) > 10 * 1024 * 1024:
            raise XiaoliangError("验收截图为空或超过 10 MiB")
        if content.startswith(b"\x89PNG\r\n\x1a\n"):
            extension, mime = "png", "image/png"
        elif content.startswith(b"\xff\xd8\xff"):
            extension, mime = "jpg", "image/jpeg"
        else:
            raise XiaoliangError("验收截图必须为 PNG 或 JPEG")
        digest = hashlib.sha256(content).hexdigest()
        key = f"taskComment/bulings-{task_id}-{revision}-{digest}.{extension}"
        images[key] = (content, mime)
    comment = f"验收通过（{mark.upper()}，SVN r{revision}），附实际测试截图。"

    def missing_images(detail: dict) -> list[str]:
        if "comments_error" in detail:
            raise XiaoliangError(f"无法回读验收评论：{detail['comments_error']}")
        # Both pre-commit test comments and formal acceptance comments carry the
        # ticket ID and the SHA-256 of each original screenshot in the object name.
        pattern = re.compile(
            rf"https://static\.zhugeliang\.work/taskComment/bulings-(?:test-{task_id}|{task_id}-[1-9][0-9]*)-([0-9a-f]{{64}})\.(?:png|jpg)"
        )
        published = set()
        for row in detail["comments"]:
            paths = row.get("image_path")
            if isinstance(paths, list):
                for url in paths:
                    match = pattern.fullmatch(url) if isinstance(url, str) else None
                    if match:
                        published.add(match.group(1))
        return [key for key in images if hashlib.sha256(images[key][0]).hexdigest() not in published]

    token = _read_token(project)
    pending = missing_images(ticket)
    if pending:
        urls = []
        for key in pending:
            content, mime = images[key]
            _upload_acceptance_image(token, key, content, mime)
            urls.append(f"https://static.zhugeliang.work/{key}")
        # 小亮网页使用 POST 查询参数，图片数组按 axios 的 brackets 格式编码。
        params = [("task_id", task_id), ("comment", comment), *[("image_path[]", url) for url in urls]]
        try:
            request_api("POST", "/project/taskComment/store?" + urlencode(params), token, {})
        except XiaoliangError:
            if missing_images(get_project_ticket(project, mark)):
                raise
        if missing_images(get_project_ticket(project, mark)):
            raise XiaoliangError("验收评论尚未回读确认，保留截图及修订号后重试")
    status = update_status(mark, token, request_api)
    return f"验收评论及 {len(images)} 张截图已确认（{len(images) - len(pending)} 张已发送，未重复发送）；{status}"


def list_attachments(project: str, mark: str) -> list[dict]:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-\d+", mark):
        raise XiaoliangError("请提供有效的工单编号")
    token = _read_token(project)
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
