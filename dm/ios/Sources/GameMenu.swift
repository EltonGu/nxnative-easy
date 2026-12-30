// The in-game menu, opened by the gamepad's menu button (DmGamepad.m): the controller layout, then the settings-screen settings the running game takes at once
// (front_ios.m dm_setting_live), grouped as on the settings screen but without its headings, one row each, so the menu stays short over the game (its text size is fixed: front_ios.m
// startGame). A pick is saved as Play saves it (LauncherModel.choose), so the settings screen shows it at the next start; a setting an env file fixes is shown, not changed. Settings
// that need the next start (language, pipelines, the frame rate and so on), and ranges without live support, stay on the settings screen, which the menu's title points to.
import UIKit

var gameMenuModel: LauncherModel?   // the settings screen's model (Launcher.swift); nil in an app without one: the menu has the layout only

// Front ends supply DM_GAME_MENU_TEXT in this order. Keep each position stable for older front ends.
enum GameMenuText: Int, CaseIterable {
    case moreSettings, controllerLayout, tap, fixedSetting, screenshot, cheats, cheatsOn, cheatsReload, quitGame, cheatsReset

    var english: String {
        switch self {
        case .moreSettings: return "更多设置见启动界面"
        case .controllerLayout: return "手柄布局"
        case .tap: return "触控"
        case .fixedSetting: return "由 env.txt 固定"
        case .screenshot: return "截图"
        case .cheats: return "金手指"
        case .cheatsOn: return "全部金手指"
        case .cheatsReload: return "重载"
        case .cheatsReset: return "全部恢复默认"
        case .quitGame: return "退出游戏"
        }
    }

    static func line(_ label: GameMenuText, in payload: String?) -> String {
        let lines = (payload ?? "").replacingOccurrences(of: "\\n", with: "\n").components(separatedBy: "\n")
        guard label.rawValue < lines.count else { return label.english }
        let text = lines[label.rawValue].trimmingCharacters(in: .whitespacesAndNewlines)
        return text.isEmpty ? label.english : text
    }

    var text: String { Self.line(self, in: getenv("DM_GAME_MENU_TEXT").flatMap { String(validatingCString: $0) }) }
}

@_cdecl("dm_game_menu")
public func dmGameMenu() -> UnsafeMutableRawPointer {
    let title = gameMenuModel != nil ? GameMenuText.moreSettings.text : ""
    let menu = UIMenu(title: title, children: [UIDeferredMenuElement.uncached { done in done(gameMenuItems()) }])   // built each time it opens, so it shows the current choices
    return Unmanaged.passRetained(menu).toOpaque()
}

