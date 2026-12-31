// The in-game settings panel (the gear's menu entry, DmGamepad.m showMenu → dm_gamepad_present_settings). Mirrors the Mac app's settings panel
// (dm/host/front_mac.m DmCheatsPanel + dm/host/cheats_panel_model.h): the same four categories on the left — 显示 / 操控 / 贡献 / 金手指 — and the same
// row names, so a player moves between iPhone and Mac without relearning it. Unlike Mac, every settings row is a live control on iOS (it writes the
// launcher's saved choice and, where the running game takes it at once, front_ios.m dm_setting_live), because the panel is opened over the running game.
//
// The setting rows are the launcher's own settings (LauncherModel, LauncherSettings.swift) grouped under the four categories; a panel row maps to the
// one setting it stands for (or the group it turns on). What the panel adds over the old UIMenu: the category rail, the 编辑控制 row that opens the
// touch-control editor, and every setting on one screen instead of a deep menu. The Cheats category is the same 金手指 list the old menu showed.
import SwiftUI
import UIKit

// One entry on the settings panel: a title, an optional subtitle, and either a live control (a Setting from the launcher) or a tap action.
private enum PanelRow {
    case layout
    case setting(Setting)                 // a choice / range / toggle from the launcher's settings
    case group([Setting])                  // a row that shows several sub-settings (e.g. 画面大小: viewport size + position)
    case action(title: String, note: String, button: String, run: () -> Void)   // a button row (编辑控制 → 打开编辑器)
}

// The four categories, in the order cheats_panel_model.h gives them, with the rows this panel draws for each. A setting the game does not have
// (its launcher.json lacks the env) is simply absent: the row list is filtered against the model, so a game without HDM/resolution shows fewer rows.
private func categoryRows(_ cat: PanelCategory, model: LauncherModel) -> [PanelRow] {
    var rows: [PanelRow] = []
    switch cat {
    case PANEL_CAT_DISPLAY:   // 显示
        // Match GameMenu.swift: show every currently visible setting the running game can apply immediately.
        for section in model.sections {
            guard section == "Game" else { continue }
            for setting in model.rows(in: section) where dm_setting_live(setting.env, nil) && (setting.kind == "choice" || setting.kind == "toggle" || setting.kind == "range") {
                rows.append(.setting(setting))
            }
        }
    case PANEL_CAT_CONTROL:   // 操控
        rows.append(.layout)
        // 手柄布局 is a launcher choice handled by the gamepad (dm_pad_layout); the touch editor is the panel's own 编辑控制 row
        rows.append(.action(title: "编辑控制", note: "拖动、缩放、透明度与预设，游戏内实时编辑", button: "打开编辑器", run: { dm_gamepad_open_editor() }))
        for section in model.sections {
            for setting in model.rows(in: section) where section == "Controls" && dm_setting_live(setting.env, nil) {
                rows.append(.setting(setting))
            }
        }
    case PANEL_CAT_CONTRIBUTE:   // 贡献
        if PrewarmUpload.available {
            rows.append(.action(title: "预热贡献", note: PrewarmUpload.detail, button: PrewarmUpload.enabled ? "已开启 ▸" : "开启 ▸",
                                run: { PrewarmUpload.setEnabled(!PrewarmUpload.enabled) }))
        }
    default: break
    }
    return rows
}

// The panel. A sheet over the game (full screen, dark). Left rail = the four categories; right = the category's rows.
struct SettingsPanelView: View {
    @ObservedObject var m: LauncherModel
    let categories: [PanelCategory]
    let onClose: () -> Void
    let onOpenEditor: () -> Void
    let onScreenshot: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var cat: PanelCategory = PANEL_CAT_CONTROL   // the panel opens on 操控 (the gear is reached for the pad and the editor most often)
    @State private var layout = Int(dm_pad_layout())
    @State private var launch = Date()                    // a tick to redraw after an action changes ephemeral state (prewarm)
    @State private var showQuitConfirmation = false

    // Below this width the side rail (168 pt) would squeeze the rows on a narrow screen — a phone held upright (DM_ROTATION
    // = portrait is a launcher choice) — so the categories move to a horizontal bar on top and the rows take the full width.
    private static let narrowWidth: CGFloat = 560

