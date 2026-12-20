// Mac app launcher: the settings window shown before the game starts, in the launcher's own process (launcher.c calls dm_mac_launcher before it starts the host). Its settings come from the
// app's Resources/dm/launcher.json (dm/games/settings.py with SETTINGS_PLATFORM=mac); the model and the rows are the iOS launcher's (dm/ios/Sources/LauncherSettings.swift, LauncherRow.swift),
// and so is the store: launcher.<VAR> in the app's preferences, which launcher.c reads when the window is not shown (docs/frontends.md, Saved choices). Basic settings (level basic) come
// first, the others under Advanced settings, each in the list's sections. Play puts the settings into this process's environment, which the host inherits; Quit and closing the window end the
// app without the game. "Show this window at launch" off: no window unless Option is held at launch, and launcher.c applies the saved choices. The window never takes focus by itself: an app
// opened in the background (open -g) keeps its window behind until the player switches to it
import AppKit
import AVFAudio
import CoreAudio
import QuartzCore
import SwiftUI

private func info(_ key: String) -> String? { Bundle.main.object(forInfoDictionaryKey: key) as? String }

struct LauncherView: View {
    @ObservedObject var m: LauncherModel
    @ObservedObject var cloud: CloudSaveModel
    let done: (Bool) -> Void
    let fit: (CGFloat) -> Void
    @AppStorage("window.show") private var show = true
    @AppStorage("window.advanced") private var advanced = false
    private var quickPlay: Bool { ProcessInfo.processInfo.environment["NXE_QUICK_PLAY"] == "1" && !NSEvent.modifierFlags.contains(.option) }
    private func continueAutomatically() { if quickPlay && cloud.ready && cloud.canQuickPlay { cloud.start { done(true) } } }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 64, height: 64).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(info("CFBundleName") ?? "Game").font(.title2.weight(.semibold))
                    Text("版本 \(info("CFBundleShortVersionString") ?? "1.0")").foregroundStyle(.secondary)
                    // 署名行（版本下方）：更多优质作品上闲鱼找咔哒一下，其中「咔哒一下」是可点击超链接，其余为普通文字。
                    // Mac 窗口较宽，可单行；宽度收窄时 ViewThatFits 折成两行居中（与 iOS 一致，方案 B）。
                    // The text and hover link come from DmCredit.swift (obfuscated + digest-checked, one shared source): the
                    // sign-off is not a plain literal a binary edit can replace, and an edited build still shows the author.
                    let creditNow = dmCreditVerify(log: { fputs($0, stderr) })
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 0) {
                            Text(creditNow.text).foregroundStyle(.secondary)
                            Link(creditNow.link, destination: creditNow.url)
                        }
                        VStack(spacing: 2) {
                            Text(creditNow.text).foregroundStyle(.secondary)
                            Link(creditNow.link, destination: creditNow.url)
                        }
                    }
                    .font(.footnote)
                    .multilineTextAlignment(.center)
                }
                Spacer()
            }
            .padding([.horizontal, .top], 20)
            Form {
                Section { CloudSavePanel(model: cloud) }
                settingSections(basic: true)
                Section {
                    // a Button, not an empty DisclosureGroup: the sections below live outside it, and in a grouped Form a DisclosureGroup does not toggle on row/label clicks (and failed to open on macOS 27)
                    Button { advanced.toggle() } label: {
                        HStack {
                            Image(systemName: "chevron.right").rotationEffect(.degrees(advanced ? 90 : 0)).foregroundStyle(.secondary).accessibilityHidden(true)
                            Text("高级设置")
                            Spacer()
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityValue(advanced ? "已展开" : "已折叠")
                }
                if advanced {
                    settingSections(basic: false)
                    Section {
                        Button("恢复测试默认值") { m.reset() }
                            .disabled(!m.changed)
                    } footer: {
                        Text("恢复此游戏经测试的全部设置。")
                    }
                }
            }
            .formStyle(.grouped)
            .scrollContentBackground(.hidden)
            .onScrollGeometryChange(for: CGFloat.self) {
                $0.contentSize.height + $0.contentInsets.top + $0.contentInsets.bottom - $0.containerSize.height
            } action: { _, extraHeight in
                fit(extraHeight)
            }
            HStack {
                Toggle("启动时显示此窗口", isOn: $show).toggleStyle(.checkbox)
                Spacer()
                Button("退出") { done(false) }
                Button(cloud.status == "conflict" || cloud.status == "error" || cloud.status == "waiting" ? "玩本地存档" : "开始游戏") { cloud.start { done(true) } }.tint(.orange).keyboardShortcut(.defaultAction).disabled(!cloud.ready || cloud.busy || cloud.blocked)
            }
            .padding(20)
        }
        .frame(minWidth: 520, idealWidth: 560)
        .background(SettingsBackdrop(cover: NSApp.applicationIconImage.map { Image(nsImage: $0) }))
        .preferredColorScheme(.dark)
        // The pre-game save check runs from the window root (shared with iOS), so
        // it does not depend on the CloudSavePanel being laid out in the Form.
        .cloudSaveRefresh(cloud)
        .onChange(of: cloud.ready) { _, _ in continueAutomatically() }
        .onChange(of: cloud.busy) { _, _ in continueAutomatically() }
    }

    @ViewBuilder private func settingSections(basic: Bool) -> some View {
        ForEach(m.sections(basic: basic), id: \.self) { section in
            let rows = m.rows(in: section, basic: basic)
            if !rows.isEmpty {
                Section(Setting.displaySection(section)) {
                    ForEach(rows) { row in
                        SettingRow(s: row, m: m)
                        if row.env == "DM_MIC" && m.values[row.env] == "1" { MicrophoneDeviceRow(m: m) }
                    }
                    .listRowBackground(SettingsGlassCard(radius: 0))
                }
            }
        }
    }
}

