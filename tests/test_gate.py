import asyncio
import subprocess

from factory import gitops as G
from factory.config import Config
from factory.hooks import make_pre_tool_use
from factory.orchestrator import _parse_verdict, run_gate


def test_gate_reads_exit_code(tmp_path):
    ok, _ = run_gate(tmp_path, "exit 0")
    bad, tail = run_gate(tmp_path, "echo boom; exit 1")
    assert ok and not bad and "boom" in tail


def test_parse_verdict():
    assert _parse_verdict('notes\n{"verdict": "pass", "reasons": []}')["verdict"] == "pass"
    assert _parse_verdict("no json here") is None


def test_sdk_hook_denies():
    hook = make_pre_tool_use(read_only=False)
    out = asyncio.run(hook({"tool_name": "Bash", "tool_input": {"command": "git push origin main"},
                            "hook_event_name": "PreToolUse"}, None, None))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert asyncio.run(hook({"tool_name": "Bash", "tool_input": {"command": "pytest"}}, None, None)) == {}


def test_worktree_cycle(tmp_path):
    subprocess.run(["git", "init", "-b", "main", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "a.txt").write_text("x")
    G.git(tmp_path, "add", ".")
    G.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init")
    G.ignore_factory_dir(tmp_path)
    wt = G.add_worktree(tmp_path, "F 1", "main")
    (wt / "b.txt").write_text("y")
    G.commit_all(wt, "build")
    assert G.has_changes(wt, "main")
    assert G.branch_exists(tmp_path, "factory/F-1")
    G.remove_worktree(tmp_path, wt)
    assert G.git(tmp_path, "status", "--porcelain") == ""


def test_config_defaults(tmp_path):
    (tmp_path / "factory.toml").write_text('[factory]\nparallel_builders = 5\nunknown = 1\n')
    cfg = Config.load(tmp_path)
    assert cfg.parallel_builders == 5 and cfg.merge == "branch"
