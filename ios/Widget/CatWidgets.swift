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

    @Parameter(title: "Cat", default: .tabby)
    var cat: CatKind
}

struct PetWidgetCat: AppIntent {
    static let title: LocalizedStringResource = "Pet the cat"
    static let isDiscoverable = false

    @Parameter(title: "Cat")
    var cat: CatKind

    init() {}
    init(_ cat: CatKind) { self.cat = cat }

    func perform() async throws -> some IntentResult {
        UserDefaults.standard.set(Date.now, forKey: "petted-\(cat.rawValue)")
        return .result()
    }
}

struct Moments: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> Moment {
        Moment(date: .now, cat: .tabby, sheet: "sit", index: 0, line: "Hello, you")
    }

    func snapshot(for choice: ChooseCat, in context: Context) async -> Moment {
        Moment(date: .now, cat: choice.cat, sheet: "sit", index: 0, line: "Hello, you")
    }

    func timeline(for choice: ChooseCat, in context: Context) async -> Timeline<Moment> {
        let now = Date.now
        var moments = [Moment.at(now, choice.cat)]
        if let petted = UserDefaults.standard.object(forKey: "petted-\(choice.cat.rawValue)") as? Date,
           now.timeIntervalSince(petted) < 10 {
            moments = [.petted(choice.cat, now), .at(now.addingTimeInterval(20), choice.cat)]
        }
        let slot = (now.timeIntervalSince1970 / Moment.slotLength).rounded(.down) + 1
        for i in 0..<24 {                                  // the next 8 hours
            let date = Date(timeIntervalSince1970: (slot + Double(i)) * Moment.slotLength)
            if date > moments.last!.date { moments.append(.at(date, choice.cat)) }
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
                .activityBackgroundTint(Color.night.opacity(0.85))
                .activitySystemActionForegroundColor(.white)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    LivePose(state: context.state).frame(width: 96, height: 66, alignment: .bottom)
                }
                DynamicIslandExpandedRegion(.trailing) {
                    VStack(alignment: .trailing, spacing: 1) {
                        Text(context.state.name).font(.system(size: 16, weight: .bold, design: .rounded)).lineLimit(1)
                        LiveWords(state: context.state, breakTime: context.isStale)
                    }
                    .padding(.trailing, 6)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    LiveButtons(state: context.state).padding(.top, 6)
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
