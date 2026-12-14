// The SwiftUI settings panel shown over the running game on the Mac (dm/mac/panel/MacPanel.swift). It is a near-copy of
// the iOS SettingsPanelView look (dm/ios/Sources/SettingsPanel.swift): a dark centered card, a 168 pt left rail of four
// categories with SF Symbols, the launcher's orange for the picked one, rows in a grouped card, a 完成 footer. The
// difference is the rows: on iOS every row is a live control; here a row applies at once only when the running game
// re-reads it (dm_setting_live_mac returns 1 — picture fill, mute, the rumble switch) and otherwise shows "重启生效" and is
// stored as the launcher's saved choice (dm_setting_save_mac) for the next start.
import AppKit
import SwiftUI

private let kAccent = Color(red: 0.94, green: 0.43, blue: 0.20)   // the launcher panel's orange (#F06E32), as on iOS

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
        if let v = s("DM_SCREEN_ASPECT") { rows.append(.setting(v)) }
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
            ScrollView {
                VStack(spacing: 0) {
                    switch cat {
                    case PANEL_CAT_CHEATS:
                        MacCheatsPanelContent()
                    case PANEL_CAT_CONTRIBUTE:
                        Text("预热贡献在启动器设置中管理，请在启动器设置中修改")
                            .font(.footnote).foregroundStyle(.secondary).padding(16)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    default:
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

// The 金手指 page: the same list the classic panel and the iOS panel show (dm_cheat*), as toggles.
private struct MacCheatsPanelContent: View {
    @State private var tick = 0
    var body: some View {
        VStack(spacing: 0) {
            if dm_cheats_found() != 0 {
                let n = Int(dm_cheats_ncheats())
                cheatToggleRow(name: "全部金手指", on: dm_cheats_master() != 0, disabled: false) {
                    dm_cheats_master_set(dm_cheats_master() != 0 ? 0 : 1); tick &+= 1
                }
                Divider().overlay(Color(white: 0.20)).padding(.leading, 16)
                if dm_cheats_safe() != 0 {
                    HStack {
                        Text("安全模式：上次未正常退出，全部金手指已关闭").font(.footnote).foregroundStyle(.secondary)
                        Spacer()
                        Button("恢复") { dm_cheats_safe_restore(); tick &+= 1 }.buttonStyle(.bordered)
                    }.padding(.horizontal, 16).padding(.vertical, 8)
                    Divider().overlay(Color(white: 0.20)).padding(.leading, 16)
                }
                ForEach(0..<n, id: \.self) { i in
                    let kind = Int(dm_cheat_kind_at(Int32(i)))
                    let name = String(cString: dm_cheat_name_at(Int32(i)))
                    if kind == 3 {
                        Text(name).font(.footnote.weight(.semibold)).foregroundStyle(.secondary)
                            .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 16).padding(.vertical, 6)
                    } else if kind == 2 {
                        let why = String(cString: dm_cheat_why_at(Int32(i)))
                        Text(name + why).font(.footnote).foregroundStyle(.secondary)
                            .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 16).padding(.vertical, 6)
                    } else if kind == 1 {
                        cheatToggleRow(name: name, on: true, disabled: true) {}
                    } else {
                        cheatToggleRow(name: name, on: dm_cheat_on_at(Int32(i)) != 0, disabled: false) {
                            dm_cheat_toggle(Int32(i)); tick &+= 1
                        }
                    }
                    if i < n - 1 { Divider().overlay(Color(white: 0.20)).padding(.leading, 16) }
                }
                HStack { Spacer(); Button("重载") { dm_cheats_reload(); tick &+= 1 }.buttonStyle(.bordered) }
                    .padding(.horizontal, 16).padding(.vertical, 8)
            } else {
                Text("此游戏没有金手指").foregroundStyle(.secondary).padding(20)
            }
        }
        .id(tick)
    }

    private func cheatToggleRow(name: String, on: Bool, disabled: Bool, action: @escaping () -> Void) -> some View {
        HStack {
            Text(name); Spacer()
            Toggle("", isOn: Binding(get: { on }, set: { _ in if !disabled { action() } })).labelsHidden().disabled(disabled)
        }.padding(.horizontal, 16).padding(.vertical, 8)
    }
}
