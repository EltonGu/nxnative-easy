// The SwiftUI settings panel shown over the running game on the Mac (dm/mac/panel/MacPanel.swift). It is a near-copy of
// the iOS SettingsPanelView look (dm/ios/Sources/SettingsPanel.swift): a dark centered card, a 168 pt left rail of four
// categories with SF Symbols, the launcher's orange for the picked one, rows in a grouped card, a 完成 footer. The
// difference is the rows: on iOS every row is a live control; here a row applies at once only when the running game
// re-reads it (dm_setting_live_mac returns 1 — picture fill, mute, the rumble switch) and otherwise shows "重启生效" and is
// stored as the launcher's saved choice (dm_setting_save_mac) for the next start.
import AppKit
import SwiftUI

private let kAccent = Color(red: 240.0 / 255, green: 110.0 / 255, blue: 50.0 / 255)   // the launcher panel's orange (#F06E32), as on iOS

// The author sign-off shown at the foot of the game's settings panel. Same wording as the launcher's credit line
// (dm/mac/Launcher.swift, dm/ios/Sources/Launcher.swift): "更多优质作品上闲鱼找" then the clickable "咔哒一下" link. A second,
// independent copy here so a build that loses the launcher's line still carries the author. ViewThatFits keeps it on one
// line where the footer is wide enough and folds to two short lines ("更多优质作品 · 咔哒一下" reads as one) on a narrow one.
struct DmCreditLine: View {
    var body: some View {
        // The text and link come from DmCredit.swift (obfuscated + digest-checked), so this copy carries the sign-off
        // without a plain literal the binary could have had edited out; the same source the launcher and iOS panel read.
        let c = dmCreditVerify(log: { fputs($0, stderr) })
        return ViewThatFits(in: .horizontal) {
            HStack(spacing: 0) {
                Text(c.text).foregroundStyle(.secondary)
                Link(c.link, destination: c.url)
            }
            HStack(spacing: 4) {
                Text(dmCreditShortText()).foregroundStyle(.secondary)
                Link(c.link, destination: c.url)
            }
        }
        .font(.footnote)
        .multilineTextAlignment(.center)
    }
}

// One editable row on the Mac panel: either a launcher Setting with a commit-on-change control, or a tap action.
private enum MacPanelRow {
    case setting(Setting)
    case action(title: String, note: String, button: String, run: () -> Void)
}

// The four categories and the rows drawn for each — the same selection the iOS panel makes (SettingsPanel.swift
// categoryRows), filtered against the launcher model so a game without a setting simply shows fewer rows.
private func macCategoryRows(_ cat: PanelCategory, model: LauncherModel) -> [MacPanelRow] {
    func s(_ env: String) -> Setting? { model.settings.first { $0.env == env } }
    var rows: [MacPanelRow] = []
    switch cat {
    case PANEL_CAT_DISPLAY:   // 显示
        if let v = s("DM_PICTURE_FIT") { rows.append(.setting(v)) }   // 画面填充: live (launcher.json section "Game", the same as 静音)
        if let v = s("DM_AUDIO_MUTE") { rows.append(.setting(v)) }    // 静音: live (dm_setting_live_mac → dm_audio_mute_set, read every audio callback)
        for env in ["DM_VIEWPORT_SCALE", "DM_VIEWPORT_X", "DM_VIEWPORT_Y"] {
            if let v = s(env), model.visible(v) { rows.append(.setting(v)) }
        }
        if let v = s("DM_ROTATION") { rows.append(.setting(v)) }
        if let v = s("DM_SHOW_FPS") { rows.append(.setting(v)) }
    case PANEL_CAT_CONTROL:   // 操控
        for env in ["DM_TOUCH_HAPTICS", "DM_MENU_BUTTON", "DM_RUMBLE", "DM_RUMBLE_GAIN", "DM_RUMBLE_MIN", "DM_PAD_PRESS_TO_JOIN",
                    "DM_STICK_DEADZONE_L", "DM_STICK_DEADZONE_R", "DM_SW2", "DM_NETWORK", "DM_MIC", "DM_MIC_GAIN"] {
            if let v = s(env), model.visible(v) { rows.append(.setting(v)) }
        }
    default:
        break   // 贡献 (prewarm) and 金手指 (cheats) are drawn elsewhere / on their own page
    }
    return rows
}

// The panel view. Left rail = the four categories; right = the category's rows. 金手指 shows the same cheats list the
// classic panel did; 贡献 shows the same "managed in the launcher" note (prewarm is not a running-game setting here).
struct MacSettingsPanelView: View {
    @ObservedObject var m: LauncherModel
    let categories: [PanelCategory]
    let onDone: () -> Void
    @State private var cat: PanelCategory = PANEL_CAT_DISPLAY

