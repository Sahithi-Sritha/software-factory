"""CLI: python -m factory run --repo PATH [--request "..."]"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="factory", description="An autonomous software factory with Claude.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="plan if needed, then build, inspect and gate the next failing features")
    r.add_argument("--repo", default=".", help="path to the target git repository")
    r.add_argument("--request", help="a short product request; used only when feature_list.json does not exist yet")
    s = sub.add_parser("status", help="show the feature list")
    s.add_argument("--repo", default=".")
    a = p.parse_args(argv)

    if a.cmd == "status":
        from . import features as F
        feats = F.load(Path(a.repo))
        for f in feats:
            print(f"[{'x' if f.passes else ' '}] {f.id}  tries={f.tries}  {f.description}")
        done = sum(f.passes for f in feats)
        print(f"{done}/{len(feats)} passing")
        return 0

    from .orchestrator import run
    return asyncio.run(run(Path(a.repo), a.request))


if __name__ == "__main__":
    sys.exit(main())
