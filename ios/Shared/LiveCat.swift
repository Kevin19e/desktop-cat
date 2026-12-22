import ActivityKit
import AppIntents

enum Mood: String, Codable {
    case sitting, happy, eating, sleeping

    var pose: (sheet: String, index: Int) {
        switch self {
        case .sitting: ("sit", 0)
        case .happy: ("happy", 2)
        case .eating: ("happy", 1)
        case .sleeping: ("sleep", 2)
        }
    }

    var symbol: String {
        switch self {
        case .sitting: "pawprint.fill"
        case .happy: "heart.fill"
        case .eating: "fork.knife"
        case .sleeping: "moon.zzz.fill"
        }
    }

    var words: String {
        switch self {
        case .sitting: "Keeping you company"
        case .happy: "Purrrr"
        case .eating: "Crunch, crunch"
        case .sleeping: "Fast asleep"
        }
    }
}

/// The cat on the Lock Screen and in the Dynamic Island.
struct CatAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var cat: CatKind
        var name: String
        var mood = Mood.sitting
        /// The focus timer, if it runs.
        var focusUntil: Date?
    }
}

enum LiveCat {
    static var current: Activity<CatAttributes>? {
        Activity<CatAttributes>.activities.first { $0.activityState == .active || $0.activityState == .stale }
    }

    static func start(_ state: CatAttributes.ContentState) throws {
        guard current == nil else { return }
        _ = try Activity.request(attributes: CatAttributes(), content: content(state))
    }

    static func stop() async {
        for activity in Activity<CatAttributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
    }

    static func change(_ edit: (inout CatAttributes.ContentState) -> Void) async {
        guard let activity = current else { return }
        var state = activity.content.state
        edit(&state)
        await activity.update(content(state))
    }

    /// The app may be closed when the focus time is over; "stale" then tells the widget to say so.
    private static func content(_ state: CatAttributes.ContentState) -> ActivityContent<CatAttributes.ContentState> {
        ActivityContent(state: state, staleDate: state.focusUntil)
    }

    /// It goes on napping while you focus.
    static var resting: Mood {
        (current?.content.state.focusUntil ?? .distantPast) > .now ? .sleeping : .sitting
    }

    /// Shows each mood in turn, unless something else happens in between.
    static func act(_ steps: [(mood: Mood, seconds: Double)]) async {
        guard let activity = current else { return }
        for (i, step) in steps.enumerated() {
            if i > 0 && activity.content.state.mood != steps[i - 1].mood { return }
            await change { $0.mood = step.mood }
            if step.seconds > 0 { try? await Task.sleep(for: .seconds(step.seconds)) }
        }
    }
}

/// The buttons under the cat. The system runs these inside the app, without opening it.
struct PetLiveCat: LiveActivityIntent {
    static let title: LocalizedStringResource = "Pet the cat"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        await LiveCat.act([(.happy, 5), (LiveCat.resting, 0)])
        return .result()
    }
}

struct FeedLiveCat: LiveActivityIntent {
    static let title: LocalizedStringResource = "Feed the cat"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        await LiveCat.act([(.eating, 5), (.happy, 3), (LiveCat.resting, 0)])
        return .result()
    }
}

struct RestLiveCat: LiveActivityIntent {
    static let title: LocalizedStringResource = "Let the cat sleep, or wake it"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        let asleep = LiveCat.current?.content.state.mood == .sleeping
        await LiveCat.act([(asleep ? .sitting : .sleeping, 0)])
        return .result()
    }
}