    var body: some View {
        // The panel is one centered card floating on a darker page (games run in landscape, where a full-bleed panel
        // would leave the right side empty): rounded, stroked, capped at 900 pt, with margins on every side. On a narrow
        // screen (upright) it stacks: a horizontal category bar over the rows, so a fixed rail never chokes the rows.
        GeometryReader { geo in
            let narrow = geo.size.width < Self.narrowWidth
            ZStack {
                SettingsBackdrop().ignoresSafeArea()
                Group {
                    if narrow {
                        VStack(spacing: 0) {
                            topBar
                            Divider().overlay(Color(white: 0.22))
                            activePage
                        }
                    } else {
                        HStack(spacing: 0) {
                            rail.frame(width: 168)
                            Divider().overlay(Color(white: 0.22))
                            activePage
                        }
                    }
                }
                .background(SettingsGlassCard(radius: 18))
                .clipShape(RoundedRectangle(cornerRadius: 18))
                .frame(maxWidth: narrow ? .infinity : 900, maxHeight: .infinity)
                .padding(.vertical, narrow ? 16 : 22).padding(.horizontal, narrow ? 16 : 28)
            }
        }
        .preferredColorScheme(.dark)
        .alert("退出游戏", isPresented: $showQuitConfirmation) {
            Button("取消", role: .cancel) {}
            Button("退出", role: .destructive) {
                onClose()
                dismiss()
                front_ios_quit()
            }
        } message: {
            Text("确定要退出当前游戏吗？未保存的进度可能会丢失。")
        }
    }

    // Left rail: the title and the four categories, the current one picked in the launcher's orange.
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

