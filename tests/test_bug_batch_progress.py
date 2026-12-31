import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "pack/skills/buling-bug/batch_progress.py"
spec = importlib.util.spec_from_file_location("bug_batch_progress", SCRIPT)
batch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch)


@pytest.mark.parametrize("platform,identity,output", [
    ("codex", "session_id", "reason"),
    ("cursor", "conversation_id", "followup_message"),
])
def test_selected_batch_requires_real_evidence_before_stop(tmp_path, platform, identity, output):
    event = {identity: "batch-test", "status": "completed"}
    batch.handle_hook(tmp_path, platform, "prompt", {**event, "prompt": "/BulingBug"})
    assert output in batch.handle_hook(tmp_path, platform, "stop", event)
    state = batch.new_state("offered")
    state["offered"] = ["RE-735", "RE-734", "RE-724", "RE-723", "RE-722"]
    batch.save(tmp_path, "batch-test", state)
    batch.handle_hook(tmp_path, platform, "prompt", {**event, "prompt": "1、3-5"})
    state = batch.load(tmp_path, "batch-test")
    assert list(state["tickets"]) == ["RE-735", "RE-724", "RE-723", "RE-722"]
    assert output in batch.handle_hook(tmp_path, platform, "stop", event)
    assert batch.handle_hook(tmp_path, platform, "stop", {**event, identity: "other"}) == {}
    image = tmp_path / "actual.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n")
    for entry in state["tickets"].values():
        entry.update({stage: "observed" for stage in batch.STAGES}, screenshots=[str(image)])
    image.unlink()
    batch.save(tmp_path, "batch-test", state)
    assert output in batch.handle_hook(tmp_path, platform, "stop", event)
    image.write_bytes(b"\x89PNG\r\n\x1a\n")
    assert batch.handle_hook(tmp_path, platform, "stop", event) == {}
    assert batch.load(tmp_path, "batch-test")["phase"] == "awaiting_acceptance"


def test_acceptance_routes_only_verified_tickets(tmp_path):
    state = batch.new_state("awaiting_acceptance", ["RE-1", "RE-2"])
    state["tickets"]["RE-1"]["verified"] = "tested"
    state["tickets"]["RE-2"]["blocked"] = "login"
    batch.save(tmp_path, "accepted", state)

    def submit(prompt):
        return batch.handle_hook(tmp_path, "codex", "prompt", {"session_id": "accepted", "prompt": prompt})

    for prompt in ("验收通过", "确认验收完成。", "全部验收通过"):
        msg = submit(prompt)["hookSpecificOutput"]["additionalContext"]
        assert "RE-1" in msg and "RE-2" not in msg and "小亮 accept" in msg
    for prompt in ("确认", "验收未通过", "验收通过，暂不提交", "RE-2 验收通过"):
        assert submit(prompt) == {}
    submit("暂停")
    assert submit("验收通过") == {}


def test_stalled_batch_pauses_without_claiming_completion(tmp_path):
    event = {"session_id": "stalled"}
    batch.save(tmp_path, "stalled", batch.new_state("running", ["RE-735"]))
    for _ in range(batch.MAX_STALLED):
        assert batch.handle_hook(tmp_path, "codex", "stop", event)["decision"] == "block"
    assert "systemMessage" in batch.handle_hook(tmp_path, "codex", "stop", event)
    state = batch.load(tmp_path, "stalled")
    assert state["paused"] and state["phase"] == "running"
    assert batch.pending_tickets(state)


def test_natural_language_prompt_enforces_bug_skill(tmp_path):
    result = batch.handle_hook(tmp_path, "codex", "prompt", {
        "session_id": "natural", "prompt": "开始修 Bug RE-735",
    })
    assert "buling-bug/SKILL.md" in result["hookSpecificOutput"]["additionalContext"]
    assert list(batch.load(tmp_path, "natural")["tickets"]) == ["RE-735"]


def test_new_modification_invalidates_previous_validation(tmp_path, monkeypatch):
    session = "revision"
    state = batch.new_state("running", ["RE-735"])
    state["tickets"]["RE-735"].update({stage: "old" for stage in batch.STAGES}, screenshots=["old.png"])
    batch.save(tmp_path, session, state)
    monkeypatch.setattr("sys.argv", [str(SCRIPT), "--project", str(tmp_path), "--session", session,
                                     "checkpoint", "RE-735", "modified", "--evidence", "new fix"])
    assert batch.main() == 0
    state = batch.load(tmp_path, session)
    assert batch.pending_tickets(state) == {"RE-735": ["compiled", "verified", "screenshots"]}