private func gameMenuItems() -> [UIMenuElement] {
    let names = ["2D", "3D", GameMenuText.tap.text]
    let layouts = (0..<3).filter { dm_pad_layout_offered(Int32($0)) }.map { l in
        UIAction(title: names[l], state: dm_pad_layout() == l ? .on : .off) { _ in dm_pad_layout_set(Int32(l)) }
    }
    let layout = UIMenu(title: GameMenuText.controllerLayout.text, options: .singleSelection, children: layouts)   // a choice's value shows in its submenu: a subtitle would make each row two lines
    var items: [UIMenuElement] = []
    var placed = false
    if let m = gameMenuModel {
        for section in m.sections {
            var rows: [UIMenuElement] = section == "Controls" ? [layout] : []
            if section == "Controls" { placed = true }
            for s in m.rows(in: section) where dm_setting_live(s.env, nil) {
                if s.kind == "choice" || s.kind == "toggle" {
                    rows.append(gameMenuRow(m, s))
                } else if let range = gameMenuRange(m, s) {
                    rows.append(range)
                }
            }
            if !rows.isEmpty { items.append(UIMenu(options: .displayInline, children: rows)) }
        }
    }
    if !placed { items.insert(UIMenu(options: .displayInline, children: [layout]), at: 0) }
    if PrewarmUpload.available {
        let upload = UIAction(title: PrewarmUpload.label, state: PrewarmUpload.enabled ? .on : .off) { _ in
            PrewarmUpload.setEnabled(!PrewarmUpload.enabled)
        }
        upload.subtitle = PrewarmUpload.detail
        items.append(UIMenu(options: .displayInline, children: [upload]))
    }
    // First, above everything: the settings panel (SettingsPanel.swift), the same four-category panel the Mac shows. It replaces the flat list of
    // settings the menu used to carry; the menu now keeps the few mid-game actions (screenshot, cheats) beside it.
    if gameMenuModel != nil {
        let open = UIAction(title: "游戏设置", image: UIImage(systemName: "gearshape")) { _ in
            DispatchQueue.main.async { dm_gamepad_present_settings() }
        }
        items.insert(UIMenu(options: .displayInline, children: [open]), at: 0)
    }
    // First, above the layout and the settings: it is the one mid-game action a player reaches for often
    let shot = UIAction(title: GameMenuText.screenshot.text, image: UIImage(systemName: "camera")) { _ in front_screenshot_take() }
    items.insert(UIMenu(options: .displayInline, children: [shot]), at: 0)
    if dm_cheats_found() != 0 {
        items.append(UIMenu(title: GameMenuText.cheats.text, children: cheatRows()))
    }
    // Last, in its own section: lets games holding Horizon's exit lock flush buffered saves on ExitRequest before exiting
    let quit = UIAction(title: GameMenuText.quitGame.text, image: UIImage(systemName: "rectangle.portrait.and.arrow.right"), attributes: .destructive) { _ in front_ios_quit() }
    items.append(UIMenu(options: .displayInline, children: [quit]))
    return items
}

// Own every label before presenting a menu; no runtime buffer escapes a read.
struct CheatChoices {
    let selected: Int32
    let labels: [String]

    init?(_ row: Int32) {
        let count = dm_cheat_choice_count_at(row)
        guard count > 1 else { return nil }
        selected = dm_cheat_choice_selected_at(row)
        guard (1...count).contains(selected) else { return nil }
        var names: [String] = []
        var buffer = [CChar](repeating: 0, count: 1024)
        for value in 1...count {
            let capacity = buffer.count
            guard dm_cheat_choice_label_at(row, value, &buffer, capacity) == 1 else { return nil }
            names.append(String(cString: buffer))
        }
        labels = names
    }
}

// The 金手指 submenu: one row per cheat, a check (state = .on/.off) the tap toggles. The menu is rebuilt each open, so the
// state read here is current. A game whose cheats the engine refused (kind 2: an ASM or write-code cheat iOS cannot run)
// shows disabled with its reason, never tappable; a section/label row (kind 3) is a non-tappable header. The top row is the
// master switch, then Reload (re-reads the folder so a hand-edited .values or .txt needs no relaunch).
private func cheatRows() -> [UIMenuElement] {
    var rows: [UIMenuElement] = []
    let master = UIAction(title: GameMenuText.cheatsOn.text, state: dm_cheats_master() != 0 ? .on : .off) { _ in
        dm_cheats_master_set(dm_cheats_master() != 0 ? 0 : 1)
    }
    rows.append(UIMenu(options: .displayInline, children: [master]))
    let n = Int(dm_cheats_ncheats())
    for i in 0..<n {
        let kind = Int(dm_cheat_kind_at(Int32(i)))
        let name = String(cString: dm_cheat_name_at(Int32(i)))
        if kind == 3 {   // label / section header
            rows.append(UIAction(title: name, attributes: .disabled) { _ in })
            continue
        }
        if kind == 2 {   // refused by the engine (ASM on iOS): disabled, with its reason
            let why = String(cString: dm_cheat_why_at(Int32(i)))
            rows.append(UIAction(title: name + why, attributes: .disabled) { _ in })
            continue
        }
        if kind == 1 {   // master (always on, no toggle)
            rows.append(UIAction(title: name, attributes: .disabled, state: .on) { _ in })
            continue
        }
        let on = dm_cheat_on_at(Int32(i)) != 0
        rows.append(UIAction(title: name, state: on ? .on : .off) { _ in dm_cheat_toggle(Int32(i)) })
        if let choices = CheatChoices(Int32(i)) {
            let options = choices.labels.enumerated().map { index, label in
                let value = Int32(index + 1)
                return UIAction(title: label, state: value == choices.selected ? .on : .off) { _ in
                    _ = dm_cheat_choice_set(Int32(i), value)
                }
            }
            rows.append(UIMenu(title: name + " · " + choices.labels[Int(choices.selected) - 1], children: options))
        }
    }
    let reload = UIAction(title: GameMenuText.cheatsReload.text) { _ in dm_cheats_reload() }
    let reset = UIAction(title: GameMenuText.cheatsReset.text, attributes: .destructive) { _ in
        let alert = UIAlertController(title: GameMenuText.cheatsReset.text, message: "将清除所有金手指的开关和选项；全部金手指暂停状态与安全模式保持不变。", preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "取消", style: .cancel))
        alert.addAction(UIAlertAction(title: "恢复", style: .destructive) { _ in _ = dm_cheats_reset_all() })
        if let root = UIApplication.shared.connectedScenes.compactMap({ ($0 as? UIWindowScene)?.keyWindow?.rootViewController }).first { root.present(alert, animated: true) }
    }
    rows.append(UIMenu(options: .displayInline, children: [reload, reset]))
    return rows
}