    var body: some View {
        HStack(spacing: 0) {
            rail.frame(width: 168)
            Divider().overlay(Color(white: 0.22))
            page
        }
        .frame(minWidth: 760, minHeight: 520)
        .background(SettingsBackdrop())
        .preferredColorScheme(.dark)
    }

    private var rail: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("游戏设置").font(.title2.weight(.bold)).padding(.bottom, 14)
            ForEach(categories, id: \.self) { c in
                Button { cat = c } label: {
                    HStack(spacing: 10) {
                        Image(systemName: icon(c)).frame(width: 20)
                        Text(String(cString: panel_category_name(Int32(c.rawValue))))
                        Spacer()
                    }
                    .padding(.horizontal, 12).padding(.vertical, 10)
                    .background(RoundedRectangle(cornerRadius: 8).fill(cat == c ? kAccent.opacity(0.20) : .clear))
                    .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(cat == c ? Color(red: 1, green: 0.77, blue: 0.58) : .clear).allowsHitTesting(false))
                    .foregroundStyle(cat == c ? Color(red: 1, green: 0.77, blue: 0.58) : Color(white: 0.85))
                }.buttonStyle(.plain)
                .accessibilityAddTraits(cat == c ? .isSelected : [])
            }
            Spacer()
        }
        .padding(.horizontal, 14).padding(.top, 20)
    }

    private func icon(_ c: PanelCategory) -> String {
        switch c {
        case PANEL_CAT_DISPLAY: return "display"
        case PANEL_CAT_CONTROL: return "gamecontroller"
        case PANEL_CAT_CONTRIBUTE: return "arrow.up.circle"
        default: return "star"
        }
    }

    private var page: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                Text(String(cString: panel_category_name(Int32(cat.rawValue)))).font(.title3.weight(.semibold))
                Text(heading).font(.footnote).foregroundStyle(.secondary)
                Spacer()
            }
            .padding(.horizontal, 20).padding(.top, 20).padding(.bottom, 12)
            Group {
                if cat == PANEL_CAT_CHEATS {
                    MacCheatsPanelContent()
                } else {
                    ScrollView {
                        VStack(spacing: 0) {
                            if cat == PANEL_CAT_CONTRIBUTE {
                                Text("预热贡献在启动器设置中管理，请在启动器设置中修改")
                                    .font(.footnote).foregroundStyle(.secondary).padding(16)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                            } else {
                                let rows = macCategoryRows(cat, model: m)
                                ForEach(Array(rows.enumerated()), id: \.offset) { i, row in
                                    macRow(row)
                                    if i < rows.count - 1 { Divider().overlay(Color(white: 0.20)).padding(.leading, 16) }
                                }
                            }
                        }
                        .frame(maxWidth: 680, alignment: .leading)
                        .background(SettingsGlassCard())
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 20)
                    }
                }
            }
            VStack(spacing: 0) {
                Divider().overlay(Color(white: 0.20))
                HStack {
                    // Sign-off at the foot of the game's settings panel: one more place the author lives, so a copy
                    // that wipes the launcher's credit line still leaves this one. Kept small and quiet over the game.
                    DmCreditLine()
                    Spacer()
                    Button("完成") { onDone() }
                        .buttonStyle(.borderedProminent).tint(kAccent)
                }
                .frame(maxWidth: 700)
                .padding(.horizontal, 20).padding(.top, 14).padding(.bottom, 16)
            }
            .frame(maxWidth: .infinity)
            .background(Color(red: 0.11, green: 0.12, blue: 0.14))
        }
    }

    private var heading: String {
        switch cat {
        case PANEL_CAT_DISPLAY: return "画面、方向与帧率"
        case PANEL_CAT_CONTROL: return "摇杆、按键与震动"
        case PANEL_CAT_CONTRIBUTE: return "预热贡献"
        default: return "游戏金手指"
        }
    }

    @ViewBuilder private func macRow(_ row: MacPanelRow) -> some View {
        switch row {
        case .setting(let s):
            MacSettingRow(s: s, m: m).padding(.horizontal, 16).padding(.vertical, 8)
        case .action(let title, let note, let button, let run):
            VStack(alignment: .leading, spacing: 8) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(title)
                    if !note.isEmpty { Text(note).font(.footnote).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true) }
                }
                HStack { Spacer(); Button(button) { run() }.buttonStyle(.borderedProminent).tint(kAccent).fixedSize() }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 16).padding(.vertical, 10)
        }
    }
}

