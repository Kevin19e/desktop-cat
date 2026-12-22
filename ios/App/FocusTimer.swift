import UserNotifications

/// The cat naps while you work and wakes you for a break, also when the app is closed.
final class FocusTimer: ObservableObject {
    @Published private(set) var until: Date?
    private(set) var minutes = 0
    private let store = UserDefaults.standard

    init() {
        if let saved = store.object(forKey: "focusUntil") as? Date, saved > .now {
            until = saved
            minutes = store.integer(forKey: "focusMinutes")
        }
    }

    func start(_ minutes: Int, name: String) {
        // the tests cannot wait for minutes
        let seconds = store.double(forKey: "testFocus") > 0 ? store.double(forKey: "testFocus") : Double(minutes) * 60
        self.minutes = minutes
        until = .now.addingTimeInterval(seconds)
        store.set(until, forKey: "focusUntil")
        store.set(minutes, forKey: "focusMinutes")

        let note = UNMutableNotificationContent()
        note.title = "Break time!"
        note.body = Self.message(name, minutes)
        note.sound = .default
        let end = until
        Task {
            let center = UNUserNotificationCenter.current()
            guard (try? await center.requestAuthorization(options: [.alert, .sound])) == true,
                  let end, end == self.until, end.timeIntervalSinceNow > 0 else { return }
            let trigger = UNTimeIntervalNotificationTrigger(timeInterval: end.timeIntervalSinceNow, repeats: false)
            try? await center.add(UNNotificationRequest(identifier: "focus", content: note, trigger: trigger))
        }
    }

    func stop() {
        until = nil
        store.removeObject(forKey: "focusUntil")
        UNUserNotificationCenter.current().removePendingNotificationRequests(withIdentifiers: ["focus"])
    }

    static func message(_ name: String, _ minutes: Int) -> String {
        "\(name) napped next to you for \(minutes) minutes. Stretch like a cat and drink some water."
    }
}
