/// What makes each cat different. Mirrors desktop_cat/personality.py.
struct Personality {
    var likes: [String: Double] = [:]   // multipliers for the weights in CatBrain (missing = 1)
    var pace = 1.0                      // how long it stays with one thing (below 1 = restless)
    var sleepy = 1.0                    // how fast it gets tired
    var nap = 1.0                       // how long naps last
    var chatty = 0.03                   // chance of a little meow when it picks something to do
    var curious = 0.0                   // chance of a "?" while looking around
    var patience = 99                   // pets in a row before it has had enough
}

extension CatKind {
    var personality: Personality {
        switch self {
        case .tabby:
            Personality(likes: ["look": 2.5, "walk": 1.3], curious: 0.5)
        case .orange:
            Personality(likes: ["run": 5, "play": 3, "jump": 4, "sit": 0.5], pace: 0.6, sleepy: 0.7, nap: 0.7)
        case .tuxedo:
            Personality(likes: ["sit": 2.5, "run": 0.15, "jump": 0.3, "play": 0.4], pace: 1.4, patience: 4)
        case .siamese:
            Personality(likes: ["look": 1.5, "walk": 1.2], chatty: 0.4)
        case .fluffy:
            Personality(likes: ["walk": 0.6, "run": 0.3, "jump": 0.4], pace: 1.5, sleepy: 2.5, nap: 1.6)
        }
    }
}