private struct MicrophoneDeviceRow: View {
    @ObservedObject var m: LauncherModel
    @State private var devices = MicrophoneInputDevices.list()

    private var locked: Bool { m.micDeviceFixed }
    private var fixedBy: String? {
        locked ? (m.fromLaunch.contains("DM_MIC_DEVICE") ? "启动时固定" : "由 env 文件固定") : nil
    }

    private var options: [[String]] {
        let value = m.micDevice
        return [["default", "系统默认"]]
            + (value != "default" && !devices.contains { $0.uid == value } ? [[value, "所选设备不可用"]] : [])
            + devices.map { [$0.uid, $0.name] }
    }

    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Text("麦克风输入").opacity(locked ? 0.5 : 1)
                if let fixedBy { Text(fixedBy).font(.footnote).foregroundStyle(.secondary) }
            }
            Spacer(minLength: 8)
            Picker("麦克风输入", selection: $m.micDevice) {
                ForEach(options, id: \.[0]) { Text($0[1]).tag($0[0]) }
            }
                .labelsHidden()
                .pickerStyle(.menu)
                .disabled(locked)
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            devices = MicrophoneInputDevices.list()
        }
    }
}

private struct MicrophoneInputDevice: Identifiable, Hashable {
    let uid: String
    let name: String
    var id: String { uid }
}

