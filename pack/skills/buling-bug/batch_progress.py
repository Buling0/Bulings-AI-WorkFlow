"""Persist a conversation's selected tickets and continue unfinished agent turns."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


MARK = r"[A-Za-z][A-Za-z0-9]*-[0-9]+"
STAGES = ("details", "modified", "compiled", "verified")
MAX_CONTINUATIONS = 30
MAX_STALLED = 3


def state_path(project: Path, session: str) -> Path:
    if not session or len(session) > 256:
        raise ValueError("缺少有效会话 ID")
    key = hashlib.sha256(session.encode()).hexdigest()
    return project / ".bulings" / "bug-batches" / f"{key}.json"


def load(project: Path, session: str) -> dict | None:
    path = state_path(project, session)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def save(project: Path, session: str, state: dict) -> None:
    path = state_path(project, session)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        stream.write(json.dumps(state, ensure_ascii=False, indent=2).encode("utf-8"))
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def new_state(phase: str, marks: list[str] = ()) -> dict:
    return {"phase": phase, "offered": [], "tickets": {mark: {} for mark in marks},
            "continuations": 0, "stalled": 0, "fingerprint": ""}


def marks_from(values: list[str]) -> list[str]:
    if any(not re.fullmatch(MARK, value) for value in values):
        raise ValueError("工单格式无效")
    return list(dict.fromkeys(value.upper() for value in values))


def parse_selection(prompt: str, offered: list[str]) -> list[str] | None:
    prompt = prompt.strip()
    if prompt == "全部":
        return offered or None
    if re.fullmatch(rf"{MARK}(?:[\s、，,]+{MARK})*", prompt):
        marks = marks_from(re.findall(MARK, prompt))
        return marks if not offered or all(mark in offered for mark in marks) else None
    if offered and re.fullmatch(r"\d+(?:-\d+)?(?:[\s、，,]+\d+(?:-\d+)?)*", prompt):
        indices = set()
        for item in re.split(r"[\s、，,]+", prompt):
            bounds = [int(value) for value in item.split("-")]
            if not 1 <= bounds[0] <= bounds[-1] <= len(offered):
                return None
            indices.update(range(bounds[0], bounds[-1] + 1))
        return [mark for index, mark in enumerate(offered, 1) if index in indices]
    return None


def valid_screenshot(path: str) -> bool:
    try:
        with Path(path).open("rb") as stream:
            signature = stream.read(8)
        return signature == b"\x89PNG\r\n\x1a\n" or signature.startswith(b"\xff\xd8\xff")
    except OSError:
        return False


def pending_tickets(state: dict) -> dict:
    pending = {}
    for mark, entry in state["tickets"].items():
        if entry.get("blocked"):
            continue
        missing = [stage for stage in STAGES if not entry.get(stage)]
        if not entry.get("screenshots") or not all(valid_screenshot(path) for path in entry["screenshots"]):
            missing.append("screenshots")
        if missing:
            pending[mark] = missing
    return pending


def command_prefix(project: Path, session: str) -> str:
    script = project / ".cursor" / "skills" / "buling-bug" / "batch_progress.py"
    return f'python "{script}" --project "{project}" --session "{session}"'


def instruction(project: Path, session: str, state: dict) -> str:
    prefix = command_prefix(project, session)
    if state["phase"] == "listing":
        task = f'查询实际列表，按展示顺序执行 {prefix} offer RE-123 RE-456（替换真实单号），再请用户选择。'
    else:
        task = f'继续已授权批次，未完成项：{json.dumps(pending_tickets(state), ensure_ascii=False)}。逐单实际执行、编译、Unity 游戏内验证并保存截图。'
    return (
        f"【BulingBug 自动续跑】先读取并执行 .cursor/skills/buling-bug/SKILL.md。{task} "
        f'通过 {prefix} checkpoint <单号> <details|modified|compiled|verified> --evidence "<实测依据>" 更新每一步；'
        'verified 还需 --screenshot "<实际截图绝对路径>"，可重复。'
        f'真实阻断用 {prefix} block <单号> --evidence "<具体原因及已尝试操作>"。'
        "先核实根因和影响范围，再修改；verified 必须记录原缺陷和关联回归点的实测结果。最后统一等待用户验收。"
    )


def handle_hook(project: Path, platform: str, action: str, event: dict) -> dict:
    session = event.get("session_id") if platform == "codex" else event.get("conversation_id")
    if not isinstance(session, str) or not session:
        return {}
    state = load(project, session)
    if action == "interrupt":
        if state and state["phase"] in ("running", "listing"):
            state["paused"] = True
            save(project, session, state)
        return {}
    if action == "prompt":
        prompt = event.get("prompt", "")
        if not isinstance(prompt, str):
            return {}
        if (platform == "codex" and state and state["phase"] == "awaiting_acceptance"
                and not state.get("paused") and re.fullmatch(
                    r"\s*(?:全部|确认)?验收(?:通过|完成)[。！!]?\s*", prompt)):
            marks = [mark for mark, entry in state["tickets"].items()
                     if entry.get("verified") and not entry.get("blocked")]
            if not marks:
                return {}
            message = (
                "核对本次回复对应的 BulingBug 待验收批次（" + "、".join(marks) + "）。"
                "仅对本轮明确验收且未交付的工单，立即按 .cursor/skills/buling-bug/SKILL.md 第 4 节"
                "逐单提交 SVN，核验后执行小亮 accept，无需二次确认。遵守用户限制，已提交的只补后续步骤，禁止重复提交。"
            )
            return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": message}}
        if prompt.strip() in ("暂停", "停止", "取消", "暂不修"):
            if state:
                state["paused"] = True
                save(project, session, state)
            return {}
        if re.match(r"^\s*(?:/BulingBug|/BuingBug|\$buling-bug)(?:\s|$)|^\s*(?:开始修(?:复)?\s*(?:bug|缺陷))(?=\s|[：:，。]|$)", prompt, re.I):
            explicit = marks_from(re.findall(MARK, prompt))
            state = new_state("running" if explicit else "listing", explicit)
        elif state and state["phase"] == "offered":
            selected = parse_selection(prompt, state["offered"])
            if selected:
                state = new_state("running", selected)
        elif state and state["phase"] in ("running", "listing") and not prompt.startswith("【BulingBug 自动续跑】"):
            # A fresh user request may explicitly resume a stalled or interrupted batch.
            if re.search(r"继续|恢复|开始修复", prompt):
                state.update(paused=False, stalled=0, continuations=0, fingerprint="")
        if not state or state.get("paused") or state["phase"] not in ("running", "listing"):
            return {}
        save(project, session, state)
        message = instruction(project, session, state)
        if platform == "codex":
            return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": message}}
        # Cursor beforeSubmitPrompt supports allow; stop messages carry the actual context.
        return {}
    if not state or state.get("paused") or state["phase"] not in ("running", "listing"):
        return {}
    if platform == "cursor" and event.get("status") != "completed":
        return {}
    if state["phase"] == "running" and not pending_tickets(state):
        state["phase"] = "awaiting_acceptance"
        save(project, session, state)
        return {}
    fingerprint = json.dumps(state["tickets"], sort_keys=True, ensure_ascii=False)
    state["stalled"] = state["stalled"] + 1 if fingerprint == state["fingerprint"] else 0
    state["fingerprint"] = fingerprint
    state["continuations"] += 1
    if state["stalled"] >= MAX_STALLED or state["continuations"] > MAX_CONTINUATIONS:
        state["paused"] = True
        save(project, session, state)
        message = "BulingBug 自动续跑已暂停：连续回合无新增进度或达到重试上限；保留所有待处理工单，需排查真实阻断。"
        return {"systemMessage": message} if platform == "codex" else {}
    save(project, session, state)
    message = instruction(project, session, state)
    return {"decision": "block", "reason": message} if platform == "codex" else {"followup_message": message}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--session")
    commands = parser.add_subparsers(dest="action", required=True)
    hook = commands.add_parser("hook")
    hook.add_argument("platform", choices=("codex", "cursor"))
    hook.add_argument("event", choices=("prompt", "stop", "interrupt"))
    commands.add_parser("offer").add_argument("marks", nargs="*")
    commands.add_parser("start").add_argument("marks", nargs="+")
    commands.add_parser("status")
    commands.add_parser("pause")
    checkpoint = commands.add_parser("checkpoint")
    checkpoint.add_argument("mark")
    checkpoint.add_argument("stage", choices=STAGES)
    checkpoint.add_argument("--evidence", required=True)
    checkpoint.add_argument("--screenshot", action="append", default=[])
    blocked = commands.add_parser("block")
    blocked.add_argument("mark")
    blocked.add_argument("--evidence", required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    if args.action == "hook":
        try:
            # ASCII JSON escapes preserve Chinese instructions under Windows ACP pipes.
            print(json.dumps(handle_hook(project, args.platform, args.event, json.load(sys.stdin.buffer))))
        except (OSError, ValueError, KeyError) as error:
            print(json.dumps({"systemMessage": f"BulingBug hook error: {type(error).__name__}"} if args.platform == "codex" else {}))
        return 0
    args.session = args.session or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID") or os.environ.get("CURSOR_CONVERSATION_ID")
    if not args.session:
        parser.error("--session 必须为当前会话 ID")
    state = load(project, args.session)
    if args.action == "start":
        marks = marks_from(args.marks)
        if state and state["phase"] == "running":
            if list(state["tickets"]) != marks:
                parser.error("当前会话已有活动批次")
            state.update(paused=False, continuations=0, stalled=0, fingerprint="")
        else:
            state = new_state("running", marks)
    elif args.action == "offer":
        if state and state["phase"] == "running":
            parser.error("当前会话已有活动批次")
        state = new_state("offered")
        state["offered"] = marks_from(args.marks)
    elif not state:
        parser.error("当前会话没有批次")
    elif args.action == "pause":
        state["paused"] = True
    elif args.action in ("checkpoint", "block"):
        entry = state["tickets"].get(args.mark.upper())
        if state["phase"] != "running" or entry is None or not args.evidence.strip():
            parser.error("需要活动批次、已选工单及实际依据")
        if args.action == "block":
            entry["blocked"] = args.evidence
        else:
            if any(not entry.get(stage) for stage in STAGES[:STAGES.index(args.stage)]):
                parser.error("前置阶段尚未记录")
            if args.stage == "verified":
                screenshots = [str(Path(path).resolve()) for path in args.screenshot]
                if not screenshots or not all(valid_screenshot(path) for path in screenshots):
                    parser.error("需要实际存在的 PNG/JPEG 测试截图")
                entry["screenshots"] = screenshots
            else:
                # Repeating an earlier stage invalidates evidence from the old revision.
                for later_stage in STAGES[STAGES.index(args.stage) + 1:]:
                    entry.pop(later_stage, None)
                entry.pop("screenshots", None)
            entry.pop("blocked", None)
            entry[args.stage] = args.evidence
    if args.action != "status":
        save(project, args.session, state)
    print(json.dumps(state, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
