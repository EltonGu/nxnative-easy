"""Simplified Chinese labels for Violet 4.0.0 cheat feature groups.

This module localizes display labels only. Feature IDs, choice IDs, values,
site recipes, and all other metadata remain unchanged.
"""

_GROUP_LABELS = {
    'candy-exp': '\u7cd6\u679c\u7ecf\u9a8c\u500d\u7387',
    'nature': '\u906d\u9047\u6027\u683c',
    'six-ivs': '\u906d\u9047\uff1a6 \u9879\u4e2a\u4f53\u503c\u5168\u6ee1',
    'destiny-knot': '\u7ea2\u7ebf\u9057\u4f20 6 \u9879\u4e2a\u4f53\u503c',
    'improved-camera': '\u6539\u826f\u955c\u5934',
    'disable-exp-share': '\u5173\u95ed\u7ecf\u9a8c\u5206\u4eab',
    'fast-capture': '100% \u5feb\u901f\u6355\u6349',
    'egg-rolls': '\u5b75\u86cb\u5f02\u8272\u5224\u5b9a',
    'encounter-shiny': '\u906d\u9047\u5f02\u8272\u6a21\u5f0f',
    'ignore-evolution': '\u8fdb\u5316\u6761\u4ef6',
    'iv-judge': '\u89e3\u9501\u4e2a\u4f53\u503c\u8bc4\u5b9a',
    'encounter': '\u906d\u9047\u4fee\u6539',
    'ability': '\u968f\u673a\u906d\u9047\u7279\u6027',
    'battle-damage': '\u6218\u6597\u4f24\u5bb3',
    'battle-pp': '\u6218\u6597 PP',
    'items': '\u7269\u54c1\u4f7f\u7528',
    'timing': '\u753b\u9762\u5e27\u7387\u4e0e\u69fd\u4f4d 1 \u95f4\u9694',
}

_NATURES = {
    'hardy': '\u52e4\u594b\uff08\u65e0\u4fee\u6b63\uff09',
    'lonely': '\u6015\u5bc2\u5bde\uff08\u653b\u51fb\u2191\u3001\u9632\u5fa1\u2193\uff09',
    'brave': '\u52c7\u6562\uff08\u653b\u51fb\u2191\u3001\u901f\u5ea6\u2193\uff09',
    'adamant': '\u56fa\u6267\uff08\u653b\u51fb\u2191\u3001\u7279\u653b\u2193\uff09',
    'naughty': '\u987d\u76ae\uff08\u653b\u51fb\u2191\u3001\u7279\u9632\u2193\uff09',
    'bold': '\u5927\u80c6\uff08\u9632\u5fa1\u2191\u3001\u653b\u51fb\u2193\uff09',
    'docile': '\u5766\u7387\uff08\u65e0\u4fee\u6b63\uff09',
    'relaxed': '\u60a0\u95f2\uff08\u9632\u5fa1\u2191\u3001\u901f\u5ea6\u2193\uff09',
    'impish': '\u6dd8\u6c14\uff08\u9632\u5fa1\u2191\u3001\u7279\u653b\u2193\uff09',
    'lax': '\u4e50\u5929\uff08\u9632\u5fa1\u2191\u3001\u7279\u9632\u2193\uff09',
    'timid': '\u80c6\u5c0f\uff08\u901f\u5ea6\u2191\u3001\u653b\u51fb\u2193\uff09',
    'hasty': '\u6025\u8e81\uff08\u901f\u5ea6\u2191\u3001\u9632\u5fa1\u2193\uff09',
    'serious': '\u8ba4\u771f\uff08\u65e0\u4fee\u6b63\uff09',
    'jolly': '\u723d\u6717\uff08\u901f\u5ea6\u2191\u3001\u7279\u653b\u2193\uff09',
    'naive': '\u5929\u771f\uff08\u901f\u5ea6\u2191\u3001\u7279\u9632\u2193\uff09',
    'modest': '\u5185\u655b\uff08\u7279\u653b\u2191\u3001\u653b\u51fb\u2193\uff09',
    'mild': '\u6162\u541e\u541e\uff08\u7279\u653b\u2191\u3001\u9632\u5fa1\u2193\uff09',
    'quiet': '\u51b7\u9759\uff08\u7279\u653b\u2191\u3001\u901f\u5ea6\u2193\uff09',
    'bashful': '\u5bb3\u7f9e\uff08\u65e0\u4fee\u6b63\uff09',
    'rash': '\u9a6c\u864e\uff08\u7279\u653b\u2191\u3001\u7279\u9632\u2193\uff09',
    'calm': '\u6e29\u548c\uff08\u7279\u9632\u2191\u3001\u653b\u51fb\u2193\uff09',
    'gentle': '\u6e29\u987a\uff08\u7279\u9632\u2191\u3001\u9632\u5fa1\u2193\uff09',
    'sassy': '\u81ea\u5927\uff08\u7279\u9632\u2191\u3001\u901f\u5ea6\u2193\uff09',
    'careful': '\u614e\u91cd\uff08\u7279\u9632\u2191\u3001\u7279\u653b\u2193\uff09',
    'quirky': '\u6d6e\u8e81\uff08\u65e0\u4fee\u6b63\uff09',
}

