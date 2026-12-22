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
        var mood: Mood
    }
}

enum LiveCat {
    static var current: Activity<CatAttributes>? {
        Activity<CatAttributes>.activities.first { $0.activityState == .active || $0.activityState == .stale }
    }

    static func start(_ cat: CatKind) throws {
        guard current == nil else { return }
        _ = try Activity.request(attributes: CatAttributes(), content: content(cat, .sitting))
    }

    static func stop() async {
        for activity in Activity<CatAttributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
    }

    static func change(cat: CatKind) async {
        guard let activity = current else { return }
        await activity.update(content(cat, activity.content.state.mood))
    }

    private static func content(_ cat: CatKind, _ mood: Mood) -> ActivityContent<CatAttributes.ContentState> {
        ActivityContent(state: .init(cat: cat, mood: mood), staleDate: nil)
    }

    /// Shows each mood in turn, unless something else happens in between.
    static func act(_ steps: [(mood: Mood, seconds: Double)]) async {
        guard let activity = current else { return }
        let cat = activity.content.state.cat
        for (i, step) in steps.enumerated() {
            if i > 0 && activity.content.state.mood != steps[i - 1].mood { return }
            await activity.update(content(cat, step.mood))
            if step.seconds > 0 { try? await Task.sleep(for: .seconds(step.seconds)) }
        }
    }
}

/// The buttons under the cat. The system runs these inside the app, without opening it.
struct PetLiveCat: LiveActivityIntent {
    static let title: LocalizedStringResource = "Pet the cat"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        await LiveCat.act([(.happy, 5), (.sitting, 0)])
        return .result()
    }
}

struct FeedLiveCat: LiveActivityIntent {
    static let title: LocalizedStringResource = "Feed the cat"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        await LiveCat.act([(.eating, 5), (.happy, 3), (.sitting, 0)])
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