// One launcher setting as an editable row. Unlike the shared SettingRow (LauncherRow.swift) which only edits the model's
// values, this commits on every change: apply live where the game takes it (dm_setting_live_mac → 1; live == true), else
// store it as the saved choice and flag "重启生效". A setting fixed by an env file / the launch is shown locked (disabled).
struct MacSettingRow: View {
    let s: Setting
    @ObservedObject var m: LauncherModel
    @State private var restartNote = false   // this row's last change is read only at the next launch

    private var locked: Bool { m.fixed.contains(s.env) }
    private var note: String {
        guard locked else { return s.note }
        return (s.note.isEmpty ? "" : s.note + " · ") + (m.fromLaunch.contains(s.env) ? "启动时固定" : "由 env 文件固定")
    }
    private var value: String { m.values[s.env] ?? s.def }

    // Commit a new value: update the model, try the live apply, and always keep it as the launcher's saved choice for the
    // next start (dm_setting_save_mac no-ops where the app's settings do not list it). restartNote mirrors the live result.
    private func commit(_ v: String) {
        guard !locked else { return }
        m.values[s.env] = v
        let live = dm_setting_live_mac(s.env, v) != 0
        restartNote = !live
        dm_setting_save_mac(s.env, v == s.def ? nil : v)   // back at default → drop the saved choice (as LauncherModel.store does)
    }

    private var rangeValue: Binding<Double> {
        Binding(get: { Double(value) ?? s.max ?? 1 },
                set: { commit(String(format: "%.2f", $0)) })
    }
    private var percentage: String { m.rangeLabel(s, rangeValue.wrappedValue) }

    private var settingLabel: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Text(s.label)
                if restartNote { Text("重启生效").font(.caption2).foregroundStyle(.orange) }
            }
            if !note.isEmpty { Text(note).font(.footnote).foregroundStyle(.secondary) }
        }
    }

    var body: some View {
        Group {
            switch s.kind {
            case "choice":
                HStack(alignment: .firstTextBaseline) {
                    settingLabel
                    Spacer(minLength: 8)
                    Picker("", selection: Binding(get: { value }, set: { commit($0) })) {
                        ForEach(offeredOptions(s, current: value), id: \.[0]) { Text($0[1]).tag($0[0]) }
                    }
                    .labelsHidden().pickerStyle(.menu)
                }
            case "range":
                VStack(alignment: .leading, spacing: 8) {
                    HStack { settingLabel; Spacer(); Text(percentage).monospacedDigit().foregroundStyle(.secondary) }
                    Slider(value: rangeValue, in: (s.min ?? 0)...(s.max ?? 1), step: s.step ?? 0.05)
                        .accessibilityLabel(s.label).accessibilityValue(percentage)
                }
            default:
                Toggle(isOn: Binding(get: { value == s.onValue }, set: { commit($0 ? s.onValue : s.offValue) })) {
                    settingLabel
                }
            }
        }
        .disabled(locked)
    }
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

// The 金手指 page: the same list the classic panel and the iOS panel show (dm_cheat*), as toggles.
private struct MacCheatsPanelContent: View {
    @State private var confirmReset = false
    @State private var resetFailed = false
    @State private var query = ""
    @State private var enabledOnly = false

    private func resetText(_ en: String, _ es: String, _ zh: String) -> String {
        switch ProcessInfo.processInfo.environment["DM_LANG"]?.prefix(while: { $0 != "-" && $0 != "_" }) {
        case "es": return es
        case "zh": return zh
        default: return en
        }
    }

