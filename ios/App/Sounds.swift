import AVFoundation

/// Little meows. They follow the silent switch and never stop your music.
final class Sounds {
    private var players: [String: AVAudioPlayer] = [:]

    init() {
        try? AVAudioSession.sharedInstance().setCategory(.ambient, options: .mixWithOthers)
        for name in ["chirp", "crunch", "hop", "meow", "mew", "purr"] {
            players[name] = try? AVAudioPlayer(contentsOf: URL(fileURLWithPath: Bundle.main.bundlePath + "/raw/\(name).wav"))
        }
    }

    func play(_ name: String) {
        guard let player = players[name] else { return }
        player.currentTime = 0
        player.play()
    }
}