private enum MicrophoneInputDevices {
    static func list() -> [MicrophoneInputDevice] {
        var address = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDevices,
                                                 mScope: kAudioObjectPropertyScopeGlobal,
                                                 mElement: kAudioObjectPropertyElementMain)
        var size: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size) == noErr,
              size >= UInt32(MemoryLayout<AudioDeviceID>.size) else { return [] }
        var ids = [AudioDeviceID](repeating: kAudioObjectUnknown, count: Int(size) / MemoryLayout<AudioDeviceID>.stride)
        let status = ids.withUnsafeMutableBytes { bytes in
            AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, bytes.baseAddress!)
        }
        guard status == noErr else { return [] }
        return ids.compactMap { device in
            guard hasInput(device), let uid = string(device, selector: kAudioDevicePropertyDeviceUID),
                  let name = string(device, selector: kAudioObjectPropertyName), !uid.isEmpty else { return nil }
            return MicrophoneInputDevice(uid: uid, name: dualSenseOverUSB(device) ? "\(name) (USB)" : name)
        }.sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
    }

    private static func hasInput(_ device: AudioDeviceID) -> Bool {
        var address = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyStreamConfiguration,
                                                 mScope: kAudioDevicePropertyScopeInput,
                                                 mElement: kAudioObjectPropertyElementMain)
        var size: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(device, &address, 0, nil, &size) == noErr,
              size >= UInt32(MemoryLayout<AudioBufferList>.size) else { return false }
        let data = UnsafeMutableRawPointer.allocate(byteCount: Int(size), alignment: MemoryLayout<AudioBufferList>.alignment)
        defer { data.deallocate() }
        guard AudioObjectGetPropertyData(device, &address, 0, nil, &size, data) == noErr else { return false }
        let buffers = UnsafeMutableAudioBufferListPointer(data.assumingMemoryBound(to: AudioBufferList.self))
        return buffers.contains { $0.mNumberChannels > 0 }
    }

    // A DualSense or DualSense Edge on USB: CoreAudio exposes its USB VID:PID at the end of ModelUID ("<name>:054C:0CE6" / ":0DF2").
    private static func dualSenseOverUSB(_ device: AudioDeviceID) -> Bool {
        var address = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyTransportType,
                                                 mScope: kAudioObjectPropertyScopeGlobal,
                                                 mElement: kAudioObjectPropertyElementMain)
        var transport: UInt32 = 0
        var size = UInt32(MemoryLayout<UInt32>.size)
        guard AudioObjectGetPropertyData(device, &address, 0, nil, &size, &transport) == noErr,
              transport == kAudioDeviceTransportTypeUSB,
              let model = string(device, selector: kAudioDevicePropertyModelUID) else { return false }
        let parts = model.split(separator: ":", omittingEmptySubsequences: false)
        guard parts.count >= 3,
              let vid = UInt32(parts[parts.count - 2], radix: 16),
              let pid = UInt32(parts[parts.count - 1], radix: 16) else { return false }
        return vid == 0x054C && (pid == 0x0CE6 || pid == 0x0DF2)
    }

    private static func string(_ device: AudioDeviceID, selector: AudioObjectPropertySelector) -> String? {
        var address = AudioObjectPropertyAddress(mSelector: selector,
                                                 mScope: kAudioObjectPropertyScopeGlobal,
                                                 mElement: kAudioObjectPropertyElementMain)
        var value: CFString?
        var size = UInt32(MemoryLayout<CFString?>.size)
        let status = withUnsafeMutablePointer(to: &value) { pointer in
            AudioObjectGetPropertyData(device, &address, 0, nil, &size, UnsafeMutableRawPointer(pointer))
        }
        guard status == noErr, let value else { return nil }
        return value as String
    }
}


private final class Launcher: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let model: LauncherModel
    var window: NSWindow?
    var play = false

    init(_ model: LauncherModel) { self.model = model }

    func applicationDidFinishLaunching(_ n: Notification) {
        let name = info("CFBundleName") ?? "Game"
        let menu = NSMenu(), item = NSMenuItem(), app = NSMenu()
        app.addItem(withTitle: "关闭窗口", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        app.addItem(withTitle: "退出 \(name)", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = app; menu.addItem(item); NSApp.mainMenu = menu
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 560, height: 660), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        w.title = name; w.isReleasedWhenClosed = false; w.delegate = self
        w.contentMinSize = NSSize(width: 520, height: 0)
        window = w
        if let screen = w.screen ?? NSScreen.main {
            w.setFrameTopLeftPoint(NSPoint(x: screen.visibleFrame.midX - w.frame.width / 2, y: screen.visibleFrame.maxY))
        }
        let host = NSHostingView(rootView: LauncherView(m: model, cloud: .shared, done: { [weak self] in self?.finish($0) }, fit: { [weak self] in self?.fit($0) }))
        host.sizingOptions = []   // the Form's measured scroll content owns the height, including after collapse
        w.contentView = host
        host.layoutSubtreeIfNeeded()
        // no activation and no ordering in front of another app's windows: LaunchServices activates an app opened from Finder or the Dock (applicationDidBecomeActive), open -g does not
        if NSApp.isActive { w.makeKeyAndOrderFront(nil) } else { w.orderBack(nil) }
    }
    func applicationDidBecomeActive(_ n: Notification) { window?.makeKeyAndOrderFront(nil) }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {   // ⌘Q, or a logout or restart: the app ends without the game (exit 0, as Quit)
        fputs("launcher: quit without starting the game\n", stderr)
        return .terminateNow   // not terminateCancel, which a logout or restart takes as a refusal and stops
    }
    func windowWillClose(_ n: Notification) { finish(false) }

    func fit(_ extraHeight: CGFloat) {
        guard let w = window, let screen = w.screen else { return }
        let frame = LauncherWindowLayout.fitted(w.frame, extraHeight: extraHeight, visible: screen.visibleFrame)
        if abs(frame.height - w.frame.height) > 0.5 { w.setFrame(frame, display: true) }
    }

    func finish(_ play: Bool) {
        guard let w = window else { return }
        window = nil; self.play = play
        // The main thread blocks in launcher.c's waitpid once run() returns, so the window must leave the screen now: no fade-out (it runs on later run-loop passes),
        // and dmMacLauncher flushes the order-out (AppKit commits it at the end of a pass). Without both, the window stayed on screen, not responding, until the game ended
        w.animationBehavior = .none
        w.delegate = nil; w.orderOut(nil)
        NSApp.stop(nil)
        NSApp.postEvent(NSEvent.otherEvent(with: .applicationDefined, location: .zero, modifierFlags: [], timestamp: 0, windowNumber: 0, context: nil, subtype: 0, data1: 0, data2: 0)!, atStart: true)   // run returns at the next event
    }
}

