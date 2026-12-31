"""Deterministic discovery and staging of exact-build external cheat sources."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
import re
import shutil
from pathlib import Path

_BID = re.compile(r"^[0-9a-fA-F]{16}$")


@dataclass(frozen=True)
class SourceDiscovery:
    source_present: bool
    candidates: list[dict]
    selected: list[dict]
    conflicts: list[dict]
    staged_dir: Path


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _record(path: Path, root: Path, title_id: str, source_bid: str | None, reason: str | None = None) -> dict:
    stat = path.stat()
    row = {
        "path": str(path),
        "relative_path": str(path.relative_to(root)),
        "source_bid": source_bid,
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "program_title_id": title_id,
    }
    if reason:
        row["reason"] = reason
    return row


def discover_sources(root: Path, title_id: str, work_dir: Path) -> SourceDiscovery:
    """Discover safe files in ``root/title_id/cheats`` and stage exact BID TXT files.

    Only the selected game's title directory is inspected. Symlinks and files whose
    resolved path escapes that directory are ignored, so an input tree cannot pull
    sources from another title or from outside the game input root.
    """
    root = Path(root).absolute()
    title_id = str(title_id).upper()
    title_root = (root / title_id).absolute()
    if not title_root.is_dir():
        matches = [p for p in root.iterdir() if p.is_dir() and p.name.casefold() == title_id.casefold()]
        title_root = matches[0] if len(matches) == 1 else title_root
    cheats_root = title_root / "cheats"
    cheats_real = cheats_root.resolve()
    root_real = root.resolve()
    staged_dir = Path(work_dir) / "cheats"
    if not cheats_root.is_dir() or cheats_root.is_symlink():
        return SourceDiscovery(False, [], [], [], staged_dir)

    candidates: list[dict] = []
    by_bid: dict[str, list[dict]] = {}
    for path in sorted(cheats_root.iterdir(), key=lambda p: p.name.casefold()):
        if path.is_symlink() or not path.is_file():
            continue
        real = path.resolve()
        if not _inside(real, cheats_real) or not _inside(real, root_real):
            continue
        stem, suffix = path.stem, path.suffix
        bid = stem.upper() if suffix.casefold() == ".txt" and _BID.fullmatch(stem) else None
        reason = None if bid else "non-standard filename"
        row = _record(path, root, title_id, bid, reason)
        candidates.append(row)
        if bid:
            by_bid.setdefault(bid, []).append(row)

    selected: list[dict] = []
    conflicts: list[dict] = []
    for bid in sorted(by_bid):
        rows = sorted(by_bid[bid], key=lambda r: r["relative_path"])
        if len(rows) > 1:
            conflicts.append({"source_bid": bid, "paths": [r["relative_path"] for r in rows], "reason": "duplicate same-BID source"})
        else:
            selected.append(rows[0])

    # The caller chooses the final BID after discovery; this function stages every
    # exact-BID candidate in the input layout, while the build integration filters it.
    staged_dir.mkdir(parents=True, exist_ok=True) if selected else None
    for row in selected:
        target = staged_dir / (row["source_bid"] + ".txt")
        shutil.copyfile(row["path"], target)
    inventory = {"source_present": bool(candidates), "candidates": candidates,
                 "selected": selected, "conflicts": conflicts}
    if candidates or conflicts:
        Path(work_dir).mkdir(parents=True, exist_ok=True)
        (Path(work_dir) / "cheat-source-inventory.json").write_text(
            json.dumps(inventory, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return SourceDiscovery(bool(candidates), candidates, selected, conflicts, staged_dir)
