"""Pure, reusable validation and resolution for shared variant switch plans.

This module deliberately has no host or rewriter side effects.  A plan is a
canonical description of selector bytes, their owned sites, and feature choices.
"""
from __future__ import annotations

import re
from typing import Mapping

import cheat_switch

_ID16 = re.compile(r"^[0-9A-Fa-f]{16}$")
_ID32 = re.compile(r"^[0-9a-fA-F]{32}$")
_MAX_GROUPS = 32
_ID = re.compile(r"^[a-zA-Z0-9_.-]+$")
_MODULE = re.compile(r"^[a-zA-Z0-9_-]+$")


def _scalar(value, label, low=1, high=255):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"invalid {label}")
    if not low <= value <= high:
        raise ValueError(f"invalid {label}")
    return value


def _variant_value(value):
    if isinstance(value, bool):
        raise ValueError("invalid variant value")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]*)", value):
        number = int(value)
    else:
        raise ValueError("invalid variant value")
    if not 1 <= number <= 255:
        raise ValueError("invalid variant value")
    return number


def _identity(program: Mapping) -> dict:
    if not isinstance(program, Mapping):
        raise ValueError("invalid program identity")
    title = program.get("title_id")
    main = program.get("main_build_id")
    if not isinstance(title, str) or not _ID16.fullmatch(title):
        raise ValueError("invalid program title ID")
    if not isinstance(main, str) or not _ID32.fullmatch(main):
        raise ValueError("invalid program main build ID")
    modules = program.get("modules")
    if not isinstance(modules, (list, tuple)) or not modules:
        raise ValueError("invalid program modules")
    out = []
    names = set()
    for item in modules:
        if (not isinstance(item, Mapping) or not isinstance(item.get("module"), str)
                or not _MODULE.fullmatch(item["module"])):
            raise ValueError("invalid program module")
        name, bid = item["module"], item.get("build_id")
        if name in names or not isinstance(bid, str) or not _ID32.fullmatch(bid):
            raise ValueError("duplicate or invalid program module")
        names.add(name)
        out.append({"module": name, "build_id": bid.lower()})
    if not any(m["module"] == "main" and m["build_id"].lower() == main.lower() for m in out):
        raise ValueError("program main module mismatch")
    return {"title_id": title.upper(), "main_build_id": main.lower(),
            "modules": sorted(out, key=lambda m: m["module"])}


def _words(value, label):
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError(f"invalid {label} words")
    out = []
    # Reuse the emitter's conservative straight-line instruction allow-list.
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    for word in value:
        if not isinstance(word, int) or isinstance(word, bool) or not 0 <= word <= 0xffffffff:
            raise ValueError(f"invalid {label} word")
        if not cheat_switch._portable(md, word):
            raise ValueError(f"non-portable {label} instruction")
        out.append(word)
    return out


def _feature_rows(features, group_ids):
    if not isinstance(features, (list, tuple)):
        raise ValueError("features must be a list")
    rows, ids = {}, set()
    for row in features:
        if (not isinstance(row, Mapping) or not isinstance(row.get("id"), str)
                or not _ID.fullmatch(row["id"])):
            raise ValueError("invalid feature")
        fid = row["id"]
        if fid in ids:
            raise ValueError("duplicate feature ID")
        ids.add(fid)
        choice = row.get("choice")
        if not isinstance(choice, Mapping) or not isinstance(choice.get("group"), str) or choice.get("group") not in group_ids:
            raise ValueError("invalid feature choice")
        value = _scalar(choice.get("value"), "feature choice value")
        requires = row.get("requires", [])
        excludes = row.get("excludes", [])
        if not isinstance(requires, (list, tuple)) or not isinstance(excludes, (list, tuple)):
            raise ValueError("invalid feature dependencies")
        if any(not isinstance(x, str) or not _ID.fullmatch(x) for x in (*requires, *excludes)):
            raise ValueError("invalid feature dependency ID")
        if len(set(requires)) != len(requires) or len(set(excludes)) != len(excludes):
            raise ValueError("duplicate feature dependency")
        if set(requires) & set(excludes):
            raise ValueError("feature dependency both required and excluded")
        rows[fid] = {"id": fid, "choice": {"group": choice["group"], "value": value},
                     "requires": sorted(requires), "excludes": sorted(excludes)}
    for fid, row in rows.items():
        if fid in row["requires"] or fid in row["excludes"] or any(x not in rows for x in row["requires"] + row["excludes"]):
            raise ValueError("unknown or self feature dependency")
    # Dependency cycles are ambiguous for a boolean selection and are refused.
    visiting, visited = set(), set()
    def visit(fid):
        if fid in visiting:
            raise ValueError("cyclic feature dependency")
        if fid in visited: return
        visiting.add(fid)
        for dep in rows[fid]["requires"]: visit(dep)
        visiting.remove(fid); visited.add(fid)
    for fid in rows: visit(fid)
    return rows