enum LauncherWindowLayout {
    static func fitted(_ frame: NSRect, extraHeight: CGFloat, visible: NSRect) -> NSRect {
        let top = min(frame.maxY, visible.maxY)
        let height = min(frame.height + extraHeight, top - visible.minY)
        return NSRect(x: frame.minX, y: top - height, width: frame.width, height: height)
    }
}

// Called on the main thread after settings and cloud-save decisions. The OS can present
// its consent alert even when the settings window is suppressed.
@_cdecl("dm_mac_microphone_consent")
public func dmMacMicrophoneConsent() -> Int32 {
    switch AVAudioApplication.shared.recordPermission {
    case .granted: return 1
    case .undetermined:
        _ = NSApplication.shared
        var allowed: Bool?
        AVAudioApplication.requestRecordPermission { granted in
            DispatchQueue.main.async { allowed = granted }
        }
        while allowed == nil {
            RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.05))
        }
        if allowed == true {
            fputs("launcher: microphone permission allowed\n", stderr)
            return 1
        }
    default: break
    }
    fputs("launcher: microphone permission denied\n", stderr)
    return 0
}


// 1: Play (the window's settings are in the environment), 0: the player quit, 2: no window (no launcher.json, or "Show this window at launch" off): launcher.c applies the saved choices
@_cdecl("dm_mac_launcher")
@MainActor public func dmMacLauncher() -> Int32 {
    let file = Bundle.main.resourceURL.map { $0.appendingPathComponent("dm/launcher.json") }.flatMap { try? Data(contentsOf: $0) }.flatMap { try? JSONDecoder().decode(SettingsFile.self, from: $0) } ?? SettingsFile(settings: [])
    let hidden = ProcessInfo.processInfo.environment["DM_LAUNCHER"] == "0" || ((UserDefaults.standard.object(forKey: "window.show") as? Bool) == false && !NSEvent.modifierFlags.contains(.option))
    let quickPlay = ProcessInfo.processInfo.environment["NXE_QUICK_PLAY"] == "1"
    if (hidden || file.settings.isEmpty) && !CloudSaveModel.hasFolder && !quickPlay {
        // In the launcher's own process a headless start must still bring up the host: 2 = no window (launcher.c applies the saved choices and starts the host), as upstream's
        // dm_mac_launcher returns for DM_LAUNCHER=0/--no-launcher. 0 is the player quitting the settings window and would exit without a game. Only a failed save-continuity
        // preflight with a folder configured blocks the game (cloud_saves.m refuses the launch), which keeps the 0 there.
        let preflight = CloudSaveModel.headlessPreflight()
        if !preflight { fputs("[RED] save continuity: preflight failed, not starting the game\n", stderr) }
        return preflight ? 2 : 0
    }
    let model = LauncherModel(file.settings)
    let app = NSApplication.shared, launcher = Launcher(model)
    app.setActivationPolicy(.regular)
    app.delegate = launcher
    fputs("launcher: \(file.settings.count) settings shown\n", stderr)
    app.run()
    CATransaction.flush()   // finish's order-out
    app.setActivationPolicy(.prohibited)   // the host is the game's app from here on
    guard launcher.play else { fputs("launcher: quit without starting the game\n", stderr); return 0 }
    model.apply()
    return 1
}
