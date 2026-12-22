import Foundation

/// A cat's name and how good friends you are. Mirrors desktop_cat/friendship.py.
struct Friend: Codable, Equatable {
    var name = ""
    var points = 0
    var day = ""
    var today = 0

    static let levels: [(needed: Int, title: String)] = [
        (0, "New friends"), (30, "Good friends"), (100, "Close friends"), (250, "Best friends"), (600, "Inseparable"),
    ]
    static let points = ["pet": 1, "feed": 3, "play": 2, "focus": 10]
    static let perDay = 40                  // friendship takes time, not a hundred taps

    var level: Int { Self.levels.lastIndex { points >= $0.needed } ?? 0 }
    var title: String { Self.levels[level].title }
    /// Chance that the cat shows you a heart by itself.
    var affection: Double { 0.06 * Double(level) }

    /// You did something nice. True = you just became better friends.
    mutating func add(_ what: String, on newDay: String) -> Bool {
        if newDay != day {
            day = newDay
            today = 0
        }
        let before = level
        let gained = min(Self.points[what] ?? 0, Self.perDay - today)
        today += gained
        points += gained
        return level > before
    }

    static func clean(_ name: String) -> String {
        String(name.split(whereSeparator: \.isWhitespace).joined(separator: " ").prefix(20)).trimmingCharacters(in: .whitespaces)
    }
}

/// All cats' names and friendships, kept on this iPhone only.
final class Friends: ObservableObject {
    @Published private var all: [String: Friend] {
        didSet { UserDefaults.standard.set(try? JSONEncoder().encode(all), forKey: "friends") }
    }

    init() {
        let saved = UserDefaults.standard.data(forKey: "friends")
        all = saved.flatMap { try? JSONDecoder().decode([String: Friend].self, from: $0) } ?? [:]
    }

    subscript(cat: CatKind) -> Friend {
        get { all[cat.rawValue] ?? Friend() }
        set { all[cat.rawValue] = newValue }
    }

    func name(_ cat: CatKind) -> String { self[cat].name.isEmpty ? cat.name : self[cat].name }
}
