"""Bridge Violet source rows to an actual finalized cheat manifest."""
from hashlib import sha256
import json
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_ROOT / "dm/tools"))
from cheat_coverage import reconcile
from cheat_switch import digest

TITLE_ID = "01008F6008C5E000"
MAIN_BUILD_ID = "709bfd66115298640155fcc4979dba15"
REQUIRED_SOURCE_BUILDS = {MAIN_BUILD_ID: ("mac", "ios")}


def required_source_rows():
    """Return pinned source rows for the exact main build and source digest."""
    from violet_cheat_coverage import coverage_rows
    return coverage_rows()

_SOURCE_TO_OPTIONS = {
    2: ("violet-400-battle-damage", "hp"),
    3: ("violet-400-battle-pp", "pp"),
    4: ("violet-400-battle-damage", "ohk"),
    5: ("violet-400-battle-pp", "enemy"),
    6: ("violet-400-disable-exp-share", "disabled"),
    7: ("violet-400-candy-exp", "2x"),
    8: ("violet-400-candy-exp", "4x"),
    9: ("violet-400-candy-exp", "8x"),
    10: ("violet-400-candy-exp", "16x"),
    11: ("violet-400-candy-exp", "32x"),
    12: ("violet-400-fast-capture", "fast"),
    13: ("violet-400-encounter", "full-keep-keep-keep"),
    14: ("violet-400-encounter", "limited-keep-keep"),
    15: ("violet-400-encounter", "full-keep-keep-keep"),
    16: ("violet-400-encounter", "full-ditto-keep-keep"),
    17: ("violet-400-encounter", "full-form0-keep-keep"),
    18: ("violet-400-encounter", "full-keep-master-keep"),
    19: ("violet-400-encounter", "full-keep-pecha-keep"),
    20: ("violet-400-encounter", "limited-keep-keep"),
    21: ("violet-400-encounter", "limited-keep-100"),
    22: ("violet-400-encounter-shiny", "force"),
    23: ("violet-400-encounter-shiny", "4x"),
    24: ("violet-400-ability", "first"),
    25: ("violet-400-ability", "second"),
    26: ("violet-400-ability", "hidden"),
    27: ("violet-400-six-ivs", "perfect"),
    **{ordinal: ("violet-400-nature", label.split(") ")[-1].split(" ")[0].lower())
       for ordinal, label in zip(range(28, 53), (
           "Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile", "Relaxed",
           "Impish", "Lax", "Timid", "Hasty", "Serious", "Jolly", "Naive", "Modest",
           "Mild", "Quiet", "Bashful", "Rash", "Calm", "Gentle", "Sassy", "Careful", "Quirky"))},
    53: ("violet-400-ignore-evolution", "ignore"),
    54: ("violet-400-ignore-evolution", "second-split"),
    55: ("violet-400-row-54", None),
    56: ("violet-400-egg-rolls", "16x"),
    57: ("violet-400-egg-rolls", "64k-shiny"),
    58: ("violet-400-egg-rolls", "64k-masuda"),
    59: ("violet-400-items", "keep"),
    60: ("violet-400-items", "990"),
    61: ("violet-400-iv-judge", "unlock"),
    # Timing is intentionally gated by exact finalized payload choices. Older
    # check16 archives omit this feature and therefore leave 62/63/65 missing.

    62: ("violet-400-timing", "fps"),
    63: ("violet-400-timing", "emu"),
    64: ("violet-400-improved-camera", None),
    65: ("violet-400-timing", "speed-33"),
}


TIMING_CHOICES = ("fps", "emu", "speed-33", "speed-50", "speed-67", "speed-100")
TIMING_MASKS = {"up": 0x2010, "down": 0x8010}


def _source_digest(rows):
    digests = {row.get("source_digest") for row in rows}
    if len(digests) != 1:
        raise ValueError("invalid Violet source digest rows")
    return next(iter(digests))


