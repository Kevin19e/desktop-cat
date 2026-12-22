/// Which sprite frames, in what order, for how long. Mirrors desktop_cat/animation.py.
struct AnimSpec {
    let sheet: String
    let frames: [Int]
    let seconds: [Double]
    var loop = true
    var loopFrom = 0

    static func even(_ sheet: String, _ count: Int, _ seconds: Double) -> AnimSpec {
        AnimSpec(sheet: sheet, frames: Array(0..<count), seconds: Array(repeating: seconds, count: count))
    }

    static let all: [String: AnimSpec] = [
        "idle": AnimSpec(sheet: "idle", frames: [0, 1, 0, 2, 3, 2], seconds: [0.9, 0.18, 0.7, 0.8, 0.8, 0.5]),
        "sit": AnimSpec(sheet: "sit", frames: [0, 1, 2, 1], seconds: [1.1, 0.9, 1.4, 0.7]),
        "look": AnimSpec(sheet: "look_around", frames: [0, 1, 2, 3], seconds: [0.7, 0.7, 0.8, 1.0], loop: false),
        "walk": even("walk", 6, 0.11),
        "run": even("run", 6, 0.07),
        "sleep": AnimSpec(sheet: "sleep", frames: [0, 1, 2, 3, 2], seconds: [1.4, 1.0, 1.0, 1.2, 1.0], loopFrom: 1),
        "wake": AnimSpec(sheet: "wake", frames: [0, 1, 2, 3], seconds: [0.5, 0.5, 0.9, 0.6], loop: false),
        "play": AnimSpec(sheet: "play", frames: [0, 1, 2, 3], seconds: [0.22, 0.22, 0.22, 0.3]),
        "happy": AnimSpec(sheet: "happy", frames: [0, 1, 2, 3, 2, 1], seconds: [0.4, 0.35, 0.35, 0.5, 0.35, 0.35]),
        "carry": AnimSpec(sheet: "carry", frames: [0, 1], seconds: [0.45, 0.45]),
    ]
}

struct Animator {
    private var spec = AnimSpec.all["idle"]!
    private var pos = 0
    private var elapsed = 0.0
    private var held: (sheet: String, index: Int)?
    private(set) var finished = false

    mutating func play(_ name: String) {
        spec = AnimSpec.all[name]!
        pos = 0
        elapsed = 0
        finished = false
        held = nil
    }

    /// Hold one frame (jumping and falling).
    mutating func show(_ sheet: String, _ index: Int) {
        held = (sheet, index)
        finished = true
    }

    mutating func update(_ dt: Double) {
        if held != nil || finished { return }
        elapsed += dt
        while elapsed >= spec.seconds[pos] {
            elapsed -= spec.seconds[pos]
            if pos + 1 < spec.frames.count {
                pos += 1
            } else if spec.loop {
                pos = spec.loopFrom
            } else {
                finished = true
                return
            }
        }
    }

    var sheet: String { held?.sheet ?? spec.sheet }
    var index: Int { held?.index ?? spec.frames[pos] }
}