    // Narrow-screen category bar: the title over the four categories, sized to share the width so all four fit without scrolling.
    private var topBar: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("游戏设置").font(.title3.weight(.bold))
            HStack(spacing: 8) {
                ForEach(categories, id: \.self) { c in
                    Button { cat = c } label: {
                        HStack(spacing: 5) {
                            Image(systemName: icon(c)).frame(width: 16)
                            Text(String(cString: panel_category_name(Int32(c.rawValue))))
                                .lineLimit(1).minimumScaleFactor(0.7)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 8)
                        .background(RoundedRectangle(cornerRadius: 8).fill(cat == c ? kAccent.opacity(0.20) : Color(white: 0.10)))
                        .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(cat == c ? Color(red: 1, green: 0.77, blue: 0.58) : .clear).allowsHitTesting(false))
                        .foregroundStyle(cat == c ? Color(red: 1, green: 0.77, blue: 0.58) : Color(white: 0.85))
                    }.buttonStyle(.plain)
                    .accessibilityAddTraits(cat == c ? .isSelected : [])
                }
            }
        }
        .padding(.horizontal, 16).padding(.top, 16).padding(.bottom, 12)
    }

    private func icon(_ c: PanelCategory) -> String {
        switch c {
        case PANEL_CAT_DISPLAY: return "display"
        case PANEL_CAT_CONTROL: return "gamecontroller"
        case PANEL_CAT_CONTRIBUTE: return "arrow.up.circle"
        default: return "star"
        }
    }

    // The right page: the category title, a one-line heading, then the rows in a grouped card, and a Done button at the foot.
    @ViewBuilder private var activePage: some View {
        if cat == PANEL_CAT_CHEATS { cheatPage } else { page }
    }

    private var cheatPage: some View {
        GeometryReader { geo in
            CheatsPanelContent(pinControls: geo.size.height >= 500,
                               heading: { pageHeading }, footer: { pageFooter })
                .background(CheatNativeBackdrop())
        }
    }

    private var pageHeading: some View {
            HStack(alignment: .firstTextBaseline) {
                Text(String(cString: panel_category_name(Int32(cat.rawValue)))).font(.title3.weight(.semibold))
                Text(heading).font(.footnote).foregroundStyle(.secondary)
                Spacer()
            }
            .padding(.horizontal, 20).padding(.top, 20).padding(.bottom, 12)
    }

    private var pageFooter: some View {
            ViewThatFits(in: .horizontal) {
                footerActions(vertical: false)
                footerActions(vertical: true)
            }
            .frame(maxWidth: .infinity)
            .overlay(alignment: .top) { Divider().overlay(Color(white: 0.20)) }
    }

    private var page: some View {
        VStack(alignment: .leading, spacing: 0) {
            pageHeading
            // Cheat cards and search scroll together while the page footer stays pinned.
            Group {
                if cat == PANEL_CAT_CHEATS {
                    cheatPage
                } else {
                    ScrollView {
                        VStack(spacing: 0) {
                            let rows = categoryRows(cat, model: m)
                            ForEach(Array(rows.enumerated()), id: \.offset) { i, row in
                                panelRow(row)
                                if i < rows.count - 1 { Divider().overlay(Color(white: 0.20)).padding(.leading, 16) }
                            }
                        }
                        .frame(maxWidth: 680, alignment: .leading)
                        .background(SettingsGlassCard())
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 20)
                    }
                }
            }
            // A compact footer stays on the page's surface rather than forming a dark strip below the settings card.
            pageFooter
        }
    }

    @ViewBuilder private func footerActions(vertical: Bool) -> some View {
        Group {
            if vertical {
                VStack(alignment: .leading, spacing: 8) {
                    DmCreditLine().frame(maxWidth: .infinity, alignment: .leading)
                    HStack(spacing: 10) {
                        Spacer(minLength: 0)
                        footerButtons
                    }
                }
            } else {
                HStack(alignment: .center, spacing: 10) {
                    DmCreditLine().layoutPriority(1)
                    Spacer(minLength: 8)
                    footerButtons
                }
            }
        }
        .frame(maxWidth: 700)
        .padding(.horizontal, 20).padding(.vertical, 8)
    }

    private var footerButtons: some View {
        Group {
            Button(action: onScreenshot) { Label(GameMenuText.screenshot.text, systemImage: "camera").frame(minHeight: 44) }
                .buttonStyle(.bordered)
            Button { showQuitConfirmation = true } label: {
                Label("退出游戏", systemImage: "rectangle.portrait.and.arrow.right").frame(minHeight: 44)
            }
            .buttonStyle(.bordered)
            .tint(.red)
            Button("完成") { onClose(); dismiss() }
                .buttonStyle(.borderedProminent).tint(kAccent).controlSize(.regular).frame(minHeight: 44)
        }
        .fixedSize(horizontal: true, vertical: false)
    }

    private var heading: String {
        switch cat {
        case PANEL_CAT_DISPLAY: return "画面、方向与帧率"
        case PANEL_CAT_CONTROL: return "摇杆、按键与编辑控制布局"
        case PANEL_CAT_CONTRIBUTE: return "预热贡献"
        default: return "游戏金手指"
        }
    }

    @ViewBuilder private func panelRow(_ row: PanelRow) -> some View {
        switch row {
        case .layout:
            HStack {
                Text(GameMenuText.controllerLayout.text)
                Spacer()
                Picker("", selection: Binding(get: { layout }, set: { value in
                    guard dm_pad_layout_offered(Int32(value)) else { return }
                    dm_pad_layout_set(Int32(value)); layout = Int(dm_pad_layout())
                })) {
                    ForEach((0..<3).filter { dm_pad_layout_offered(Int32($0)) }, id: \.self) { value in
                        Text(["2D", "3D", GameMenuText.tap.text][value]).tag(value)
                    }
                }.labelsHidden().pickerStyle(.menu)
            }.padding(.horizontal, 16).padding(.vertical, 8)
        case .setting(let s):
            SettingRow(s: s, m: m, onChoose: { setting, value in
                m.choose(setting, value)
                _ = dm_setting_live(setting.env, m.values[setting.env] ?? setting.def)
                layout = Int(dm_pad_layout())
            }).padding(.horizontal, 16).padding(.vertical, 8)
        case .group(let list):
            VStack(alignment: .leading, spacing: 6) {
                ForEach(list) { setting in
                    SettingRow(s: setting, m: m, onChoose: { chosen, value in
                        m.choose(chosen, value)
                        _ = dm_setting_live(chosen.env, m.values[chosen.env] ?? chosen.def)
                    })
                }
            }.padding(.horizontal, 16).padding(.vertical, 8)
        case .action(let title, let note, let button, let run):
            // Title and note on top, the button on its own line, trailing: a phone's panel column is too narrow for a
            // long button and a long note side by side (the button text or the note wraps to one glyph per line otherwise).
            VStack(alignment: .leading, spacing: 8) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(title)
                    if !note.isEmpty { Text(note).font(.footnote).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true) }
                }
                HStack {
                    Spacer()
                    Button(button) { run(); launch = Date() }
                        .buttonStyle(.borderedProminent).tint(kAccent).fixedSize()
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 16).padding(.vertical, 10)
        }
    }
}

