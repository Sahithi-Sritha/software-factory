"""The feature list: the factory's shared memory of what done means.

Rules (from Anthropic's long-running agent harness work):
- Every feature starts with "passes": false.
- JSON, not Markdown: models are less likely to rewrite it.
- Only the gate flips a feature to passing. Builders never edit this file.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

FILE = "feature_list.json"


@dataclass
class Feature:
    id: str
    description: str
    steps: list[str] = field(default_factory=list)
    category: str = "functional"
    passes: bool = False
    tries: int = 0
    last_reason: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "Feature":
        return cls(
            id=str(d["id"]),
            description=str(d["description"]),
            steps=list(d.get("steps", [])),
            category=str(d.get("category", "functional")),
            passes=bool(d.get("passes", False)),
            tries=int(d.get("tries", 0)),
            last_reason=str(d.get("last_reason", "")),
        )


def load(repo: Path) -> list[Feature]:
    path = repo / FILE
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    items = data["features"] if isinstance(data, dict) else data
    feats = [Feature.from_dict(x) for x in items]
    ids = [f.id for f in feats]
    if len(ids) != len(set(ids)):
        raise ValueError("feature_list.json has duplicate ids")
    return feats


def save(repo: Path, feats: list[Feature]) -> None:
    payload = {"features": [f.__dict__ for f in feats]}
    (repo / FILE).write_text(json.dumps(payload, indent=2) + "\n")


def next_failing(feats: list[Feature], limit: int, max_tries: int) -> list[Feature]:
    """Pick the next features to build: failing, and not out of tries."""
    return [f for f in feats if not f.passes and f.tries < max_tries][:limit]


def check_no_tampering(before: list[Feature], after: list[Feature]) -> list[str]:
    """Return problems if anyone removed, rewrote or self-passed a feature."""
    problems: list[str] = []
    b = {f.id: f for f in before}
    a = {f.id: f for f in after}
    for fid in b:
        if fid not in a:
            problems.append(f"feature {fid} was removed")
            continue
        if (a[fid].description, a[fid].steps) != (b[fid].description, b[fid].steps):
            problems.append(f"feature {fid} was rewritten")
        if a[fid].passes and not b[fid].passes:
            problems.append(f"feature {fid} was marked passing outside the gate")
    return problems
