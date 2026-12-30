// The Mac settings panel: a SwiftUI card that mirrors the iOS panel (dm/ios/Sources/SettingsPanel.swift), shown over the
// running game by the 0 key / ⌘⇧C / DM_CHEATS_WINDOW=1 (front_mac.m mac_panel_toggle_all → dm_mac_panel_toggle). Rows are
// the launcher's own settings (LauncherModel, LauncherSettings.swift, shared with iOS and the Mac window), grouped under
// the same four categories. Unlike the classic AppKit DmCheatsPanel, every settings row is editable: a row the running game
// re-reads (picture fill, mute, the rumble switch) applies at once (dm_setting_live_mac → 1); every other row is stored as
// the launcher's saved choice and shows "重启生效" (dm_setting_save_mac), because those are read once at launch.
import AppKit
import SwiftUI

// The game window handles opening. Only intercept its number-row shortcut here
// when the panel itself owns the keystroke, never in a field editor or sheet.
private final class SettingsWindow: NSPanel {
    var onHide: (() -> Void)?

    override func sendEvent(_ event: NSEvent) {
        if event.type == .keyDown, event.keyCode == 29, event.modifierFlags.intersection(.deviceIndependentFlagsMask).isEmpty,
           attachedSheet == nil, !(firstResponder is NSText) {
            if !event.isARepeat { onHide?() }
            return
        }
        super.sendEvent(event)
    }
}

// The process-wide panel: created on the first dm_mac_panel_toggle, kept for the process's lifetime (like the classic
// panel), so re-opening it is instant and the SwiftUI runtime starts only when the panel is first opened.
final class MacSettingsPanel {
    static let shared = MacSettingsPanel()
    private var window: NSWindow?
    private var model: LauncherModel?
    private var visible = false

    // Toggle the panel: hidden → build (first call) and show; shown → hide. Returns false when no launcher.json is
    // available (this build has no settings to show), so front_mac.m can fall back to the classic panel.
    func toggle(level: Int) -> Bool {
        if visible { hide(); return true }
        if model == nil {
            guard let m = Self.loadModel() else { return false }
            model = m
        }
        guard let m = model else { return false }
        buildWindowIfNeeded(m)
        syncLevel(level)
        NotificationCenter.default.post(name: Notification.Name("DmCheatChoicesChanged"), object: nil)
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        visible = true
        return true
    }

    func syncLevel(_ level: Int) {
        window?.level = NSWindow.Level(rawValue: level)
    }

    private func hide() {
        window?.orderOut(nil)
        visible = false
    }

    // The panel's settings come from the app's Resources/dm/launcher.json, exactly as the Mac launcher window loads them
    // (dm/mac/Launcher.swift): the same model, so a change here and there speak the same keys.
    private static func loadModel() -> LauncherModel? {
        let data = Bundle.main.resourceURL
            .map { $0.appendingPathComponent("dm/launcher.json") }
            .flatMap { try? Data(contentsOf: $0) }
        guard let data, let file = try? JSONDecoder().decode(SettingsFile.self, from: data), !file.settings.isEmpty else {
            return nil
        }
        return LauncherModel(file.settings)
    }

    private func buildWindowIfNeeded(_ m: LauncherModel) {
        if window != nil { return }
        let categories = (0..<panel_category_count()).map { PanelCategory(rawValue: UInt32($0)) }
        let root = MacSettingsPanelView(m: m, categories: categories, onDone: { [weak self] in self?.hide() })
        let host = NSHostingView(rootView: root)
        let win = SettingsWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 600),
                          styleMask: [.titled, .closable, .resizable, .utilityWindow],
                          backing: .buffered, defer: false)
        win.title = "游戏设置"
        win.collectionBehavior = [.fullScreenAuxiliary]
        win.contentView = host
        win.onHide = { [weak self] in self?.hide() }
        win.isReleasedWhenClosed = false   // hide, do not destroy: reopening reuses the SwiftUI tree
        win.setFrameAutosaveName("DmMacSettingsPanel")
        win.center()
        // The panel is a sheet-like utility over the game: closing it hides rather than quits the game
        NotificationCenter.default.addObserver(forName: NSWindow.willCloseNotification, object: win, queue: nil) { [weak self] _ in
            self?.visible = false
        }
        window = win
    }
}

// The C entry point front_mac.m calls (mac_panel_* → dm_mac_panel_toggle). Runs on the main thread (the panel is only
// opened from a menu/pad action on it); returns 1 when the panel is up, 0 when there is no launcher.json to show so the
// caller falls back to the classic panel. Kept out of the class so its symbol name is the plain C one the .m references.
@_cdecl("dm_mac_panel_toggle")
public func dmMacPanelToggle(_ level: Int) -> Int32 {
    MacSettingsPanel.shared.toggle(level: level) ? 1 : 0
}

@_cdecl("dm_mac_panel_sync_level")
public func dmMacPanelSyncLevel(_ level: Int) {
    MacSettingsPanel.shared.syncLevel(level)
}
