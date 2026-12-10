from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

TaskStatus = Literal["pending", "in_progress", "done", "blocked"]
NextKind = Literal["task", "blocked", "waiting", "done"]
STATUSES = {"pending", "in_progress", "done", "blocked"}
PLAYTEST_RESULTS = {"pending", "passed", "failed", "not_run"}


@dataclass(frozen=True)
class Playtest:
    entry: str
    steps: list[str]
    expected: str
    result: str = "pending"
    observation: str = ""

    def plan(self) -> tuple[str, list[str], str]:
        return self.entry, self.steps, self.expected


@dataclass
class FeatureTask:
    id: str
    title: str
    goal: str
    depends_on: list[str]
    files: list[str]
    prefab_nodes: list[str]
    acceptance: list[str]
    status: TaskStatus
    blocked_reason: str | None = None
    # 独游模式用：纵向切片名，以及这条切片挂在哪些框架扩展点上。工作模式不写这两项。
    slice: str | None = None
    framework: list[str] = field(default_factory=list)
    playtest: Playtest | None = None


@dataclass
class TaskFile:
    feature: str
    design_doc: str
    prefabs: list[str]
    tasks: list[FeatureTask]


@dataclass(frozen=True)
class NextTask:
    kind: NextKind
    task: FeatureTask | None = None
    retry: bool = False


def parse_task_file(data: object) -> TaskFile | None:
    root = _as_object(data)
    if root is None:
        return None
    if not _non_empty(root.get("feature")) or not isinstance(root.get("designDoc"), str):
        return None
    if not _is_string_array(root.get("prefabs")):
        return None
    raw_tasks = root.get("tasks")
    if not isinstance(raw_tasks, list) or len(raw_tasks) == 0:
        return None

    tasks: list[FeatureTask] = []
    ids: set[str] = set()
    for item in raw_tasks:
        task = _parse_task(item)
        if task is None or task.id in ids:
            return None
        ids.add(task.id)
        tasks.append(task)

    return TaskFile(
        feature=root["feature"],
        design_doc=root["designDoc"],
        prefabs=list(root["prefabs"]),
        tasks=tasks,
    )


def read_task_file(file_path: str | Path) -> TaskFile | None:
    try:
        text = Path(file_path).read_text(encoding="utf-8")
        return parse_task_file(json.loads(text))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return None


def write_task_file(file_path: str | Path, task_file: TaskFile) -> None:
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "feature": task_file.feature,
        "designDoc": task_file.design_doc,
        "prefabs": list(task_file.prefabs),
        "tasks": [_task_to_dict(task) for task in task_file.tasks],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def select_next_task(tasks: list[FeatureTask]) -> NextTask:
    in_progress = next((task for task in tasks if task.status == "in_progress"), None)
    if in_progress is not None:
        return NextTask(kind="task", task=in_progress, retry=True)
    unfinished_playtest = next(
        (task for task in tasks if task.status == "done" and playtest_completion_problem(task)), None
    )
    if unfinished_playtest is not None:
        return NextTask(kind="task", task=unfinished_playtest, retry=True)

    done = {task.id for task in tasks if task.status == "done"}
    pending = [task for task in tasks if task.status == "pending"]
    runnable = next((task for task in pending if all(dep in done for dep in task.depends_on)), None)
    if runnable is not None:
        return NextTask(kind="task", task=runnable, retry=False)

    blocked = next((task for task in tasks if task.status == "blocked"), None)
    if blocked is not None:
        return NextTask(kind="blocked", task=blocked)

    if pending:
        return NextTask(kind="waiting", task=pending[0])
    return NextTask(kind="done")


def playtest_completion_problem(task: FeatureTask) -> str:
    playtest = task.playtest
    if playtest is None:
        return ""
    if playtest.result == "failed":
        return "试玩失败，需修复后重试"
    if playtest.result == "pending" or not playtest.observation.strip():
        return "试玩缺少结果或实际观察；未执行时记录原因及人工验证步骤"
    return ""


def validate_task_dependencies(tasks: list[FeatureTask]) -> list[str]:
    """依赖必须指向真实存在的前置，不能自依赖，也不能成环。"""
    ids = {task.id for task in tasks}
    errors: list[str] = []
    for task in tasks:
        for dep in task.depends_on:
            if dep == task.id:
                errors.append(f"{task.id} 依赖了自己")
            elif dep not in ids:
                errors.append(f"{task.id} 依赖的 {dep} 不存在")
    cycle = _find_dependency_cycle(tasks)
    if cycle:
        errors.append("依赖成环：" + " → ".join(cycle))
    return errors


def validate_slice_names(tasks: list[FeatureTask]) -> list[str]:
    """独游模式下每项任务都要归属一个纵向切片。"""
    missing = [task.id for task in tasks if not (task.slice or "").strip()]
    if not missing:
        return []
    return [f"这些任务没有写 slice（纵向切片名）：{'、'.join(missing)}"]


def unmet_dependencies(task: FeatureTask, tasks: list[FeatureTask]) -> list[str]:
    """这一项还差哪些依赖没做完，给运行期的等待提示用。"""
    done = {item.id for item in tasks if item.status == "done"}
    return [dep for dep in task.depends_on if dep not in done]