private func gameMenuRow(_ m: LauncherModel, _ s: Setting) -> UIMenuElement {
    let now = m.values[s.env] ?? s.def, fixed = m.fixed.contains(s.env)
    let attributes: UIMenuElement.Attributes = fixed ? .disabled : []
    func pick(_ v: String) { m.choose(s, v); _ = dm_setting_live(s.env, v) }
    if s.kind == "toggle" {
        let a = UIAction(title: s.label, attributes: attributes, state: now == s.onValue ? .on : .off) { _ in pick(now == s.onValue ? s.offValue : s.onValue) }
        if fixed { a.subtitle = GameMenuText.fixedSetting.text }
        return a
    }
    let options = offeredOptions(s, current: now)
    let current = options.first { $0[0] == now }?[1] ?? now
    let actions = options.map { o in UIAction(title: o[1], attributes: attributes, state: o[0] == now ? .on : .off) { _ in pick(o[0]) } }
    return UIMenu(title: s.label, subtitle: fixed ? "\(current) · \(GameMenuText.fixedSetting.text)" : nil, options: .singleSelection, children: actions)
}

private func gameMenuRange(_ m: LauncherModel, _ s: Setting) -> UIMenuElement? {
    guard let spec = s.rangeSpec else { return nil }
    let now = m.values[s.env] ?? s.def
    if m.fixed.contains(s.env) {
        let label = s.validRangeValue(now).map { m.rangeLabel(s, $0) } ?? now
        let action = UIAction(title: s.label, attributes: .disabled) { _ in }
        action.subtitle = "\(label) · \(GameMenuText.fixedSetting.text)"
        return action
    }
    let span = (spec.bounds.upperBound - spec.bounds.lowerBound) / spec.step
    guard span.isFinite, let steps = Int(exactly: span.rounded()), (1...100).contains(steps) else { return nil }
    let actions = (0...steps).map { i in
        let raw = min(spec.bounds.upperBound, spec.bounds.lowerBound + Double(i) * spec.step)
        let n = abs(raw) < 1e-9 ? 0.0 : raw
        let value = String(format: "%.2f", locale: Locale(identifier: "en_US_POSIX"), n)
        let selected = abs((Double(now) ?? .nan) - n) < 1e-6
        return UIAction(title: m.rangeLabel(s, n), state: selected ? .on : .off) { _ in
            m.choose(s, value)
            _ = dm_setting_live(s.env, value)
        }
    }
    return UIMenu(title: s.label, options: .singleSelection, children: actions)
}
