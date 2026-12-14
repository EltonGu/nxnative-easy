// Launcher: the settings screen shown before the game starts (front_ios.m dm_show_launcher). Its settings come from the app's dm/launcher.json (an app of several programs: dm/p<N>/launcher.json), which build_ipa.sh writes for this game
// from dm/games/settings.tsv (dm/games/settings.py): each sets an environment variable the host reads when the game starts. A variable an env file set (Documents/env.txt, the bundle's
// dm/env.txt; main.m lists them in DM_ENV_FILE_KEYS) is shown but kept. All settings share one screen, grouped by section (rows: LauncherRow.swift). Choices that differ from the game's default are kept
// in UserDefaults; Reset to tested defaults shows the defaults, and Play then forgets them. DM_LAUNCHER=0 in Documents/env.txt starts the game at once with the saved choices; DM_SAVED_CHOICES=0 ignores them (and keeps them)
import SwiftUI
import UIKit
import os

private func info(_ key: String) -> Any? { Bundle.main.object(forInfoDictionaryKey: key) }

private struct LauncherView: View {
    @ObservedObject var m: LauncherModel
    @ObservedObject var cloud: CloudSaveModel
    let play: () -> Void
    @State private var memory = os_proc_available_memory()

    var body: some View {
        GeometryReader { geometry in
            // Landscape: the game's name and Play on the left third, the settings beside them; upright (Rotation, an iPad turned), the name and Play above the settings
                HStack(spacing: 0) {
                    header(icon: 96)
                        .padding(16)
                        .frame(width: geometry.size.width / 3, height: geometry.size.height)
                    settingsList.frame(width: geometry.size.width * 2 / 3)
                }
                .padding(16)
        }
        .background(SettingsBackdrop(cover: appIcon().map { Image(uiImage: $0) }).ignoresSafeArea())
        .preferredColorScheme(.dark)
        .task {
            while !Task.isCancelled {
                memory = os_proc_available_memory()
                try? await Task.sleep(for: .seconds(2))
            }
        }
        // Rotation turns the screen as soon as it is picked, before Play (front_ios.m dm_rotation_set); the saved pick at once when the screen shows
        .onAppear { if let v = m.values["DM_ROTATION"] { dm_rotation_set(v) } }
        .onChange(of: m.values["DM_ROTATION"]) { _, v in if let v { dm_rotation_set(v) } }
        // Start the save check with the screen, not with the lazily built
        // CloudSavePanel inside the List (which kept Play grey until scrolled to).
        .cloudSaveRefresh(cloud)
    }

    private func header(icon size: CGFloat) -> some View {
        VStack(spacing: size > 64 ? 16 : 8) {
            if let icon = appIcon() {
                Image(uiImage: icon).resizable().frame(width: size, height: size)
                    .clipShape(RoundedRectangle(cornerRadius: size * 22 / 96))
                    .accessibilityHidden(true)
            }
            Text((info("CFBundleDisplayName") as? String) ?? "Game")
                .font(.title.weight(.bold)).multilineTextAlignment(.center)
            Text("版本 \((info("CFBundleShortVersionString") as? String) ?? "")")
                .font(.callout).foregroundStyle(.secondary)
            credit
            playButton
        }
    }

    // 署名行（版本下方）：更多优质作品上闲鱼找咔哒一下，其中「咔哒一下」是可点击超链接，其余为普通文字。
    // 侧栏只有 1/3 屏宽（见 body），14 字在 iPhone 上放不下一行；ViewThatFits 优先单行，放不下则折成两行居中（方案 B）。
    // The text and the link come from DmCredit.swift (obfuscated + digest-checked, the same source every copy reads), so
    // the sign-off is not a plain literal a binary edit can replace; a build whose text was edited still shows the author.
    private var credit: some View {
        let c = dmCreditVerify(log: { fputs($0, stderr) })
        let text = c.text, link = c.link, url = c.url
        return ViewThatFits(in: .horizontal) {
            HStack(spacing: 0) {
                Text(text).foregroundStyle(.secondary)
                Link(link, destination: url)
            }
            VStack(spacing: 2) {
                Text(text).foregroundStyle(.secondary)
                Link(link, destination: url)
            }
        }
        .font(.footnote)
        .multilineTextAlignment(.center)
    }

