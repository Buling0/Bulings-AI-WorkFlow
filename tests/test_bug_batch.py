from bulings import runner


def test_bug_batch_skips_flow_gate_and_continues_after_failure(monkeypatch, capsys):
    seen = []
    def fake_run(command):
        seen.append(command)
        return 2 if len(seen) == 1 else 0
    monkeypatch.setattr(runner, "run_workflow", fake_run)
    result = runner.run_bug_batch("project", ["https://example.com/RE-1", "https://example.com/RE-2"], [], None, False)
    assert result == 2
    assert len(seen) == 2
    assert all(command.overrides.no_flow for command in seen)
    assert "待处理" in capsys.readouterr().out