private let kAccent = Color(red: 240.0 / 255, green: 110.0 / 255, blue: 50.0 / 255)   // the launcher panel's orange (#F06E32)

// The author sign-off at the foot of the game's settings panel. Same wording as the launcher's credit line
// (dm/ios/Sources/Launcher.swift): "更多优质作品上闲鱼找" then the clickable "咔哒一下" link. An independent copy here so a
// build that loses the launch screen's line still carries the author. ViewThatFits keeps one line where the footer is wide,
// folding to "更多优质作品 · 咔哒一下" on a narrow landscape phone.
private struct CreditLinkStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.opacity(configuration.isPressed ? 0.62 : 1)
    }
}

struct DmCreditLine: View {
    var body: some View {
        // The text and link come from DmCredit.swift (obfuscated + digest-checked), so this copy carries the sign-off
        // without a plain literal the binary could have had edited out; the same source the launcher and Mac panel read.
        let c = dmCreditVerify(log: { fputs($0, stderr) })
        return ViewThatFits(in: .horizontal) {
            HStack(spacing: 0) {
                Text(c.text).foregroundStyle(.secondary)
                Link(c.link, destination: c.url)
                    .tint(.blue).buttonStyle(CreditLinkStyle())
            }
            HStack(spacing: 4) {
                Text(dmCreditShortText()).foregroundStyle(.secondary)
                Link(c.link, destination: c.url)
                    .tint(.blue).buttonStyle(CreditLinkStyle())
            }
        }
        .font(.footnote)
        .multilineTextAlignment(.center)
    }
}

// The 金手指 page: the same list the old UIMenu's 金手指 submenu showed (GameMenu.cheatRows), as toggles on a page.
private struct CheatsPanelContent<Heading: View, Footer: View>: View {
    let pinControls: Bool
    @ViewBuilder var heading: () -> Heading
    @ViewBuilder var footer: () -> Footer
    @State private var tick = 0
    @State private var query = ""
    @State private var enabledOnly = false
    @State private var confirmReset = false
    @State private var resetFailed = false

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

    var body: some View {
        let _ = tick
        if dm_cheats_found() != 0 {
            cheatList
        } else {
            VStack(alignment: .leading, spacing: 0) {
                heading()
                Text("此游戏没有金手指").foregroundStyle(.secondary).padding(20)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                footer()
            }
        }
    }

    private var cheatList: some View {
        let snapshot = cheatItems
        let items = CheatCardModel.filtered(snapshot, query: query, enabledOnly: enabledOnly)
        return ScrollView {
            LazyVStack(spacing: 0, pinnedViews: pinControls ? [.sectionHeaders, .sectionFooters] : []) {
                Section {
                    cheatCardRows(items)
                } header: {
                    VStack(spacing: 0) {
                        heading()
                        toolbar(snapshot)
                    }
                    .background(Color(red: 0.09, green: 0.10, blue: 0.12))
                } footer: {
                    VStack(spacing: 0) {
                        resetActions
                        footer()
                    }
                    .background(Color(red: 0.09, green: 0.10, blue: 0.12))
                }
            }
        }
        .scrollDismissesKeyboard(.interactively)
        .alert("恢复金手指默认值", isPresented: $confirmReset) {
            Button("取消", role: .cancel) {}
            Button("恢复", role: .destructive) {
                resetFailed = dm_cheats_reset_all() != 1
                tick &+= 1
            }
        } message: {
            Text("将清除所有金手指的开关和选项；全部金手指暂停状态与安全模式保持不变。")
        }
        .alert("无法保存金手指重置结果", isPresented: $resetFailed) {
            Button("好", role: .cancel) {}
        }
    }