    @State private var tick = 0
    var body: some View {
        let _ = tick
        VStack(spacing: 0) {
            if dm_cheats_found() != 0 {
                let snapshot = cheatItems
                let items = CheatCardModel.filtered(snapshot, query: query, enabledOnly: enabledOnly)
                HStack(spacing: 10) {
                    Text("已开启 \(snapshot.filter(\.enabled).count) / \(snapshot.count)")
                        .font(.footnote).foregroundStyle(.secondary).accessibilityIdentifier("enabledCount")
                    Spacer()
                    Toggle("仅显示已开启", isOn: $enabledOnly).toggleStyle(.switch).tint(kAccent).fixedSize()
                        .padding(.vertical, 8).contentShape(Rectangle())
                        .accessibilityIdentifier("enabledFilter")
                }.padding(.horizontal, 16).padding(.vertical, 8)
                HStack {
                    TextField("搜索名称或选项", text: $query)
                        .textFieldStyle(.roundedBorder).padding(.vertical, 8).contentShape(Rectangle())
                        .accessibilityLabel("Search cheats and choices")
                        .accessibilityIdentifier("cheatSearch")
                    Button { dm_cheats_master_set(dm_cheats_master() == 0 ? 1 : 0); tick &+= 1 } label: {
                        Label(dm_cheats_master() == 0 ? "启用" : "暂停", systemImage: dm_cheats_master() == 0 ? "play.fill" : "pause.fill")
                            .frame(minWidth: 44, minHeight: 20).contentShape(Rectangle())
                    }.buttonStyle(.bordered)
                        .accessibilityIdentifier("cheatMaster")
                        .accessibilityValue(dm_cheats_master() == 0
                            ? resetText("Paused", "En pausa", "已暂停")
                            : resetText("Running", "En ejecución", "运行中"))
                }.padding(.horizontal, 16).padding(.vertical, 2)
                if dm_cheats_safe() != 0 {
                    HStack {
                        Text("安全模式：上次未正常退出，全部金手指已关闭").font(.footnote).foregroundStyle(.secondary)
                        Spacer()
                        Button { dm_cheats_safe_restore(); tick &+= 1 } label: {
                            Text("恢复").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                        }.buttonStyle(.bordered)
                    }.padding(.horizontal, 16).padding(.vertical, 8)
                }
                ScrollView {
                    if items.isEmpty {
                        Text("没有符合条件的金手指").foregroundStyle(.secondary).frame(maxWidth: .infinity).padding(24)
                    } else {
                        CheatCardGrid(items: items, onToggle: { id in
                            dm_cheat_toggle(id); tick &+= 1
                        }, onChoice: { id, value in
                            _ = dm_cheat_choice_set(id, value); tick &+= 1
                        })
                        .frame(maxWidth: 680).frame(maxWidth: .infinity, alignment: .leading)
                        .padding(12)
                    }
                }
                .background(Color.clear)
                HStack {
                    Button { confirmReset = true } label: {
                        Text(resetText("Reset All Cheats…", "Restablecer todos los trucos…", "重置"))
                            .frame(minWidth: 44, minHeight: 20).contentShape(Rectangle())
                    }
                    Spacer()
                    Button { dm_cheats_reload(); tick &+= 1 } label: {
                        Text("刷新").frame(minWidth: 44, minHeight: 20).contentShape(Rectangle())
                    }
                }.buttonStyle(.bordered).padding(.horizontal, 16).padding(.vertical, 6)
            } else {
                Text("此游戏没有金手指").foregroundStyle(.secondary).padding(20)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            }
        }
        .alert(resetText("Reset All Cheats?", "¿Restablecer todos los trucos?", "重置全部金手指？"), isPresented: $confirmReset) {
            Button(resetText("Cancel", "Cancelar", "取消"), role: .cancel) {}
            Button(resetText("Reset", "Restablecer", "重置"), role: .destructive) {
                resetFailed = dm_cheats_reset_all() != 1
                NotificationCenter.default.post(name: Notification.Name("DmCheatChoicesChanged"), object: nil)
            }
        } message: {
            Text(resetText("Turn off cheats for this game and restore default choices. This won’t undo changes to your game progress.",
                           "Se desactivarán los trucos de este juego y se restablecerán las opciones predeterminadas. No se desharán los cambios en tu progreso.",
                           "关闭此游戏的金手指并恢复默认选项。不会撤销游戏进度的更改。"))
        }
        .alert(resetText("Couldn’t save the cheat reset.", "No se pudo guardar el restablecimiento de los trucos.", "无法保存金手指重置结果。"),
               isPresented: $resetFailed) {
            Button(resetText("OK", "Aceptar", "好"), role: .cancel) {}
        }
        .onReceive(NotificationCenter.default.publisher(for: Notification.Name("DmCheatChoicesChanged"))) { _ in
            tick &+= 1
        }
    }

    private var cheatItems: [CheatCardItem] {
        (0..<Int(dm_cheats_ncheats())).compactMap { raw in
            let id = Int32(raw)
            guard dm_cheat_kind_at(id) == 0 else { return nil }
            let choices = CheatChoices(id)
            let sectionText = String(cString: dm_cheat_section_at(id))
            let section = sectionText.isEmpty ? nil : sectionText
            return CheatCardItem(id: id, title: String(cString: dm_cheat_name_at(id)), section: section,
                                 choices: choices?.labels ?? [], selected: choices?.selected ?? 0,
                                 enabled: dm_cheat_on_at(id) != 0)
        }
    }

}