def _find_dependency_cycle(tasks: list[FeatureTask]) -> list[str]:
    ids = {task.id for task in tasks}
    graph = {task.id: [dep for dep in task.depends_on if dep in ids] for task in tasks}
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        mark = state.get(node, 0)
        if mark == 1:
            start = stack.index(node)
            return stack[start:] + [node]
        if mark == 2:
            return None
        state[node] = 1
        stack.append(node)
        for dep in graph.get(node, []):
            found = visit(dep)
            if found:
                return found
        stack.pop()
        state[node] = 2
        return None

    for task in tasks:
        found = visit(task.id)
        if found:
            return found
    return []


def mark_task_in_progress(task_file: TaskFile, task_id: str) -> TaskFile:
    tasks: list[FeatureTask] = []
    for task in task_file.tasks:
        if task.id == task_id and task.status == "pending":
            tasks.append(_replace_status(task, "in_progress"))
        else:
            tasks.append(task)
    return TaskFile(
        feature=task_file.feature,
        design_doc=task_file.design_doc,
        prefabs=list(task_file.prefabs),
        tasks=tasks,
    )


def reopen_blocked_task(task_file: TaskFile, task_id: str | None) -> TaskFile | None:
    if not task_id:
        return None
    current = next((task for task in task_file.tasks if task.id == task_id), None)
    if current is None or current.status != "blocked":
        return None
    return TaskFile(
        feature=task_file.feature,
        design_doc=task_file.design_doc,
        prefabs=list(task_file.prefabs),
        tasks=[_replace_status(task, "in_progress") if task.id == current.id else task for task in task_file.tasks],
    )


def _replace_status(task: FeatureTask, status: TaskStatus) -> FeatureTask:
    return replace(
        task,
        status=status,
        depends_on=list(task.depends_on),
        files=list(task.files),
        prefab_nodes=list(task.prefab_nodes),
        acceptance=list(task.acceptance),
        framework=list(task.framework),
    )


def _task_to_dict(task: FeatureTask) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": task.id,
        "title": task.title,
        "goal": task.goal,
        "dependsOn": list(task.depends_on),
        "files": list(task.files),
        "prefabNodes": list(task.prefab_nodes),
        "acceptance": list(task.acceptance),
        "status": task.status,
    }
    if task.blocked_reason:
        data["blockedReason"] = task.blocked_reason
    if task.slice:
        data["slice"] = task.slice
    if task.framework:
        data["framework"] = list(task.framework)
    if task.playtest is not None:
        data["playtest"] = asdict(task.playtest)
    return data


def _parse_task(value: object) -> FeatureTask | None:
    root = _as_object(value)
    if root is None:
        return None
    if not _non_empty(root.get("id")) or not _non_empty(root.get("title")) or not _non_empty(root.get("goal")):
        return None
    status = root.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        return None
    if not _is_optional_string_array(root.get("dependsOn")):
        return None
    if not _is_optional_string_array(root.get("files")):
        return None
    if not _is_optional_string_array(root.get("prefabNodes")):
        return None
    if not _is_optional_string_array(root.get("acceptance")):
        return None
    blocked_reason = root.get("blockedReason")
    if blocked_reason is not None and not isinstance(blocked_reason, str):
        return None
    slice_name = root.get("slice")
    if slice_name is not None and not (isinstance(slice_name, str) and slice_name.strip() != ""):
        return None
    if not _is_optional_string_array(root.get("framework")):
        return None
    playtest = _parse_playtest(root["playtest"]) if "playtest" in root else None
    if "playtest" in root and playtest is None:
        return None

    task = FeatureTask(
        id=root["id"],
        title=root["title"],
        goal=root["goal"],
        depends_on=_as_string_list(root.get("dependsOn")),
        files=_as_string_list(root.get("files")),
        prefab_nodes=_as_string_list(root.get("prefabNodes")),
        acceptance=_as_string_list(root.get("acceptance")),
        status=status,  # type: ignore[arg-type]
        slice=slice_name if isinstance(slice_name, str) else None,
        framework=_as_string_list(root.get("framework")),
        playtest=playtest,
    )
    if isinstance(blocked_reason, str) and blocked_reason.strip() != "":
        task.blocked_reason = blocked_reason
    return task


def _parse_playtest(raw: object) -> Playtest | None:
    value = _as_object(raw)
    if value is None or not _non_empty(value.get("entry")) or not _non_empty(value.get("expected")):
        return None
    steps = value.get("steps")
    if not _is_string_array(steps) or not steps or not all(_non_empty(step) for step in steps):
        return None
    result = value.get("result", "pending")
    observation = value.get("observation", "")
    if not isinstance(result, str) or result not in PLAYTEST_RESULTS or not isinstance(observation, str):
        return None
    return Playtest(value["entry"], list(steps), value["expected"], result, observation)


def _as_object(value: object) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    return None


def _non_empty(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_string_array(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_optional_string_array(value: object) -> bool:
    return value is None or _is_string_array(value)


def _as_string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]