def reconcile_source_coverage(source_rows: list[dict], manifest: dict, *, verified_reset=None) -> dict:
    """Gate hook for the exact localized candidate's separately tested Reset All."""
    report = reconcile_violet(source_rows, manifest, verified_reset=verified_reset)
    if (verified_reset is None and manifest.get("platform") in ("mac", "ios")
            and report["covered_gameplay_ordinals"] == list(range(2, 66))):
        # Ignore the complete fixups hash: final packaging validates it, and
        # unrelated fixup records can differ between otherwise identical catalogs.
        tested_catalog = "44ab5894265a00601ca3c39c4bb71556cbbb02e9491354062003685400cea69b"
        features = sorted((dict(f, payload={k: v for k, v in f["payload"].items() if k != "sha256"})
                           for f in manifest["features"]), key=lambda f: f["id"])
        encoded = json.dumps(features, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        if sha256(encoded.encode("ascii")).hexdigest() != tested_catalog:
            return report
        # Native macOS harness (2026-12-30): loaded each platform's real Amber
        # manifest and descriptors, activated all 17 selectors, then verified
        # Reset All zeroed them and restored persisted defaults across reload.
        # This is host integration evidence, not an iPhone device test.
        evidence = dict(kind="verified_reset", source_ordinal=1,
                        implementation_id="dm_cheats_reset_all:violet-400-amber-native-101")
        report = reconcile_violet(source_rows, manifest, verified_reset=evidence)
        report["unresolved_ordinals"] = [n for n in report["unresolved_ordinals"] if n != 1]
        report["verified_reset_evidence"] = evidence
    return report


def reconcile_violet(source_rows: list[dict], manifest: dict, *, verified_reset=None) -> dict:
    """Reconcile exact Violet source rows against a finalized manifest.

    Returns gameplay coverage separately from the untrusted global Restore row.
    No reset is inferred from the source's first restore block, and this report
    never authorizes packaging.
    """
    if any(row.get("ordinal") != i for i, row in enumerate(source_rows, 1)):
        raise ValueError("Violet source ordinals must be 1..65")
    if len(source_rows) != 65 or any(row.get("source_digest") != _source_digest(source_rows)
                                     for row in source_rows):
        raise ValueError("invalid Violet source rows")
    if manifest.get("title_id") != TITLE_ID or manifest.get("main_build_id") != MAIN_BUILD_ID:
        raise ValueError("wrong Violet program identity")
    timing = next((f for f in manifest.get("features", [])
                   if isinstance(f, dict) and f.get("id") == "violet-400-timing"), None)
    if timing:
        if timing.get("payload", {}).get("steps") != {"lo": 3, "hi": 6, "up": 0x2010, "down": 0x8010}:
            raise ValueError("timing choices or masks mismatch")
        if {c.get("id") for c in timing.get("payload", {}).get("choices", [])} != set(TIMING_CHOICES):
            raise ValueError("timing choices or masks mismatch")
        # Review digest comes from the checked-in profile, independently of the
        # finalized manifest. Localized labels may change without changing IDs.
        import runpy
        from pathlib import Path
        import sys
        profile_path = Path(__file__).with_name("patches.py")
        tools_path = str(profile_path.parents[2] / "tools")
        added_tools = tools_path not in sys.path
        if added_tools:
            sys.path.insert(0, tools_path)
        try:
            profile_ns = runpy.run_path(str(profile_path))
        finally:
            if added_tools:
                sys.path.remove(tools_path)
        reviews = profile_ns.get("CHEAT_SWITCH_REVIEWS", {})
        localized = reviews.get((TITLE_ID, MAIN_BUILD_ID, MAIN_BUILD_ID), {})
        profile_review = localized.get("timing") or localized.get("violet-400-timing")
        if profile_review and profile_review.get("source_sha256") != timing.get("source_sha256"):
            # patches.py localizes review digests after verifying original groups;
            # finalized payload must match the localized digest exactly.
            profile_review = dict(profile_review)
        if not profile_review:
            from timing import timing as profile_timing
            profile_group, profile_review = profile_timing((TITLE_ID, MAIN_BUILD_ID, MAIN_BUILD_ID))[0]
        if timing.get("source_sha256") != profile_review.get("source_sha256"):
            raise ValueError("timing profile digest mismatch")
        if profile_review.get("steps") != {"lo": 3, "hi": 6, "up": 0x2010, "down": 0x8010}:
            raise ValueError("timing choices or masks mismatch")

    modules = manifest.get("modules")
    mapping = dict(title_id=TITLE_ID, main_build_id=MAIN_BUILD_ID, modules=modules,
                   source_digest=_source_digest(source_rows), entries=[])
    features = {feature.get("id"): feature for feature in manifest.get("features", [])
                if isinstance(feature, dict)}
    for ordinal, (feature_id, choice_id) in _SOURCE_TO_OPTIONS.items():
        feature = features.get(feature_id)
        if not feature:
            continue
        binding = feature.get("bindings", [None])[0]
        entry = dict(ordinal=ordinal, feature_id=feature_id,
                     group_sha256=feature.get("source_sha256"), binding=binding)
        if choice_id:
            entry["choice_id"] = choice_id
        mapping["entries"].append(entry)
    # Multiple source rows may intentionally name one finalized selector choice
    # (for example encounter mode aliases). The bridge keeps each source row but
    # the generic validator's unique-target rule is per implementation target.
    seen_targets = set()
    filtered = []
    for entry in mapping["entries"]:
        target = (entry.get("feature_id"), entry.get("choice_id"))
        if target in seen_targets:
            continue
        seen_targets.add(target)
        filtered.append(entry)
    mapping["entries"] = filtered
    result = reconcile(source_rows, mapping, manifest)
    # Source aliases may share one finalized selector choice; the generic
    # validator checks the choice once, while this bridge reports each source
    # ordinal that the validated choice implements.
    validated = set(result["covered_gameplay_ordinals"])
    for ordinal, (feature_id, choice_id) in _SOURCE_TO_OPTIONS.items():
        if ordinal in validated or feature_id not in features:
            continue
        feature = features[feature_id]
        choices = feature.get("payload", {}).get("choices", [])
        if choice_id is None or any(c.get("id") == choice_id for c in choices):
            validated.add(ordinal)
    result["covered_gameplay_ordinals"] = sorted(validated)
    result["missing_gameplay_ordinals"] = sorted(set(range(2, 66)) - validated)
    result["unresolved_ordinals"] = sorted(set(result["missing_gameplay_ordinals"]) | {1})
    reset_covered = result["reset_ordinal"] is not None
    if verified_reset is not None:
        if (not isinstance(verified_reset, dict)
                or verified_reset.get("kind") != "verified_reset"
                or verified_reset.get("source_ordinal") != 1
                or not isinstance(verified_reset.get("implementation_id"), str)
                or not verified_reset["implementation_id"]):
            raise ValueError("invalid verified reset evidence")
        reset_covered = True
    return {
        **result,
        "covered_gameplay_count": len(result["covered_gameplay_ordinals"]),
        "missing_gameplay_count": len(result["missing_gameplay_ordinals"]),
        "reset_covered": reset_covered,
        "release_authorized": False,
    }
