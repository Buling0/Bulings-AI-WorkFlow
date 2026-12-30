import json
import subprocess
import sys

from bulings import setup
from bulings.xiaoliang_mcp import call_docs


def test_mcp_only_merges_and_preserves(tmp_path, monkeypatch):
    for folder in ("Assets", "ProjectSettings", ".cursor", ".codex"):
        (tmp_path / folder).mkdir()
    scripts = tmp_path / ".agents/skills/xiaoshan-docs/scripts"
    scripts.mkdir(parents=True)
    for name in ("list", "read", "lib"):
        (scripts / (name + ".mjs")).touch()
    monkeypatch.setattr(setup.shutil, "which", lambda name: "node")
    toml = tmp_path / ".codex/config.toml"
    cursor = tmp_path / ".cursor/mcp.json"
    original = b'# keep\n[mcp_servers.unity]\ncommand="original"\n'
    toml.write_bytes(original)
    cursor.write_text('{"mcpServers":{"unity":{"url":"keep"}}}')
    args = ["--project", str(tmp_path), "--mcp-only"]
    assert setup.main(args) == 0
    saved = toml.read_bytes(), cursor.read_bytes()
    assert setup.main(args) == 0
    assert saved == (toml.read_bytes(), cursor.read_bytes())
    assert saved[0].startswith(original)
    servers = json.loads(saved[1])["mcpServers"]
    assert servers["unity"]["url"] == "keep"
    for name, tool in [("bulings-xiaoliang", "list_assigned_bugs"), ("bulings-xiaoshan", "list_docs")]:
        assert name in toml.read_text(encoding="utf-8")
        result = subprocess.run([sys.executable, *servers[name]["args"]],
                                input=b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
                                capture_output=True, check=True, timeout=10)
        assert json.loads(result.stdout)["result"]["tools"][0]["name"] == tool
    toml.write_bytes(b"invalid = [")
    cursor.write_text('{"mcpServers":{"bulings-xiaoliang":{"command":"custom"}}}')
    assert setup.main(args) == 2
    assert toml.read_bytes() == b"invalid = ["
    assert json.loads(cursor.read_bytes())["mcpServers"]["bulings-xiaoliang"]["command"] == "custom"


def test_docs_limits_arguments_and_output(tmp_path, monkeypatch):
    scripts = tmp_path / ".agents/skills/xiaoshan-docs/scripts"
    scripts.mkdir(parents=True)
    (scripts / "read.mjs").touch()
    monkeypatch.setattr(setup.shutil, "which", lambda name: "node")
    params = {"name": "read_doc", "arguments": {"uuid": "../invalid"}}
    assert call_docs(str(tmp_path), params)["isError"]
    params["arguments"]["uuid"] = "A" * 16

    def run(cmd, **kwargs):
        assert cmd == ["node", str(scripts / "read.mjs"), "--uuid", "A" * 16, "--json"]
        return subprocess.CompletedProcess(cmd, 0, b'{"text":"ok","localFile":"private"}')

    monkeypatch.setattr(subprocess, "run", run)
    assert call_docs(str(tmp_path), params)["structuredContent"] == {"text": "ok"}
