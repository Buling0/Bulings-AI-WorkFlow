import importlib.util
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("svn_changelist", Path(__file__).resolve().parents[1] / "pack/skills/buling-bug/svn_changelist.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_clean_files_are_assigned_after_all_checks(tmp_path):
    for name in ("a.cs", "b.cs"):
        (tmp_path / name).write_text("original", encoding="utf-8")
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        if args[1] == "status":
            return SimpleNamespace(returncode=0, stdout=b'<status><target><entry><wc-status item="normal" props="none"/></entry></target></status>')
        return SimpleNamespace(returncode=0)
    assert module.assign(str(tmp_path), "BUG-123", ["a.cs", "b.cs"], run) == 2
    assert [call[1] for call in calls] == ["status", "status", "changelist"]


def test_rejects_existing_changes_without_assigning(tmp_path):
    (tmp_path / "a.cs").write_text("changed", encoding="utf-8")
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout=b'<status><target><entry><wc-status item="modified" props="none"/></entry></target></status>')
    with pytest.raises(module.ChangelistError, match="未归属"):
        module.assign(str(tmp_path), "BUG-123", ["a.cs"], run)
    assert len(calls) == 1


def test_rejects_existing_other_changelist(tmp_path):
    (tmp_path / "a.cs").write_text("original", encoding="utf-8")
    def run(args, **kwargs):
        return SimpleNamespace(returncode=0, stdout=b'<status><changelist name="BUG-456"><entry><wc-status item="normal" props="none"/></entry></changelist></status>')
    with pytest.raises(module.ChangelistError, match="其他更改列表"):
        module.assign(str(tmp_path), "BUG-123", ["a.cs"], run)


@pytest.mark.skipif(not shutil.which("svnadmin") or not shutil.which("svn"), reason="SVN tools unavailable")
def test_real_svn_working_copy(tmp_path):
    repo = tmp_path / "repo"
    work = tmp_path / "work"
    subprocess.run(["svnadmin", "create", str(repo)], check=True, capture_output=True)
    subprocess.run(["svn", "checkout", repo.as_uri(), str(work)], check=True, capture_output=True)
    target = work / "a.cs"
    target.write_text("original", encoding="utf-8")
    subprocess.run(["svn", "add", str(target)], check=True, capture_output=True)
    subprocess.run(["svn", "commit", "-m", "initial", str(target)], check=True, capture_output=True)
    assert module.assign(str(work), "BUG-123", ["a.cs"]) == 1
    clean = work / "clean.cs"
    clean.write_text("original", encoding="utf-8")
    subprocess.run(["svn", "add", str(clean)], check=True, capture_output=True)
    subprocess.run(["svn", "commit", "-m", "initial", str(clean)], check=True, capture_output=True)
    assert module.assign(str(work), "BUG-123", ["clean.cs"]) == 1
    target.write_text("changed", encoding="utf-8")
    assert module.assign(str(work), "BUG-456", ["a.cs", "clean.cs"], release_clean=True) == 0
    assert module.assign(str(work), "BUG-123", ["a.cs", "clean.cs"], release_clean=True) == 1
    status = subprocess.run(["svn", "status", "--changelist", "BUG-123", str(work)], check=True, capture_output=True, text=True)
    assert "a.cs" in status.stdout
    assert "clean.cs" not in status.stdout
