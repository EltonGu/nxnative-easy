"""Source-linked coverage inventory for Violet 4.0.0 cheats.

This is a tracking input only; it never authorizes packaging or retention.
"""

SOURCE_DIGEST = "aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6"
SOURCE_LABELS = (
    "Restore code",
    "? 1. Inf. HP", "? 2 Inf. PP ★", "? 3. Enemy Cannot Act", "? 4. OHK",
    "Disable Exp Share v3.0.1", "2x candy EXP (v3.0.1)", "4x candy EXP (v3.0.1)",
    "8x candy EXP (v3.0.1)", "16x candy EXP (v3.0.1)", "32x candy EXP (v3.0.1)",
    "100% Fast capture on(v3.0.1)", "Encounter Mod On (v3.0.1)",
    "Encounter Mod Level/item only", "Default Encounter", "Encounter Ditto",
    "Encounter Default Form", "Encounter Master Ball", "Encounter Mythical Pecha Berry",
    "Default Item/Level", "Encounter Level 100", "Force Shiny On (v3.0.1)",
    "4x Shiny Chance", "Ability 1", "Ability 2", "Ability Hidden", "6IV On",
    "(None) Hardy (3.0.1)", "(+Atk, -Def) Lonely (3.0.1)",
    "(+Atk, -Spd) Brave (3.0.1)", "(+Atk, -SAtk) Adamant (3.0.1)",
    "(+Atk, -SDef) Naughty (3.0.1)", "(+Def, -Atk) Bold (3.0.1)",
    "(None) Docile (3.0.1)", "(+Def, -Spd) Relaxed (3.0.1)",
    "(+Def, -SAtk) Impish (3.0.1)", "(+Def, -SDef) Lax (3.0.1)",
    "(+Spd, -Atk) Timid (3.0.1)", "(+Spd, -Def) Hasty (3.0.1)",
    "(None) Serious (3.0.1)", "(+Spd, -SAtk) Jolly (3.0.1)",
    "(+Spd, -SDef) Naive (3.0.1)", "(+SAtk, -Atk) Modest (3.0.1)",
    "(+SAtk, -Def) Mild (3.0.1)", "(+SAtk, -Spd) Quiet (3.0.1)",
    "(None) Bashful (3.0.1)", "(+SAtk, -SDef) Rash (3.0.1)",
    "(+SDef, -Atk) Calm (3.0.1)", "(+SDef, -Def) Gentle (3.0.1)",
    "(+SDef, -Spd) Sassy (3.0.1)", "(+SDef, -SAtk) Careful (3.0.1)",
    "(None) Quirky (3.0.1)", "Ignore Evolve Condition (on) (v3.0.1)",
    "2nd split Ignore Evolve Condition  (on) (v3.0.1)", "Destiny Knot inherits 6 IVs",
    "Egg 16x Shiny Chance", "Egg 64K Shiny Rolls", "Egg 64K Masuda Rolls",
    "Items No decrease v3.0.1", "Items 990 When Use", "Enable IV Judge (on) (v3.0.1)",
    "60FPS v3.0.1", "60FPS EMU v3.0.1", "Improved-Camera v3.0.1",
    "Game Speed (L3+↑/↓ Speed Up/Down",
)


_SOURCE_CLASSIFICATIONS = {
    1: ("reset", "global_restore"),
    2: ("battle", "toggle"), 3: ("battle", "toggle"),
    4: ("battle", "toggle"), 5: ("battle", "toggle"),
    6: ("experience_share", "toggle"),
    7: ("candy_multiplier", "exclusive_choice"),
    8: ("candy_multiplier", "exclusive_choice"),
    9: ("candy_multiplier", "exclusive_choice"),
    10: ("candy_multiplier", "exclusive_choice"),
    11: ("candy_multiplier", "exclusive_choice"),
    12: ("capture", "toggle"),
    13: ("encounter", "toggle_or_parameter"),
    14: ("encounter", "toggle_or_parameter"),
    15: ("encounter", "toggle_or_parameter"),
    16: ("encounter", "toggle_or_parameter"),
    17: ("encounter", "toggle_or_parameter"),
    18: ("encounter", "toggle_or_parameter"),
    19: ("encounter", "toggle_or_parameter"),
    20: ("encounter", "toggle_or_parameter"),
    21: ("encounter", "toggle_or_parameter"),
    22: ("shiny", "toggle"), 23: ("shiny", "choice"),
    24: ("encounter_ability", "exclusive_choice"),
    25: ("encounter_ability", "exclusive_choice"),
    26: ("encounter_ability", "exclusive_choice"),
    27: ("iv", "toggle"),
    **{ordinal: ("nature", "exclusive_choice") for ordinal in range(28, 53)},
    53: ("evolution", "toggle"), 54: ("evolution", "toggle"),
    55: ("iv_inheritance", "toggle"),
    56: ("egg", "choice"), 57: ("egg", "choice"), 58: ("egg", "choice"),
    59: ("items", "toggle"), 60: ("items", "choice"),
    61: ("iv_judge", "toggle"), 62: ("fps", "toggle"),
    63: ("fps", "toggle"), 64: ("camera", "toggle"),
    65: ("game_speed", "button_control"),
}


def _classify(ordinal, label):
    try:
        return _SOURCE_CLASSIFICATIONS[ordinal]
    except KeyError as exc:
        raise ValueError(f"Unclassified source ordinal {ordinal}: {label}") from exc


def coverage_rows() -> list[dict]:
    """Return the 65 source records in ordinal order, all initially unimplemented."""
    rows = []
    for ordinal, label in enumerate(SOURCE_LABELS, start=1):
        family, role = _classify(ordinal, label)
        exclusive_group = {
            "nature": "nature_choice",
            "candy_multiplier": "candy_multiplier_choice",
            "encounter_ability": "encounter_ability_choice",
        }.get(family)
        rows.append({
            "ordinal": ordinal,
            "source_label": label,
            "source_digest": SOURCE_DIGEST,
            "family": family,
            "role": role,
            "dependencies": [],
            "dependencies_status": "unreviewed",
            "mutual_exclusion_group": exclusive_group,
            "implementation_status": "unimplemented",
        })
    return rows
