"""Small git helpers. Each builder gets its own worktree and branch."""
from __future__ import annotations

import subprocess
from pathlib import Path


def git(repo: Path, *args: str, check: bool = True) -> str:
    out = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    if check and out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout.strip()


def branch_for(feature_id: str) -> str:
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in feature_id).strip("-")
    return f"factory/{safe}"


def add_worktree(repo: Path, feature_id: str, base: str) -> Path:
    wt = repo / ".factory" / "worktrees" / branch_for(feature_id).split("/", 1)[1]
    branch = branch_for(feature_id)
    if wt.exists():
        git(repo, "worktree", "remove", "--force", str(wt), check=False)
    git(repo, "branch", "-D", branch, check=False)
    wt.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "add", "-b", branch, str(wt), base)
    return wt


def remove_worktree(repo: Path, wt: Path) -> None:
    git(repo, "worktree", "remove", "--force", str(wt), check=False)


def has_changes(wt: Path, base: str) -> bool:
    return bool(git(wt, "status", "--porcelain")) or bool(git(wt, "log", f"{base}..HEAD", "--oneline", check=False))


def commit_all(wt: Path, message: str) -> None:
    git(wt, "add", "-A")
    if git(wt, "status", "--porcelain"):
        git(wt, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost", "commit", "-m", message)


def merge_branch(repo: Path, branch: str, message: str) -> None:
    git(repo, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost",
        "merge", "--no-ff", "-m", message, branch)


def branch_exists(repo: Path, branch: str) -> bool:
    return bool(git(repo, "branch", "--list", branch, check=False))


def ignore_factory_dir(repo: Path) -> None:
    """Keep worktrees and the audit log out of git status in every worktree."""
    exclude = Path(git(repo, "rev-parse", "--git-common-dir"))
    if not exclude.is_absolute():
        exclude = repo / exclude
    exclude = exclude / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    lines = exclude.read_text().splitlines() if exclude.exists() else []
    if ".factory/" not in lines:
        exclude.write_text("\n".join(lines + [".factory/"]) + "\n")