def canonical_plan(program: Mapping, groups, features=()):
    """Validate and return canonical plan; no input object is mutated."""
    identity = _identity(program)
    if not isinstance(groups, (list, tuple)):
        raise ValueError("groups must be a list")
    modules = {m["module"]: m["build_id"] for m in identity["modules"]}
    seen_groups, seen_sites, normalized = set(), set(), []
    for group in groups:
        if (not isinstance(group, Mapping) or not isinstance(group.get("id"), str)
                or not _ID.fullmatch(group["id"])):
            raise ValueError("invalid variant group")
        gid, module, bid = group["id"], group.get("module"), group.get("build_id")
        if gid in seen_groups: raise ValueError("duplicate variant group ID")
        if (not isinstance(module, str) or not _MODULE.fullmatch(module)
                or module not in modules or not isinstance(bid, str) or bid.lower() != modules[module]):
            raise ValueError("variant group module identity mismatch")
        default = _scalar(group.get("default", 0), "variant default", 0, 0)
        choices = group.get("choices", [])
        sites = group.get("sites")
        if not isinstance(sites, (list, tuple)) or not sites: raise ValueError("variant group needs sites")
        ns = []
        for site in sites:
            if not isinstance(site, Mapping): raise ValueError("invalid variant site")
            off, original, variants = site.get("offset"), site.get("original"), site.get("variants")
            if not isinstance(off, int) or isinstance(off, bool) or off < 0 or off % 4: raise ValueError("invalid variant site offset")
            site_key = (module, off)
            if site_key in seen_sites: raise ValueError("variant site has multiple owners")
            if not isinstance(original, int) or isinstance(original, bool) or not 0 <= original <= 0xffffffff: raise ValueError("invalid original word")
            ow = _words([original], "original")[0]
            if not isinstance(variants, Mapping): raise ValueError("invalid variant map")
            nv = {}
            for key, words in variants.items():
                value = _variant_value(key)
                if value in nv:
                    raise ValueError("invalid variant value")
                nv[value] = _words(words, "variant")
            if not nv: raise ValueError("variant site has no variants")
            seen_sites.add(site_key); ns.append({"offset": off, "original": ow, "variants": {str(k): nv[k] for k in sorted(nv)}})
        domains = {frozenset(site["variants"]) for site in ns}
        if len(domains) != 1:
            raise ValueError("variant sites have different selector domains")
        domain = next(iter(domains))
        if domain != frozenset(str(i) for i in range(1, len(domain) + 1)):
            raise ValueError("variant selector domain is not dense")
        seen_groups.add(gid)
        if not isinstance(choices, (list, tuple)) or any(not isinstance(x, str) for x in choices):
            raise ValueError("invalid group choices")
        normalized.append({"id": gid, "module": module, "build_id": bid.lower(), "default": default,
                           "sites": sorted(ns, key=lambda s: s["offset"]), "choices": list(choices)})
    counts = {}
    for g in normalized: counts[g["module"]] = counts.get(g["module"], 0) + 1
    if any(n > _MAX_GROUPS for n in counts.values()): raise ValueError("too many variant groups for module")
    rows = _feature_rows(features, seen_groups)
    for g in normalized:
        choices = g["choices"]
        if (not isinstance(choices, (list, tuple)) or
                any(not isinstance(x, str) for x in choices)):
            raise ValueError("invalid group choices")
        choices = sorted(choices)
        if len(choices) != len(set(choices)):
            raise ValueError("invalid group choices")
        if any(not isinstance(x, str) or x not in rows for x in choices):
            raise ValueError("unknown group choice feature")
        expected = {fid for fid, row in rows.items() if row["choice"]["group"] == g["id"]}
        if set(choices) != expected:
            raise ValueError("group choices do not match features")
        g["choices"] = list(choices)
        available = [set(site["variants"]) for site in g["sites"]]
        for fid in choices:
            if str(rows[fid]["choice"]["value"]) not in set.intersection(*available):
                raise ValueError("feature choice value missing at site")
    return {"version": 1, "program": identity, "groups": sorted(normalized, key=lambda x: x["id"]),
            "features": [rows[k] for k in sorted(rows)]}


def plan_digest(plan):
    return cheat_switch.digest(plan)


def resolve(plan: Mapping, requested=()):
    """Resolve feature booleans into group selector values before publication."""
    if (not isinstance(plan, Mapping) or type(plan.get("version")) is not int
            or plan.get("version") != 1 or not all(k in plan for k in ("program", "groups", "features"))):
        raise ValueError("unsupported variant plan")
    checked = canonical_plan(plan["program"], plan["groups"], plan["features"])
    if checked != plan: raise ValueError("non-canonical variant plan")
    rows = {r["id"]: r for r in checked["features"]}
    explicit_off = set()
    if isinstance(requested, Mapping):
        if any(k not in rows or not isinstance(v, bool) for k, v in requested.items()):
            raise ValueError("unknown feature selection")
        explicit_off = {k for k, v in requested.items() if not v}
        active = {k for k, v in requested.items() if v}
    else:
        if not isinstance(requested, (list, tuple)):
            raise ValueError("invalid feature selection")
        if any(not isinstance(k, str) or k not in rows for k in requested):
            raise ValueError("unknown feature selection")
        if len(set(requested)) != len(requested):
            raise ValueError("duplicate feature selection")
        active = set(requested)
    def add(fid):
        if fid in active: return
        active.add(fid)
        for dep in rows[fid]["requires"]: add(dep)
    for fid in list(active):
        for dep in rows[fid]["requires"]: add(dep)
    for fid in active:
        if any(x in active for x in rows[fid]["excludes"]): raise ValueError("mutually exclusive features selected")
        if any(x in explicit_off for x in rows[fid]["requires"]): raise ValueError("required feature explicitly disabled")
    values = {g["id"]: g["default"] for g in plan["groups"]}
    for fid in sorted(active):
        c = rows[fid]["choice"]
        if values[c["group"]] not in (0, c["value"]): raise ValueError("conflicting group choices")
        values[c["group"]] = c["value"]
    return {"plan_sha256": plan_digest(plan), "groups": tuple((g["id"], values[g["id"]]) for g in plan["groups"]),
            "enabled": tuple(sorted(active))}