    private func toolbar(_ snapshot: [CheatCardItem]) -> some View {
        VStack(spacing: 0) {
                HStack(spacing: 10) {
                    Text("已开启 \(snapshot.filter(\.enabled).count) / \(snapshot.count)")
                        .font(.footnote).foregroundStyle(.secondary).accessibilityIdentifier("enabledCount")
                    Spacer()
                    Toggle("仅显示已开启", isOn: $enabledOnly).toggleStyle(.switch).tint(kAccent).fixedSize()
                        .padding(.vertical, 8).contentShape(Rectangle())
                        .accessibilityIdentifier("enabledFilter")
                }.padding(.horizontal, 16).padding(.vertical, 8)
                HStack {
                    TextField("搜索名称或选项", text: $query).textFieldStyle(.roundedBorder)
                        .padding(.vertical, 8).contentShape(Rectangle())
                        .accessibilityLabel("Search cheats and choices").accessibilityIdentifier("cheatSearch")
                    Button { dm_cheats_master_set(dm_cheats_master() == 0 ? 1 : 0); tick &+= 1 } label: {
                        Label(dm_cheats_master() == 0 ? "启用" : "暂停", systemImage: dm_cheats_master() == 0 ? "play.fill" : "pause.fill")
                            .frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                    }.buttonStyle(.bordered)
                        .accessibilityIdentifier("cheatMaster")
                        .accessibilityValue(dm_cheats_master() == 0 ? "已暂停" : "运行中")
                }.padding(.horizontal, 16).padding(.vertical, 8)
                if dm_cheats_safe() != 0 {
                    HStack {
                        Text("安全模式：上次未正常退出，全部金手指已关闭").font(.footnote).foregroundStyle(.secondary)
                        Spacer()
                        Button { dm_cheats_safe_restore(); tick &+= 1 } label: {
                            Text("恢复").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                        }.buttonStyle(.bordered)
                    }.padding(.horizontal, 16).padding(.vertical, 8)
                }
        }
    }

    private var resetActions: some View {
                HStack {
                    Button { resetCheats() } label: {
                        Text("重置").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                    }.buttonStyle(.bordered)
                    Spacer()
                    Button { dm_cheats_reload(); tick &+= 1 } label: {
                        Text("刷新").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                    }.buttonStyle(.bordered)
                }.padding(.horizontal, 16).padding(.vertical, 4)
    }

    @ViewBuilder private func cheatCardRows(_ items: [CheatCardItem]) -> some View {
        VStack(spacing: 0) {
            if items.isEmpty {
                Text("没有符合条件的金手指").foregroundStyle(.secondary).frame(maxWidth: .infinity).padding(24)
            } else {
                CheatCardGrid(items: items, onToggle: { id in
                    dm_cheat_toggle(id); tick &+= 1
                }, onChoice: { id, value in
                    _ = dm_cheat_choice_set(id, value); tick &+= 1
                })
                .frame(maxWidth: 680).frame(maxWidth: .infinity, alignment: .leading).padding(12)
            }
        }
        .background(Color.clear)
    }

    private func resetCheats() { confirmReset = true }
}

// Present the panel over whatever view controller is on top (the game's). Called from DmGamepad.m's showMenu path (dm_gamepad_present_settings);
// the panel dismisses itself with 完成, and 打开编辑器 dismisses it first so the editor's tool panel is not behind it.
@MainActor func presentSettingsPanel(from root: UIViewController) {
    // Do not stack panels or cover an editor / alert that already owns presentation.
    guard root.presentedViewController == nil, !root.isBeingDismissed else { return }
    let model = gameMenuModel ?? LauncherModel([])
    let parent = root
    dm_gamepad_settings_panel_will_open()
    var cats: [PanelCategory] = []
    for c in 0..<panel_category_count() { cats.append(PanelCategory(rawValue: UInt32(c))) }
    let view = SettingsPanelView(m: model, categories: cats, onClose: { dm_gamepad_settings_panel_did_close() }, onOpenEditor: {
        // dismiss the panel first, so the game (and the editor's tool panel) is on top, then open the editor
        parent.dismiss(animated: true) {
            dm_gamepad_settings_panel_did_close()
            dm_gamepad_open_editor()
        }
    }, onScreenshot: {
        parent.dismiss(animated: true) {
            dm_gamepad_settings_panel_did_close()
            front_screenshot_take()
        }
    })
    let h = DmHostingController(rootView: view)
    h.modalPresentationStyle = .fullScreen
    parent.present(h, animated: true)
}

// The C entry DmGamepad.m's dm_gamepad_present_settings calls (it passes the game's root view controller).
@_cdecl("dm_ios_present_settings_panel")
public func dmIOSPresentSettingsPanel(_ root: UnsafeMutableRawPointer) {
    let vc = Unmanaged<UIViewController>.fromOpaque(root).takeUnretainedValue()
    DispatchQueue.main.async { presentSettingsPanel(from: vc) }
}
