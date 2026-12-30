// One launcher setting as a row (a menu, a slider with its percentage, a toggle), shared by the iOS launcher (Launcher.swift) and the Mac app's settings window (dm/mac/Launcher.swift).
// A row whose setting is fixed by an env file or by the launch environment is shown but disabled.
import Foundation

// Plain snapshots: filtering must never renumber a host feature or its choices.
struct CheatCardItem: Identifiable {
    let id: Int32
    let title: String
    let section: String?
    let choices: [String]
    let selected: Int32
    let enabled: Bool

    // Choice values start at one, unlike the zero-based feature id.
    func choiceValue(at index: Int) -> Int32 { Int32(index + 1) }

    var selectedLabel: String? {
        let index = Int(selected) - 1
        return choices.indices.contains(index) ? choices[index] : nil
    }

    fileprivate var sectionName: String? {
        guard let name = section?.trimmingCharacters(in: .whitespacesAndNewlines), !name.isEmpty else { return nil }
        return name
    }
}

enum CheatCardModel {
    static let gap: CGFloat = 12

    static func filtered(_ items: [CheatCardItem], query: String, enabledOnly: Bool) -> [CheatCardItem] {
        let term = query.trimmingCharacters(in: .whitespacesAndNewlines)
        return items.filter { item in
            guard !enabledOnly || item.enabled else { return false }
            return term.isEmpty || item.title.localizedCaseInsensitiveContains(term)
                || item.choices.contains { $0.localizedCaseInsensitiveContains(term) }
        }
    }

    static func columns(width: CGFloat, largeText: Bool) -> Int {
        !largeText && width >= 2 * 240 + gap ? 2 : 1
    }

    struct Row: Identifiable {
        let id: Int32
        let heading: String?
        var items: [CheatCardItem]
    }

    // Only pair adjacent cards in the same section; never sort by heading.
    static func rows(_ items: [CheatCardItem], columns: Int) -> [Row] {
        var rows: [Row] = []
        var previous: String?
        for item in items {
            let section = item.sectionName
            if section == previous, let last = rows.indices.last, rows[last].items.count < columns {
                rows[last].items.append(item)
            } else {
                rows.append(Row(id: item.id, heading: section == previous ? nil : section, items: [item]))
            }
            previous = section
        }
        return rows
    }
}

import SwiftUI

struct CheatCardGrid: View {
    let items: [CheatCardItem]
    let onToggle: (Int32) -> Void
    let onChoice: (Int32, Int32) -> Void
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @State private var width: CGFloat = 0

    private let amber = Color(.sRGB, red: 240 / 255, green: 110 / 255, blue: 50 / 255)
    #if os(iOS)
    private let target: CGFloat = 44
    #else
    private let target: CGFloat = 36
    #endif

    var body: some View {
        let columns = CheatCardModel.columns(width: width, largeText: typeSize >= .xxLarge)
        LazyVStack(alignment: .leading, spacing: CheatCardModel.gap) {
            ForEach(CheatCardModel.rows(items, columns: columns)) { row in
                if let heading = row.heading {
                    Text(heading).font(.subheadline.weight(.semibold))
                        .foregroundStyle(Color(red: 0.714, green: 0.753, blue: 0.816))
                        .accessibilityAddTraits(.isHeader)
                }
                HStack(alignment: .top, spacing: CheatCardModel.gap) {
                    ForEach(row.items) { item in card(item) }
                }
            }
        }
        .frame(maxWidth: .infinity)
        .background {
            GeometryReader { proxy in
                Color.clear.onAppear { width = proxy.size.width }
                    .onChange(of: proxy.size.width) { width = $0 }
            }
        }
        .foregroundStyle(Color(red: 0.94, green: 0.95, blue: 0.98))
        .tint(amber)
    }

    private func card(_ item: CheatCardItem) -> some View {
        let shape = RoundedRectangle(cornerRadius: 16, style: .continuous)
        return VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Text(item.title).font(.headline).fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading).accessibilityHidden(true)
                Toggle(item.title, isOn: Binding(get: { item.enabled }, set: { _ in onToggle(item.id) }))
                    .labelsHidden().toggleStyle(.switch).tint(amber).fixedSize()
                    .frame(minWidth: target, minHeight: target).accessibilityLabel(item.title)
                    #if os(iOS)
                    // The native switch handles taps and drags first. Only its 44 pt
                    // frame's uncovered margins hit this separate background button.
                    .background {
                        Button { onToggle(item.id) } label: {
                            Color.clear.contentShape(Rectangle())
                        }
                        .buttonStyle(.plain).accessibilityHidden(true)
                    }
                    #endif
            }
            if item.choices.count > 1 { choiceMenu(item) }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            shape.fill(Color(red: 0.09, green: 0.105, blue: 0.135).opacity(reduceTransparency ? 1 : 0.8))
                .overlay(shape.fill(item.enabled ? amber.opacity(0.14) : .white.opacity(0.04)))
                .overlay(shape.strokeBorder(item.enabled ? amber : .white.opacity(0.16), lineWidth: 1))
                .allowsHitTesting(false)
        }
    }

    private func choiceMenu(_ item: CheatCardItem) -> some View {
        let label = item.selectedLabel ?? "—"
        return Menu {
            ForEach(item.choices.indices, id: \.self) { choice in
                Button { onChoice(item.id, item.choiceValue(at: choice)) } label: {
                    if item.choiceValue(at: choice) == item.selected { Label(item.choices[choice], systemImage: "checkmark") }
                    else { Text(item.choices[choice]) }
                }
            }
        } label: {
            HStack(spacing: 8) {
                Text(label).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
                Image(systemName: "chevron.up.chevron.down").font(.caption.weight(.semibold))
            }
            .padding(.horizontal, 12).padding(.vertical, 4)
            .frame(maxWidth: .infinity, minHeight: target)
            .contentShape(Rectangle())
        }
        #if os(macOS)
        .menuStyle(.button).menuIndicator(.hidden)
        #endif
        .buttonStyle(.plain)
        .background(Color(red: 0.153, green: 0.18, blue: 0.227), in: RoundedRectangle(cornerRadius: 10))
        .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(Color(red: 0.459, green: 0.514, blue: 0.604))
            .allowsHitTesting(false))
        .accessibilityLabel(item.title).accessibilityValue(label)
    }
}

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

struct CheatNativeBackdrop: View {
    var tintOpacity: Double = 0.60
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    var body: some View {
        ZStack {
            #if os(iOS) || os(macOS)
            if reduceTransparency {
                Color(red: 0.09, green: 0.10, blue: 0.12)
            } else {
                Rectangle().fill(.ultraThinMaterial)
                    .overlay(Color(red: 0.09, green: 0.10, blue: 0.12).opacity(tintOpacity))
            }
            #else
            Color(red: 0.09, green: 0.10, blue: 0.12)
            #endif
        }
        .allowsHitTesting(false).accessibilityHidden(true)
    }
}

struct SettingsGlassCard: View {
    var radius: CGFloat = 12
    var tintOpacity: Double = 0.58
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        shape.fill(Color(red: 0.16, green: 0.16, blue: 0.18).opacity(reduceTransparency ? 1 : tintOpacity))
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
