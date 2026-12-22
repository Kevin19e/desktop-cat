import ActivityKit
import AppIntents
import SwiftUI
import WidgetKit

@main
struct CatWidgetBundle: WidgetBundle {
    var body: some Widget {
        CatWidget()
        CatLiveActivity()
    }
}

/// Hold the widget and choose "Edit Widget" to pick another cat.
struct ChooseCat: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Choose your cat"

    /// Its name as plain text: iOS 26 loses a CatKind on the way to the widget, which then always shows the first cat.
    @Parameter(title: "Cat", optionsProvider: CatNames())
    var cat: String?

    var kind: CatKind { CatKind.allCases.first { $0.name == cat } ?? .tabby }
}

struct CatNames: DynamicOptionsProvider {
    func results() async throws -> [String] { CatKind.allCases.map(\.name) }
    func defaultResult() async -> String? { CatKind.tabby.name }
}

struct PetWidgetCat: AppIntent {
    static let title: LocalizedStringResource = "Pet the cat"
    static let isDiscoverable = false

    /// Plain text, for the same reason.
    @Parameter(title: "Cat")
    var cat: String

    init() {}
    init(_ cat: CatKind) { self.cat = cat.rawValue }

    func perform() async throws -> some IntentResult {
        UserDefaults.standard.set(Date.now, forKey: "petted-\(cat)")
        return .result()
    }
}

struct Moments: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> Moment {
        Moment(date: .now, cat: .tabby, sheet: "sit", index: 0, line: "Hello, you")
    }

    func snapshot(for choice: ChooseCat, in context: Context) async -> Moment {
        Moment(date: .now, cat: choice.kind, sheet: "sit", index: 0, line: "Hello, you")
    }

    func timeline(for choice: ChooseCat, in context: Context) async -> Timeline<Moment> {
        let now = Date.now, cat = choice.kind
        var moments = [Moment.at(now, cat)]
        if let petted = UserDefaults.standard.object(forKey: "petted-\(cat.rawValue)") as? Date,
           now.timeIntervalSince(petted) < 30 {
            moments = [.petted(cat, now), .at(now.addingTimeInterval(30), cat)]
        }
        let slot = (now.timeIntervalSince1970 / Moment.slotLength).rounded(.down) + 1
        for i in 0..<24 {                                  // the next 8 hours
            let date = Date(timeIntervalSince1970: (slot + Double(i)) * Moment.slotLength)
            if date > moments.last!.date { moments.append(.at(date, cat)) }
        }
        return Timeline(entries: moments, policy: .atEnd)
    }
}

struct CatWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "cat", intent: ChooseCat.self, provider: Moments()) { CatWidgetView(moment: $0) }
            .configurationDisplayName("Your cat")
            .description("Tap to pet. Hold and choose Edit Widget to pick another cat.")
            .supportedFamilies([.systemSmall, .systemMedium, .accessoryCircular, .accessoryRectangular])
            .contentMarginsDisabled()
    }
}

struct CatWidgetView: View {
    @Environment(\.widgetFamily) private var family
    let moment: Moment

    var body: some View {
        switch family {
        case .accessoryCircular:
            RoundCat(moment: moment).containerBackground(.clear, for: .widget)
        case .accessoryRectangular:
            WideCat(moment: moment).containerBackground(.clear, for: .widget)
        default:
            Button(intent: PetWidgetCat(moment.cat)) { HomeCat(moment: moment).contentShape(Rectangle()) }
                .buttonStyle(.plain)
                .containerBackground(for: .widget) {
                    Room(hour: Calendar.current.component(.hour, from: moment.date), small: true)
                }
        }
    }
}

struct CatLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: CatAttributes.self) { context in
            LockScreenCat(state: context.state, breakTime: context.isStale)
                .padding(14)
                .activityBackgroundTint(Color.night.opacity(0.85))
                .activitySystemActionForegroundColor(.white)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) {
                    LockScreenCat(state: context.state, breakTime: context.isStale).padding(.horizontal, 6)
                }
            } compactLeading: {
                Face(cat: context.state.cat).frame(height: 23)
            } compactTrailing: {
                if let until = context.state.focusUntil, until > .now, !context.isStale {
                    Text(timerInterval: Date.now...until, countsDown: true)
                        .monospacedDigit().font(.system(size: 13, weight: .semibold, design: .rounded))
                        .multilineTextAlignment(.trailing).frame(width: 44)
                } else {
                    Image(systemName: context.isStale ? "cup.and.saucer.fill" : context.state.mood.symbol)
                        .foregroundStyle(Color(hex: 0xC4B2FF))
                }
            } minimal: {
                Face(cat: context.state.cat)
            }
        }
    }
}
