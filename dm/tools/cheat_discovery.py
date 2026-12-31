"""Deterministic discovery and staging of exact-build external cheat sources."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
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


def _lexical_inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _validate_work_paths(work_dir: Path) -> tuple[Path, Path, Path]:
    work_dir = Path(work_dir).absolute()
    if work_dir.exists() and (os.lstat(work_dir).st_mode & 0o170000) != 0o040000:
        raise ValueError(f"unsafe work directory: {work_dir}")
    staged_dir = work_dir / "cheats"
    inventory = work_dir / "cheat-source-inventory.json"
    marker = work_dir / ".cheat-discovery-generated.json"
    for path in (staged_dir, inventory, marker):
        try:
            os.lstat(path)
        except FileNotFoundError:
            continue
        if path.is_symlink():
            raise ValueError(f"unsafe generated path: {path}")
        if not _lexical_inside(path, work_dir):
            raise ValueError(f"generated path escapes work directory: {path}")
    if staged_dir.exists() and not _inside(staged_dir.resolve(), work_dir.resolve()):
        raise ValueError(f"staging directory escapes work directory: {staged_dir}")
    return work_dir, staged_dir, marker


def discover_sources(root: Path, title_id: str, work_dir: Path) -> SourceDiscovery:
    """Discover safe files in ``root/title_id/cheats`` and stage exact BID TXT files.

    Only the selected game's title directory is inspected. Symlinks and files whose
    resolved path escapes that directory are ignored, so an input tree cannot pull
    sources from another title or from outside the game input root.
    """
    root = Path(root).absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"unsafe input root: {root}")
    work_dir, staged_dir, marker = _validate_work_paths(work_dir)
    title_id = str(title_id).upper()
    title_root = (root / title_id).absolute()
    if not title_root.is_dir():
        matches = [p for p in root.iterdir() if p.is_dir() and p.name.casefold() == title_id.casefold()]
        title_root = matches[0] if len(matches) == 1 else title_root
    cheats_root = title_root / "cheats"
    cheats_real = cheats_root.resolve()
    root_real = root.resolve()
    if not _safe_dir(title_root, root) or not _safe_dir(cheats_root, title_root):
        inventory = {"source_present": False, "candidates": [], "selected": [], "conflicts": []}
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "cheat-source-inventory.json").write_text(
            json.dumps(inventory, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return SourceDiscovery(False, [], [], [], staged_dir)

    candidates: list[dict] = []
    by_bid: dict[str, list[dict]] = {}
    for path in sorted(cheats_root.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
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
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "cheat-source-inventory.json").write_text(
            json.dumps(inventory, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return SourceDiscovery(bool(candidates), candidates, selected, conflicts, staged_dir)


def stage_matching_source(discovery: SourceDiscovery, bid: str, work_dir: Path) -> Path | None:
    """Stage one authoritative BID, cleaning only a fully verified generated file."""
    work_dir, staged_dir, marker = _validate_work_paths(work_dir)
    expected_bid = bid[:16].upper()
    target = staged_dir / f"{expected_bid}.txt"
    try:
        target_stat = os.lstat(target)
    except FileNotFoundError:
        target_stat = None
    if target_stat is not None and (target.is_symlink() or not target.is_file()):
        raise ValueError(f"unsafe staging target: {target}")
    cleanup_path = None
    owned_target = False
    if marker.exists():
        try:
            old = json.loads(marker.read_text(encoding="utf-8"))
            old_path = Path(old["path"]).absolute()
            old_digest = old["sha256"]
            valid = (old.get("generated") is True and
                     _inside(old_path, staged_dir) and _BID.fullmatch(old_path.stem or "") and
                     old_path.suffix == ".txt" and
                     len(old_digest) == 64 and old_path.is_file() and
                     sha256(old_path.read_bytes()).hexdigest() == old_digest)
        except (OSError, KeyError, TypeError, ValueError):
            valid = False
        if not valid:
            raise ValueError(f"unsafe generated marker: {marker}")
        cleanup_path = old_path
        owned_target = old_path == target
    matches = [row for row in discovery.selected if row["source_bid"] == expected_bid]
    if len(matches) != 1:
        if cleanup_path is not None:
            cleanup_path.unlink()
            marker.unlink()
        return None
    source = Path(matches[0]["path"])
    data = source.read_bytes()
    digest = sha256(data).hexdigest()
    if digest != matches[0]["sha256"] or len(data) != matches[0]["size"]:
        raise ValueError(f"source changed during discovery: {source}")
    staged_dir.mkdir(parents=True, exist_ok=True)
    if target.exists() and not owned_target:
        raise ValueError(f"refusing to overwrite user-owned target: {target}")
    if cleanup_path is not None and cleanup_path != target:
        cleanup_path.unlink()
    target.write_bytes(data)
    matches[0]["staged_sha256"] = digest
    inventory_path = work_dir / "cheat-source-inventory.json"
    if inventory_path.is_file() and not inventory_path.is_symlink():
        try:
            inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
            for row in inventory.get("selected", []):
                if row.get("source_bid") == expected_bid:
                    row["staged_sha256"] = digest
            inventory_path.write_text(json.dumps(inventory, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except (OSError, ValueError, TypeError):
            raise ValueError(f"unsafe inventory: {inventory_path}")
    marker.write_text(json.dumps({"generated": True, "path": str(target),
                                  "sha256": digest}, sort_keys=True) + "\n", encoding="utf-8")
    return target