    private var settingsList: some View {
        List {
            ForEach(m.sections, id: \.self) { section in
                let rows = m.rows(in: section)
                if !rows.isEmpty {
                    Section(Setting.displaySection(section)) {
                        ForEach(rows) { SettingRow(s: $0, m: m) }
                            .listRowBackground(SettingsGlassCard(radius: 0))
                    }
                }
            }
            Section {
                Button("恢复测试默认值") { m.reset() }
                    .disabled(!m.changed)
            } footer: {
                Text("恢复此游戏经测试的全部设置。")
            }

            Section { CloudSavePanel(model: cloud) }
            Section {
                HStack {
                    Text("可用内存")
                    Spacer()
                    Text(ByteCountFormatter.string(fromByteCount: Int64(memory), countStyle: .memory)).monospacedDigit().foregroundStyle(.secondary)
                }
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .contentMargins(.horizontal, 12, for: .scrollContent)
    }

    @ViewBuilder var playButton: some View {
        let button = Button { cloud.start(play) } label: { Text(cloud.status == "conflict" || cloud.status == "error" || cloud.status == "waiting" ? "玩本地存档" : "开始游戏").font(.title3.weight(.semibold)).frame(maxWidth: 220) }.controlSize(.large).disabled(!cloud.ready || cloud.busy || cloud.blocked)
        if #available(iOS 26.0, *) { button.buttonStyle(.glassProminent) } else { button.buttonStyle(.borderedProminent) }
    }

    private func appIcon() -> UIImage? {
        if let i = UIImage(named: "AppIcon") { return i }
        guard let icons = info("CFBundleIcons") as? [String: Any], let primary = icons["CFBundlePrimaryIcon"] as? [String: Any],
              let files = primary["CFBundleIconFiles"] as? [String], let last = files.last else { return nil }
        return UIImage(named: last)
    }
}

// Shows the launcher over the root view controller and calls done once the settings are in the environment; false (done is not called) when there is no launcher
@_cdecl("dm_show_launcher")
@MainActor public func dmShowLauncher(_ viewController: UnsafeMutableRawPointer, _ done: @convention(c) () -> Void) -> Bool {
    // A multi-program title supplies the running program's settings directory.
    let dir = getenv("DM_APP_DM").map { URL(fileURLWithPath: String(cString: $0)) } ?? Bundle.main.resourceURL?.appendingPathComponent("dm")
    let file = dir.map { $0.appendingPathComponent("launcher.json") }.flatMap { try? Data(contentsOf: $0) }.flatMap { try? JSONDecoder().decode(SettingsFile.self, from: $0) } ?? SettingsFile(settings: [])
    let model = LauncherModel(file.settings)
    gameMenuModel = model   // the in-game menu shows and saves the same choices (GameMenu.swift)
    if ProcessInfo.processInfo.environment["DM_LAUNCHER"] == "0" && !CloudSaveModel.hasFolder { fputs("launcher: off (DM_LAUNCHER=0)\n", stderr); model.apply(persist: false); return false }
    let parent = Unmanaged<UIViewController>.fromOpaque(viewController).takeUnretainedValue()
    var host: UIViewController?
    let view = LauncherView(m: model, cloud: .shared) {
        guard let h = host else { return }
        host = nil
        model.apply()
        h.dismiss(animated: false) { done() }
    }
    let h = DmHostingController(rootView: view)
    h.modalPresentationStyle = .fullScreen
    host = h
    parent.present(h, animated: false)
    fputs("launcher: \(file.settings.count) settings shown\n", stderr)
    return true
}
