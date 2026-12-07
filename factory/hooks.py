"""Agent SDK hook callbacks: the control plane around each agent.

PreToolUse  -> factory.guard decides. A deny is final; the prompt cannot undo it,
              and it is written to .factory/audit.jsonl with the reason.
PostToolUse -> every executed tool call is written to .factory/audit.jsonl.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .guard import check_tool


def make_pre_tool_use(read_only: bool, audit_file: Path | None = None,
                      role: str = "builder", feature_id: str = "-"):
    async def pre_tool_use(input_data, tool_use_id, context):
        tool_input = input_data.get("tool_input", {}) or {}
        verdict = check_tool(input_data.get("tool_name", ""), tool_input, read_only)
        if verdict.allowed:
            return {}
        if audit_file is not None:
            audit_file.parent.mkdir(parents=True, exist_ok=True)
            record = {
                "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "role": role,
                "feature": feature_id,
                "tool": input_data.get("tool_name"),
                "file": tool_input.get("file_path"),
                "command": tool_input.get("command"),
                "blocked": True,
                "reason": verdict.reason,
            }
            with audit_file.open("a") as f:
                f.write(json.dumps(record) + "\n")
        return {
            "hookSpecificOutput": {
                "hookEventName": input_data.get("hook_event_name", "PreToolUse"),
                "permissionDecision": "deny",
                "permissionDecisionReason": verdict.reason,
            }
        }

    return pre_tool_use


def make_post_tool_use(audit_file: Path, role: str, feature_id: str):
    audit_file.parent.mkdir(parents=True, exist_ok=True)

    async def post_tool_use(input_data, tool_use_id, context):
        tool_input = input_data.get("tool_input", {}) or {}
        record = {
            "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "role": role,
            "feature": feature_id,
            "tool": input_data.get("tool_name"),
            "file": tool_input.get("file_path"),
            "command": tool_input.get("command"),
        }
        with audit_file.open("a") as f:
            f.write(json.dumps(record) + "\n")
        return {}

    return post_tool_use


def build_hooks(audit_file: Path, role: str, feature_id: str, read_only: bool):
    from claude_agent_sdk import HookMatcher  # imported late so tests run without the SDK

    return {
        "PreToolUse": [HookMatcher(matcher=None, hooks=[make_pre_tool_use(read_only, audit_file, role, feature_id)])],
        "PostToolUse": [HookMatcher(matcher=None, hooks=[make_post_tool_use(audit_file, role, feature_id)])],
    }
