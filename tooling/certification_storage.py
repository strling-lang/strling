"""Small controller-owned retirement records; these do not grant evidence authority."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


def retirement_record(
    *,
    worktree: Path,
    output: Path,
    source_sha: str,
    purpose: str,
    status: str,
    preserved: list[dict[str, Any]],
    source_clean: bool,
) -> dict[str, Any]:
    """Independently re-read retained objects before offering scratch for review.

    An exact leaf list is a discovery aid, never a substitute for fresh process,
    hard-link, source, and evidence-reference clearance at deletion time.
    """
    if status not in {"running", "passed", "failed"}:
        raise ValueError("unknown controller state")
    if len(source_sha) != 40 or any(c not in "0123456789abcdef" for c in source_sha):
        raise ValueError("exact source SHA required")
    worktree, output = worktree.absolute(), output.resolve(strict=True)
    if output.is_relative_to(worktree.resolve()):
        raise ValueError("durable evidence must be outside compiler scratch")
    verified = bool(preserved)
    for item in preserved:
        relative = Path(item["path"])
        path = output / relative
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("evidence escapes durable output")
        for ancestor in [path, *path.parents]:
            if ancestor == output:
                break
            if (
                ancestor.is_symlink()
                or getattr(ancestor.lstat(), "st_file_attributes", 0) & 1024
            ):
                raise ValueError("evidence crosses a link")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if path.stat().st_size != item["size_bytes"] or digest != item["sha256"]:
            raise ValueError("retained evidence identity changed")
    leaves = []
    for target in ("target", "core/internal/target", "bindings/interop/target"):
        for profile in ("debug", "release"):
            for leaf in ("incremental", "deps"):
                path = worktree / target / profile / leaf
                if path.is_dir():
                    leaves.append(str(path))
    return {
        "schema_version": "1.0.0",
        "authoritative": False,
        "project": "STRling",
        "source_sha": source_sha,
        "purpose": purpose,
        "controller_pid": os.getpid(),
        "status": status,
        "worktree": str(worktree),
        "durable_evidence_directory": str(output),
        "evidence_objects": preserved,
        "evidence_reverified": verified,
        "source_clean": source_clean,
        "optional_incremental_budget_bytes": 0,
        "candidate_leaves": leaves,
        "retirement_review_ready": status == "passed" and verified and source_clean,
        "required_fresh_checks": [
            "controller and descendants terminated; no active lease or process",
            "source SHA and unique modifications; current dependencies and subjects",
            "retained evidence hashes and authoritative reference closure",
            "canonical containment, reparse points, hard links and exclusive access",
            "exact deletion manifest; supported Git lifecycle for any whole worktree",
        ],
        "protected": [
            "source/Git",
            "evidence/subjects",
            "final libraries/packages",
            "toolchains/offline inputs",
            "unique diagnostics",
        ],
    }


def write_retirement_record(path: Path, **kwargs: Any) -> None:
    record = retirement_record(**kwargs)
    path.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
