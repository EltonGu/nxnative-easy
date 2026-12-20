// One launcher setting as a row (a menu, a slider with its percentage, a toggle), shared by the iOS launcher (Launcher.swift) and the Mac app's settings window (dm/mac/Launcher.swift).
// A row whose setting is fixed by an env file or by the launch environment is shown but disabled.
import SwiftUI

// The two launchers and both in-game panels already compile this file.
// Keep decoration behind the native controls so it never changes their tint or hit area.
struct SettingsBackdrop: View {
    var cover: Image? = nil
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    var body: some View {
        GeometryReader { geometry in
            let size = geometry.size
            let span = max(size.width, size.height)
            ZStack {
                Color(red: 0.085, green: 0.087, blue: 0.105)
                if !reduceTransparency, let cover {
                    cover.resizable().scaledToFill()
                        .frame(width: size.width, height: size.height).clipped()
                        .blur(radius: 26, opaque: true)
                        .overlay(Color.black.opacity(0.64))
                } else if !reduceTransparency {
                    RadialGradient(colors: [Color.orange.opacity(0.17), .clear],
                                   center: UnitPoint(x: 0.32, y: 0.14), startRadius: 0, endRadius: span * 0.61)
                    RadialGradient(colors: [.clear, .black.opacity(0.46)],
                                   center: .center, startRadius: span * 0.16, endRadius: span * 0.72)
                }
            }
            .frame(width: size.width, height: size.height).clipped()
        }
        .allowsHitTesting(false).accessibilityHidden(true)
    }
}

struct SettingsGlassCard: View {
    var radius: CGFloat = 12
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        shape.fill(Color(red: 0.16, green: 0.16, blue: 0.18).opacity(reduceTransparency ? 1 : 0.58))
            .overlay(shape.fill(LinearGradient(colors: [.white.opacity(0.06), .white.opacity(0.01)],
                                               startPoint: .topLeading, endPoint: .bottomTrailing)))
            .overlay(shape.strokeBorder(.white.opacity(0.13), lineWidth: 0.8))
            .allowsHitTesting(false).accessibilityHidden(true)
    }
}

extension LauncherModel {
    func binding(_ s: Setting) -> Binding<String> { Binding(get: { self.values[s.env] ?? s.def }, set: { self.values[s.env] = $0 }) }
}

struct SettingRow: View {
    let s: Setting
    @ObservedObject var m: LauncherModel
    var onChoose: ((Setting, String) -> Void)? = nil

    private func choose(_ value: String) {
        if let onChoose { onChoose(s, value) } else { m.values[s.env] = value }
    }

    private var locked: Bool { m.fixed.contains(s.env) }
    private var note: String {
        guard locked else { return s.note }
        return (s.note.isEmpty ? "" : s.note + " · ") + (m.fromLaunch.contains(s.env) ? "启动时固定" : "由 env 文件固定")
    }
    private var rangeValue: Binding<Double> {
        Binding(get: { Double(m.values[s.env] ?? s.def) ?? s.max ?? 1 },
                set: { choose(String(format: "%.2f", $0)) })
    }
    private var percentage: String { m.rangeLabel(s, rangeValue.wrappedValue) }

    private var settingLabel: some View {
        VStack(alignment: .leading, spacing: 4) {
            if s.env == "DM_WINDOW_TOP" { Label(s.label, systemImage: "pin") }
            else { Text(s.label) }
            if !note.isEmpty { Text(note).font(.footnote).foregroundStyle(.secondary) }
        }
    }

    var body: some View {
        Group {
            switch s.kind {
            case "choice":
                // Label on the left, the menu picker on the right. A bare Picker(label:) drops the label on iOS when it does not fit in the menu's own
                // title row, so the row draws the label itself and the picker shows only the value.
                HStack(alignment: .firstTextBaseline) {
                    settingLabel
                    Spacer(minLength: 8)
                    Picker("", selection: Binding(get: { m.values[s.env] ?? s.def }, set: { choose($0) })) {
                        ForEach(offeredOptions(s, current: m.values[s.env]), id: \.[0]) { Text($0[1]).tag($0[0]) }
                    }
                    .labelsHidden()
                    .pickerStyle(.menu)
                }
            case "range":
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        settingLabel
                        Spacer()
                        Text(percentage).monospacedDigit().foregroundStyle(.secondary)
                    }
                    Slider(value: rangeValue, in: (s.min ?? 0)...(s.max ?? 1), step: s.step ?? 0.05)
                        .accessibilityLabel(s.label)
                        .accessibilityValue(percentage)
                }
            default:
                Toggle(isOn: Binding(get: { (m.values[s.env] ?? s.def) == s.onValue }, set: { choose($0 ? s.onValue : s.offValue) })) {
                    settingLabel
                }
            }
        }
        .disabled(locked)
    }
}