_CHOICE_LABELS = {
    '2x': '2 \u500d', '4x': '4 \u500d', '8x': '8 \u500d',
    '16x': '16 \u500d', '32x': '32 \u500d',
    'hardy': _NATURES['hardy'], 'lonely': _NATURES['lonely'],
    'brave': _NATURES['brave'], 'adamant': _NATURES['adamant'],
    'naughty': _NATURES['naughty'], 'bold': _NATURES['bold'],
    'docile': _NATURES['docile'], 'relaxed': _NATURES['relaxed'],
    'impish': _NATURES['impish'], 'lax': _NATURES['lax'],
    'timid': _NATURES['timid'], 'hasty': _NATURES['hasty'],
    'serious': _NATURES['serious'], 'jolly': _NATURES['jolly'],
    'naive': _NATURES['naive'], 'modest': _NATURES['modest'],
    'mild': _NATURES['mild'], 'quiet': _NATURES['quiet'],
    'bashful': _NATURES['bashful'], 'rash': _NATURES['rash'],
    'calm': _NATURES['calm'], 'gentle': _NATURES['gentle'],
    'sassy': _NATURES['sassy'], 'careful': _NATURES['careful'],
    'quirky': _NATURES['quirky'],
    'perfect': '6 \u9879\u4e2a\u4f53\u503c\u5168\u6ee1',
    'disabled': '\u5173\u95ed\u7ecf\u9a8c\u5206\u4eab',
    'fast': '100% \u5feb\u901f\u6355\u6349',
    '64k-shiny': '64K \u6b21\u5f02\u8272\u5224\u5b9a',
    '64k-masuda': '64K \u6b21\u56fd\u9645\u5b75\u5316\u5f02\u8272\u5224\u5b9a',
    'force': '\u5f3a\u5236\u5f02\u8272', 'ignore': '\u65e0\u89c6\u8fdb\u5316\u6761\u4ef6',
    'second-split': '\u5f3a\u5236\u7b2c\u4e8c\u5206\u652f\u8fdb\u5316',
    'unlock': '\u89e3\u9501\u4e2a\u4f53\u503c\u8bc4\u5b9a',
    'first': '\u7279\u6027 1', 'second': '\u7279\u6027 2', 'hidden': '\u9690\u85cf\u7279\u6027',
    'hp': '\u65e0\u9650\u751f\u547d', 'ohk': '\u4e00\u51fb\u5fc5\u6740',
    'both': '\u65e0\u9650\u751f\u547d + \u4e00\u51fb\u5fc5\u6740',
    'pp': '\u65e0\u9650 PP', 'enemy': '\u654c\u65b9\u65e0\u6cd5\u884c\u52a8',
    'enemy-first': '\u65e0\u9650 PP + \u654c\u65b9\u65e0\u6cd5\u884c\u52a8\uff08\u654c\u65b9\u4f18\u5148\uff09',
    'keep': '\u4e0d\u51cf\u5c11', '990': '\u4f7f\u7528\u65f6\u53d8\u4e3a 990',
    'fps': '60 \u5e27/\u79d2\uff1a\u4ec5\u753b\u9762\u5e27\u7387',
    'emu': '60 \u5e27/\u79d2\uff08\u6a21\u62df\u5668\uff09\uff1a\u753b\u9762\u5e27\u7387 + \u69fd\u4f4d 1 \u95f4\u9694 16.67 \u6beb\u79d2',
    'speed-33': '\u901f\u5ea6\uff1a\u69fd\u4f4d 1 \u95f4\u9694 33.33 \u6beb\u79d2\uff08\u9ed8\u8ba4\uff09',
    'speed-50': '\u901f\u5ea6\uff1a\u69fd\u4f4d 1 \u95f4\u9694 50 \u6beb\u79d2',
    'speed-67': '\u901f\u5ea6\uff1a\u69fd\u4f4d 1 \u95f4\u9694 66.67 \u6beb\u79d2',
    'speed-100': '\u901f\u5ea6\uff1a\u69fd\u4f4d 1 \u95f4\u9694 100 \u6beb\u79d2',
}

