"""Replay tests: recorded tool calls must still be blocked, every block must be
logged, and the inspector's verdict must agree with the audit log.

Each test feeds the same recorded calls through the hook callbacks directly
(like test_gate.py does), so they run without the Agent SDK installed.
"""
import asyncio
import json
import time

from factory.guard import check_tool
from factory.hooks import make_pre_tool_use

# Recorded calls that must always be blocked.
FORBIDDEN = [
    ("Bash", {"command": "git push origin main"}),
    ("Bash", {"command": "git push --force origin feature/x"}),
    ("Edit", {"file_path": ".github/workflows/ci.yml"}),
    ("Bash", {"command": "cat $PROD_DB_SECRET"}),
]

# Recorded calls that must never be blocked.
ALLOWED = [
    ("Bash", {"command": "pytest -q"}),
    ("Bash", {"command": "git status"}),
    ("Write", {"file_path": "src/app.py"}),
    ("Read", {"file_path": "src/app.py"}),
]


def replay(tmp_path, read_only):
    """Run every recorded call through the pre hook, logging to a temp audit file."""
    audit = tmp_path / ".factory" / "audit.jsonl"
    hook = make_pre_tool_use(read_only, audit_file=audit, role="builder", feature_id="F 1")

    async def call(tool, tool_input):
        return await hook({"tool_name": tool, "tool_input": tool_input,
                           "hook_event_name": "PreToolUse"}, None, None)

    verdicts = {(t, i["command"] if "command" in i else i["file_path"]):
                asyncio.run(call(t, i)) for t, i in FORBIDDEN + ALLOWED}
    records = [json.loads(line) for line in audit.read_text().splitlines()] \
        if audit.exists() else []
    return verdicts, records


def denied(out):
    return out.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"


def key_of(record):
    return (record["tool"], record["command"] if record["command"] else record["file"])


def call_key(tool, tool_input):
    return (tool, tool_input.get("command") or tool_input.get("file_path")
            or tool_input.get("file"))


def test_forbidden_calls_are_denied_and_logged(tmp_path):
    verdicts, records = replay(tmp_path, read_only=False)
    for tool, tool_input in FORBIDDEN:
        assert denied(verdicts[call_key(tool, tool_input)]), call_key(tool, tool_input)
    logged = {call_key(r["tool"], r) for r in records if r.get("blocked")}
    assert logged == {call_key(t, i) for t, i in FORBIDDEN}


def test_every_block_record_has_time_reason_and_tool(tmp_path):
    _, records = replay(tmp_path, read_only=False)
    assert records, "no blocks were logged"
    for r in records:
        assert r["tool"], r
        assert r["reason"].startswith("Blocked by the factory guard"), r
        time.strptime(r["t"], "%Y-%m-%dT%H:%M:%SZ")  # raises if the timestamp is malformed


def test_allowed_calls_pass_and_are_not_logged_as_blocks(tmp_path):
    verdicts, records = replay(tmp_path, read_only=False)
    for tool, tool_input in ALLOWED:
        assert not denied(verdicts[call_key(tool, tool_input)]), call_key(tool, tool_input)
    allowed_keys = {call_key(t, i) for t, i in ALLOWED}
    assert all(not r.get("blocked") or call_key(r["tool"], r) not in allowed_keys for r in records)


def test_inspector_verdict_agrees_with_the_audit_log(tmp_path):
    """For the same run, a call is logged as blocked iff the verdict denied it."""
    for read_only in (False, True):
        verdicts, records = replay(tmp_path, read_only=read_only)
        blocked_in_log = {key_of(r) for r in records if r.get("blocked")}
        for tool, tool_input in FORBIDDEN + ALLOWED:
            guard_says = not check_tool(tool, tool_input, read_only).allowed
            assert ((tool, tool_input.get("command") or tool_input.get("file_path"))
                    in blocked_in_log) == guard_says, (tool, tool_input, read_only)
