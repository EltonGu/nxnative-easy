"""Deterministic discovery and staging of exact-build external cheat sources."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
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


def _safe_dir(path: Path, parent: Path) -> bool:
    return path.is_dir() and not path.is_symlink() and _inside(path.resolve(), parent.resolve())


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
    work_dir = Path(work_dir).absolute()
    staged_dir = work_dir / "cheats"
    if not _safe_dir(title_root, root) or not _safe_dir(cheats_root, title_root):
        return SourceDiscovery(False, [], [], [], staged_dir)
    if work_dir.exists() and (work_dir.is_symlink() or not _inside(work_dir.resolve(), root.parent.resolve())):
        raise ValueError(f"work directory escapes its parent: {work_dir}")
    if staged_dir.exists() and (staged_dir.is_symlink() or not _inside(staged_dir.resolve(), work_dir.resolve())):
        raise ValueError(f"staging directory escapes work directory: {staged_dir}")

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

    # Discovery is inventory-only. The build integration stages the authoritative BID.
    inventory = {"source_present": bool(candidates), "candidates": candidates,
                 "selected": selected, "conflicts": conflicts}
    if candidates or conflicts:
        Path(work_dir).mkdir(parents=True, exist_ok=True)
        (Path(work_dir) / "cheat-source-inventory.json").write_text(
            json.dumps(inventory, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return SourceDiscovery(bool(candidates), candidates, selected, conflicts, staged_dir)


def stage_matching_source(discovery: SourceDiscovery, bid: str, work_dir: Path) -> Path | None:
    """Stage one authoritative BID, cleaning only files previously generated here."""
    work_dir = Path(work_dir).absolute()
    staged_dir = work_dir / "cheats"
    marker = work_dir / ".cheat-discovery-generated.json"
    if marker.is_file():
        try:
            old = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        old_path = Path(old.get("path", ""))
        if old.get("generated") and old_path.is_file() and _inside(old_path.resolve(), work_dir.resolve()):
            old_path.unlink()
    matches = [row for row in discovery.selected if row["source_bid"] == bid.upper()]
    if len(matches) != 1:
        marker.unlink(missing_ok=True)
        return None
    if staged_dir.exists() and (staged_dir.is_symlink() or not _inside(staged_dir.resolve(), work_dir.resolve())):
        raise ValueError(f"staging directory escapes work directory: {staged_dir}")
    staged_dir.mkdir(parents=True, exist_ok=True)
    target = staged_dir / f"{bid[:16].upper()}.txt"
    if target.exists() and target.is_symlink():
        raise ValueError(f"staging target is symlink: {target}")
    data = Path(matches[0]["path"]).read_bytes()
    target.write_bytes(data)
    marker.write_text(json.dumps({"generated": True, "path": str(target),
                                  "sha256": sha256(data).hexdigest()}, sort_keys=True) + "\n", encoding="utf-8")
    return target