_PREFIX_LABELS = {
    'full-keep': '\u5168\u90e8\u4fee\u6539\uff1a\u4fdd\u7559\u5b9d\u53ef\u68a6/\u5f62\u6001',
    'full-ditto': '\u5168\u90e8\u4fee\u6539\uff1a\u767e\u53d8\u602a\uff0c\u5f62\u6001 0',
    'full-form0': '\u5168\u90e8\u4fee\u6539\uff1a\u4fdd\u7559\u5b9d\u53ef\u68a6\uff0c\u5f62\u6001 0',
    'limited': '\u4ec5\u4fee\u6539\u643a\u5e26\u7269\u54c1/\u7b49\u7ea7',
}


def _choice_label(choice):
    choice_id = choice.get('id', '')
    if choice_id in _CHOICE_LABELS:
        return _CHOICE_LABELS[choice_id]
    parts = choice_id.split('-')
    prefix = '-'.join(parts[:2])
    if len(parts) == 3 and parts[0] == 'limited':
        item = {'keep': '\u4fdd\u7559\u643a\u5e26\u7269\u54c1', 'master': '\u5927\u5e08\u7403',
                'pecha': '\u5e7b\u4e4b\u6843\u6843\u679c'}[parts[1]]
        level = {'keep': '\u4fdd\u7559\u7b49\u7ea7', '100': '\u7b49\u7ea7 100'}[parts[2]]
        return f'{_PREFIX_LABELS["limited"]}\uff1b{item}\uff1b{level}'
    if len(parts) == 4 and prefix in _PREFIX_LABELS:
        item = {'keep': '\u4fdd\u7559\u643a\u5e26\u7269\u54c1', 'master': '\u5927\u5e08\u7403',
                'pecha': '\u5e7b\u4e4b\u6843\u6843\u679c'}[parts[2]]
        level = {'keep': '\u4fdd\u7559\u7b49\u7ea7', '100': '\u7b49\u7ea7 100'}[parts[3]]
        return f'{_PREFIX_LABELS[prefix]}\uff1b{item}\uff1b{level}'
    return choice.get('label')


def localize(group):
    """Return *group* with Chinese display labels and all other fields intact."""
    key, label, sites = group[:3]
    if len(group) == 3:
        return (key, _GROUP_LABELS.get(key, label), sites)
    meta = group[3]
    localized_meta = dict(meta)
    if 'choices' in meta:
        localized_meta['choices'] = [
            dict(choice, label=_choice_label(choice)) for choice in meta['choices']
        ]
    return (key, _GROUP_LABELS.get(key, label), sites, localized_meta)
