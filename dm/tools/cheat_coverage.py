"""Reconcile source coverage against stable mappings and an actual manifest.

The report is descriptive only and never grants package or release authority.
"""


def reconcile(source_rows: list[dict], mapping: dict, manifest: dict) -> dict:
    """Validate mapping against raw source rows and finalized program manifest.

    Mapping entries use ``ordinal`` plus ``feature_id`` and optional
    ``choice_id``, or ``action='reset'``. Each feature mapping carries its
    reviewed ``group_sha256``; the finalized manifest must contain the same
    feature ``source_sha256`` and exact module binding. Mapping ``source_digest``
    identifies the raw source rows only and is intentionally not expected in
    the finalized manifest.
    """
    if not isinstance(source_rows, list) or not source_rows:
        raise ValueError("invalid source rows")
    ordinals = [row.get("ordinal") for row in source_rows]
    if any(type(n) is not int or n < 1 for n in ordinals) or len(set(ordinals)) != len(ordinals):
        raise ValueError("invalid or duplicate source ordinal")
    if set(ordinals) != set(range(1, len(ordinals) + 1)):
        raise ValueError("source ordinals must be contiguous and 1-based")

    identity_keys = ("title_id", "main_build_id", "module_build_id")
    if not isinstance(mapping, dict) or not isinstance(manifest, dict):
        raise ValueError("invalid mapping or manifest")
    for key in ("title_id", "main_build_id"):
        if not mapping.get(key) or mapping.get(key) != manifest.get(key):
            raise ValueError(f"program identity mismatch: {key}")
    modules = manifest.get("modules")
    if not isinstance(modules, list) or len({m.get("module") for m in modules if isinstance(m, dict)}) != len(modules):
        raise ValueError("invalid program modules")
    digest = mapping.get("source_digest")
    if (not isinstance(digest, str) or len(digest) != 64
            or any(row.get("source_digest") != digest for row in source_rows)):
        raise ValueError("source digest mismatch")
    module_by_name = {m["module"]: m.get("build_id") for m in modules}
    if module_by_name.get("main") != manifest.get("main_build_id"):
        raise ValueError("program identity mismatch: main module")
    if mapping.get("modules") != modules:
        raise ValueError("program identity mismatch: modules")

    features = manifest.get("features")
    if not isinstance(features, list):
        raise ValueError("invalid manifest features")
    feature_by_id = {}
    for feature in features:
        feature_id = feature.get("id") if isinstance(feature, dict) else None
        if not isinstance(feature_id, str) or not feature_id or feature_id in feature_by_id:
            raise ValueError("invalid or duplicate manifest feature id")
        binding = feature.get("bindings")
        if not isinstance(binding, list) or len(binding) != 1 or binding[0] not in modules:
            raise ValueError(f"program binding mismatch in feature {feature_id}")
        feature_by_id[feature_id] = feature

    entries = mapping.get("entries")
    if not isinstance(entries, list):
        raise ValueError("invalid mapping entries")
    source_by_ordinal = {row["ordinal"]: row for row in source_rows}
    mapped = {}
    targets = set()
    reset_ordinals_for_lookup = [entry for entry in entries
                                 if isinstance(entry, dict) and entry.get("action") == "reset"]
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("invalid mapping entry")
        ordinal = entry.get("ordinal")
        if type(ordinal) is not int or ordinal not in source_by_ordinal:
            raise ValueError("unknown source ordinal")
        if ordinal in mapped:
            raise ValueError(f"duplicate target for source ordinal {ordinal}")
        is_reset = entry.get("action") == "reset"
        if is_reset:
            if set(entry) != {"ordinal", "action", "evidence"}:
                raise ValueError("reset action requires explicit evidence")
            evidence = entry.get("evidence")
            if (not isinstance(evidence, dict)
                    or evidence.get("kind") != "verified_reset"
                    or evidence.get("source_ordinal") != ordinal
                    or not isinstance(evidence.get("implementation_id"), str)
                    or not evidence["implementation_id"]):
                raise ValueError("invalid reset action evidence")
            if "scope" in evidence:
                if not isinstance(evidence.get("scope"), str) or not evidence["scope"]:
                    raise ValueError("invalid reset evidence scope")
                evidence_choices = evidence.get("affected_choices")
                if not isinstance(evidence_choices, list) or not evidence_choices or any(
                        not isinstance(choice, str) or not choice for choice in evidence_choices):
                    raise ValueError("invalid reset evidence affected choices")
                mapped[ordinal] = ("scoped_reset", evidence["scope"],
                                   evidence["implementation_id"], tuple(sorted(evidence_choices)))
                continue
            mapped[ordinal] = "reset"
            continue
            mapped[ordinal] = "reset"
            continue
        if entry.get("action") is not None:
            raise ValueError("unknown mapping action")
        source_reset_scope = source_by_ordinal[ordinal].get("reset_scope")
        if source_reset_scope:
            evidence = next((candidate.get("evidence") for candidate in reset_ordinals_for_lookup
                             if isinstance(candidate.get("evidence"), dict)
                             and candidate["evidence"].get("scope") == source_reset_scope), None)
            if (evidence is None or entry.get("reset_scope") != evidence["scope"]
                    or entry.get("implementation_id") != evidence["implementation_id"]
                    or entry.get("choice_id") not in evidence["affected_choices"]):
                raise ValueError("reset evidence does not cover scoped source row")
        required = entry.get("required")
        if required is not None:
            if not isinstance(required, list) or not required:
                raise ValueError("invalid required choice bindings")
            required_axes = entry.get("required_axes", source_by_ordinal[ordinal].get("required_axes"))
            if not isinstance(required_axes, list) or len(required_axes) != len(set(required_axes)):
                raise ValueError("missing required choice binding axes")
            seen_axes = set()
            seen_group_axes = set()
            for option in required:
                if not isinstance(option, dict):
                    raise ValueError("invalid required choice binding")
                feature_id = option.get("feature_id")
                choice_id = option.get("choice_id")
                axis = option.get("axis")
                group_id = option.get("group_id")
                feature = feature_by_id.get(feature_id) if isinstance(feature_id, str) else None
                if feature is None or not isinstance(choice_id, str):
                    raise ValueError("unknown required feature choice")
                choices = feature.get("payload", {}).get("choices")
                if not isinstance(choices, list) or choice_id not in [
                        choice.get("id") for choice in choices if isinstance(choice, dict)]:
                    raise ValueError("unknown required feature choice")
                if option.get("group_sha256") != feature.get("source_sha256"):
                    raise ValueError("group digest mismatch for required feature")
                binding = option.get("binding")
                if binding != feature["bindings"][0] or binding not in modules:
                    raise ValueError("program binding mismatch for required feature")
                if not isinstance(axis, str) or not axis or not isinstance(group_id, str) or not group_id:
                    raise ValueError("group/axis annotation required")
                if axis in seen_axes or (group_id, axis) in seen_group_axes:
                    raise ValueError("group/axis annotations must be unique")
                seen_axes.add(axis)
                seen_group_axes.add((group_id, axis))
            if seen_axes != set(required_axes):
                raise ValueError("missing required choice binding")
            target = ("required", tuple(sorted(
                (o["feature_id"], o["choice_id"], o["group_id"], o["axis"]) for o in required)))
            if target in targets:
                raise ValueError(f"duplicate target: {target}")
            targets.add(target)
            mapped[ordinal] = target
            continue
        feature_id = entry.get("feature_id")
        feature_ids = entry.get("feature_ids")
        if feature_ids is not None:
            if not isinstance(feature_ids, list) or not feature_ids or any(
                    not isinstance(value, str) or not value for value in feature_ids):
                raise ValueError("invalid feature options")
            raise ValueError("multiple feature options are not supported; mapping unresolved")
        if not isinstance(feature_id, str) or not feature_id:
            raise ValueError("missing feature target")
        feature = feature_by_id.get(feature_id)
        if feature is None:
            raise ValueError(f"unknown feature option: {feature_id}")
        group_digest = entry.get("group_sha256")
        if (not isinstance(group_digest, str) or len(group_digest) != 64
                or feature.get("source_sha256") != group_digest):
            raise ValueError(f"group digest mismatch for feature {feature_id}")
        if entry.get("binding") != feature["bindings"][0]:
            raise ValueError(f"program binding mismatch for feature {feature_id}")
        choice_id = entry.get("choice_id")
        if choice_id is not None:
            choices = feature.get("payload", {}).get("choices")
            if not isinstance(choices, list) or choice_id not in [
                    choice.get("id") for choice in choices if isinstance(choice, dict)]:
                raise ValueError(f"unknown or mismatched choice option: {choice_id}")
            target = ("choice", feature_id, choice_id)
        else:
            if "choices" in feature.get("payload", {}):
                raise ValueError(f"missing choice option for feature: {feature_id}")
            target = ("feature", feature_id)
        if target in targets:
            raise ValueError(f"duplicate target: {target}")
        targets.add(target)
        mapped[ordinal] = target

    gameplay = [n for n, row in source_by_ordinal.items() if row.get("role") != "global_restore"]
    reset_ordinals = [n for n, row in source_by_ordinal.items() if row.get("role") == "global_restore"]
    covered_gameplay = sorted(n for n in gameplay if n in mapped and mapped[n] != "reset")
    missing_gameplay = sorted(set(gameplay) - set(covered_gameplay))
    reset_ordinal = next((n for n in reset_ordinals if mapped.get(n) == "reset"), None)
    unresolved = sorted(set(missing_gameplay) | (set(reset_ordinals) - ({reset_ordinal} if reset_ordinal else set())))
    return {
        "source_count": len(source_rows),
        "covered_gameplay_ordinals": covered_gameplay,
        "missing_gameplay_ordinals": missing_gameplay,
        "reset_ordinal": reset_ordinal,
        "unresolved_ordinals": unresolved,
        "release_authorized": False,
    }
