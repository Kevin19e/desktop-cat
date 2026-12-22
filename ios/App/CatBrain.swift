import Foundation

/// The room as the cat sees it, in points. `unit` = points per cat-unit (the cat's size).
struct World {
    var left = 0.0
    var top = 0.0
    var right: Double
    var floor: Double
    var unit = 1.0
    var wander = true
    var night = false
}

/// What the cat does: a state machine without any drawing, so it can be unit tested.
/// A port of desktop_cat/behavior.py. (x, y) is where the cat's feet are.
final class CatBrain {
    enum State: String { case idle, sit, look, walk, run, sleep, wake, happy, eat, play, jump, carry, fall, land }

    static let halfWidth = 60.0
    private static let walkSpeed = 55.0
    private static let runSpeed = 190.0
    private static let gravity = 2400.0
    private static let jumpHeight = 70.0
    private static let tired = 0.35
    private static let weights: [(name: String, weight: Double)] = [
        ("idle", 3), ("sit", 2), ("look", 1), ("walk", 2), ("run", 0.3), ("play", 0.4), ("jump", 0.2),
    ]

    var personality: Personality
    private(set) var x = 0.0
    private(set) var y = 0.0
    private(set) var facing = 1.0
    private(set) var state = State.idle
    private(set) var showBowl = false
    private(set) var anim = Animator()
    /// Chance of a heart by itself (good friends).
    var affection = 0.0
    /// You are working: it naps next to you.
    private(set) var focusing = false

    /// Sounds ("meow", ...) and effects ("heart", "zzz", ...) to show, oldest first.
    private(set) var sounds: [String] = []
    private(set) var effects: [String] = []

    private let random: () -> Double        // 0 ..< 1
    private var vx = 0.0
    private var vy = 0.0
    private var timer = 0.0
    private var duration = 3.0
    private var effectTimer = 0.0
    private var target = 0.0
    private var greetOnArrival = false
    private var afterWake: (() -> Void)?
    private var jumpPhase = 0
    private var jumpBase = 0.0
    private var tiredness = 0.0
    private var spirits = 1.0               // 1 = just met you (lively) .. 0 = settled in
    private var petsInARow = 0
    private var world: World?

    init(_ personality: Personality = Personality(), random: @escaping () -> Double = { .random(in: 0..<1) }) {
        self.personality = personality
        self.random = random
        enter(.idle, "idle", 3)
    }

    var sleeping: Bool { state == .sleep }
    private var busy: Bool { state == .carry || state == .fall }

    func place(_ x: Double, _ y: Double) {
        self.x = x
        self.y = y
    }

    func takeSounds() -> [String] { defer { sounds = [] }; return sounds }
    func takeEffects() -> [String] { defer { effects = [] }; return effects }

    private func enter(_ next: State, _ animation: String?, _ seconds: Double = .infinity) {
        state = next
        timer = 0
        effectTimer = 0
        duration = seconds
        greetOnArrival = false
        if let animation { anim.play(animation) }
    }

    private func between(_ lo: Double, _ hi: Double) -> Double { lo + random() * (hi - lo) }

    // MARK: Commands

    /// Runs `action` now, or after waking up.
    private func whenAwake(_ action: @escaping () -> Void) {
        if busy { return }
        if state == .sleep || state == .wake {
            afterWake = action
            wakeUp()
        } else {
            action()
        }
    }

    func pet() {
        whenAwake { [unowned self] in
            petsInARow += 1
            if petsInARow > personality.patience {
                petsInARow = 0
                showBowl = false
                enter(.look, "look")
                effects.append("hmph")
                return
            }
            if state == .happy {
                duration += 1.5
            } else {
                showBowl = false
                enter(.happy, "happy", 3.5)
                sounds.append("purr")
            }
            effects.append("heart")
        }
    }

    func feed() {
        whenAwake { [unowned self] in
            if let w = world {                             // turn around if there is no room for the bowl
                let bowl = x + facing * 105 * w.unit
                if bowl < w.left || bowl > w.right { facing = -facing }
            }
            enter(.eat, "happy", 4.5)
            showBowl = true
            sounds.append("meow")
        }
    }

    func play() {
        whenAwake { [unowned self] in
            showBowl = false
            enter(.play, "play", between(4, 6))
            sounds.append("chirp")
        }
    }

    /// You tapped the floor: come and look.
    func come(to x: Double) {
        guard let w = world, !busy, ![.sleep, .wake, .jump].contains(state) else { return }
        let (lo, hi) = limits(w)
        let goal = min(max(x, lo), hi)
        showBowl = false
        walk(to: goal, running: abs(goal - self.x) > 160 * w.unit)
    }

    /// Stop here (Stay was chosen).
    func stay() {
        if state == .walk || state == .run { enter(.sit, "sit", between(5, 9)) }
    }

    /// Go for a walk now (Walk was chosen).
    func stroll() {
        if let w = world, [.idle, .sit, .look].contains(state) { start("walk", w) }
    }

    func startFocus() {
        focusing = true
        afterWake = nil
        sleep()                                            // if it is busy, it lies down afterwards
    }

    func stopFocus(greeting: Bool = true) {
        focusing = false
        if state == .sleep {
            afterWake = greeting ? { [unowned self] in greet() } : nil
            wakeUp()
        } else if greeting {
            welcomeBack()
        }
    }

    /// You just became better friends.
    func celebrate() { effects += ["heart", "sparkle", "heart"] }

    func sleep() { goToSleep(.infinity) }

    private func goToSleep(_ seconds: Double) {
        if busy || state == .sleep { return }
        showBowl = false
        enter(.sleep, "sleep", seconds)
    }

    func wakeUp(quiet: Bool = false) {
        guard state == .sleep else { return }
        enter(.wake, "wake")
        if !quiet { sounds.append("meow") }
    }

    /// You are back after a while.
    func welcomeBack() {
        if focusing { return }
        spirits = 1
        switch state {
        case .sleep:
            afterWake = { [unowned self] in greet() }
            wakeUp(quiet: true)
        case .carry, .fall, .wake:
            break
        default:
            greet()
        }
    }

    private func greet() {
        if let w = world, w.wander {                       // come to where you will see it
            let middle = (w.left + w.right) / 2
            if abs(middle - x) > 90 * w.unit {
                walk(to: middle, running: true)
                greetOnArrival = true
                return
            }
        }
        sayHello()
    }

    private func sayHello() {
        enter(.happy, "happy", 3)
        effects += ["heart", "mew"]
        sounds.append("mew")
    }

    private func jump() {
        vx = facing * (state == .walk || state == .run ? 90 : 25)
        jumpBase = y
        jumpPhase = 0
        enter(.jump, nil)
        anim.show("jump", 0)
    }

    func pickUp() {
        showBowl = false
        afterWake = nil
        enter(.carry, "carry")
        sounds.append("mew")
    }

    func carry(to x: Double, _ y: Double) {
        if state == .carry { place(x, y) }
    }

    /// Let go with this finger speed, in points per second.
    func letGo(_ speedX: Double, _ speedY: Double, _ w: World) {
        guard state == .carry else { return }
        if y < w.floor - 1 {
            fall()
            vx = min(max(speedX.isFinite ? speedX : 0, -900 * w.unit), 900 * w.unit) * 0.6
            vy = min(max(speedY.isFinite ? speedY : 0, -900 * w.unit), 300 * w.unit) * 0.6
        } else {
            land()
        }
    }

    // MARK: Update

    func update(_ seconds: Double, _ w: World) {
        let dt = min(max(seconds, 0), 0.25)
        world = w
        if !x.isFinite || !y.isFinite {                    // never lose the cat, whatever went wrong
            place((w.left + w.right) / 2, w.floor)
            land()
        }
        anim.update(dt)
        timer += dt
        effectTimer += dt
        spirits = max(0, spirits - dt / 240)
        tiredness = state == .sleep
            ? max(0, tiredness - dt / 200)
            : min(1, tiredness + dt * personality.sleepy * (w.night ? 2.5 : 1) / 2700)
        if ![.carry, .fall, .jump].contains(state) && y < w.floor - 1 { fall() }   // the floor moved

        switch state {
        case .idle, .sit, .land:
            if timer >= duration { next(w) }
        case .look:
            if anim.finished { next(w) }
        case .walk, .run:
            tickWalk(dt, w)
        case .sleep:
            if every(1.8) { effects.append("zzz") }
            if timer >= duration { wakeUp(quiet: true) }
        case .wake:
            if anim.finished {
                let action = afterWake
                afterWake = nil
                enter(.idle, "idle", 2)
                action?()
            }
        case .happy:
            if every(0.6) { effects.append("heart") }
            if timer >= duration { start("sit", w) }
        case .eat:
            if every(1.2) { sounds.append("crunch") }
            if timer >= duration {
                showBowl = false
                enter(.happy, "happy", 2)
                effects.append("sparkle")
                sounds.append("purr")
            }
        case .play:
            if every(1.4) { effects.append("sparkle") }
            if timer >= duration { start("sit", w) }
        case .jump:
            tickJump(dt, w)
        case .fall:
            tickFall(dt, w)
        case .carry:
            break                                          // follows the finger
        }
        if state != .carry { clamp(w) }
    }

    private func every(_ seconds: Double) -> Bool {
        if effectTimer < seconds { return false }
        effectTimer = 0
        return true
    }

    private func limits(_ w: World) -> (lo: Double, hi: Double) {
        let half = Self.halfWidth * w.unit
        let middle = (w.left + w.right) / 2
        return w.right - w.left >= 2 * half ? (w.left + half, w.right - half) : (middle, middle)
    }

    private func clamp(_ w: World) {
        let (lo, hi) = limits(w)
        if x < lo || x > hi {
            x = min(max(x, lo), hi)
            if state == .fall { vx = -vx * 0.4 }           // bounce off the side of the screen
        }
        y = state == .fall || state == .jump ? min(y, w.floor) : w.floor
    }

    // MARK: Choosing

    private func next(_ w: World) {
        petsInARow = 0
        if focusing { return sleep() }
        var options = Self.weights
            .filter { w.wander || ["idle", "sit", "look"].contains($0.name) }
            .map { (name: $0.name, weight: $0.weight * (personality.likes[$0.name] ?? 1)) }
        if tiredness > Self.tired { options.append(("sleep", tiredness * 6)) }
        if !w.night && random() < personality.chatty {
            effects.append("mew")
            sounds.append("mew")
        } else if random() < affection {
            effects.append("heart")
        }
        var pick = random() * options.reduce(0) { $0 + $1.weight }
        for option in options {
            pick -= option.weight
            if pick <= 0 { return start(option.name, w) }
        }
        start("idle", w)
    }

    private func start(_ choice: String, _ w: World) {
        let pace = personality.pace * (1 - 0.6 * spirits)  // lively at first, then it settles
        switch choice {
        case "sit":
            enter(.sit, "sit", between(12, 35) * pace)
        case "look":
            enter(.look, "look")
            if random() < personality.curious { effects.append("?") }
        case "walk", "run":
            let (lo, hi) = limits(w)
            let running = choice == "run"
            let far = (running ? between(150, 700) : between(30, 350)) * w.unit
            var side = random() < 0.5 ? 1.0 : -1.0
            if x + side * far < lo || x + side * far > hi { side = -side }
            let goal = min(max(x + side * far, lo), hi)
            if abs(goal - x) < 20 * w.unit { enter(.look, "look") } else { walk(to: goal, running: running) }
        case "play":
            play()
        case "jump":
            jump()
        case "sleep":
            goToSleep(between(240, 600) * personality.nap * (w.night ? 3 : 1))
        default:
            enter(.idle, "idle", between(8, 20) * pace)
        }
    }

    private func walk(to goal: Double, running: Bool) {
        target = goal
        if abs(goal - x) > 1 { facing = goal > x ? 1 : -1 }
        enter(running ? .run : .walk, running ? "run" : "walk")
    }

    // MARK: Moving

    private func tickWalk(_ dt: Double, _ w: World) {
        let step = (state == .run ? Self.runSpeed : Self.walkSpeed) * w.unit * dt
        let (lo, hi) = limits(w)
        target = min(max(target, lo), hi)
        if abs(target - x) > step {
            facing = target > x ? 1 : -1
            x += facing * step
            return
        }
        x = target
        if greetOnArrival {
            sayHello()
        } else if random() < 0.1 {
            jump()
        } else {
            start(["idle", "sit", "look"][Int(random() * 3)], w)
        }
    }

    private func tickJump(_ dt: Double, _ w: World) {
        let s = w.unit
        switch jumpPhase {
        case 0:
            if timer >= 0.12 {                             // crouch
                jumpPhase = 1
                vy = -(2 * Self.gravity * s * Self.jumpHeight * s).squareRoot()
                anim.show("jump", 1)
                sounds.append("hop")
            }
        case 1:
            vy += Self.gravity * s * dt
            x += vx * s * dt
            y += vy * dt
            anim.show("jump", vy < 0 ? 1 : 2)
            if y >= jumpBase {
                y = jumpBase
                jumpPhase = 2
                timer = 0
                anim.show("jump", 3)
            }
        default:
            if timer >= 0.22 { next(w) }
        }
    }

    private func fall() {
        showBowl = false
        enter(.fall, nil)
        anim.show("jump", 1)
        vx = 0
        vy = 0
    }

    private func tickFall(_ dt: Double, _ w: World) {
        vy += Self.gravity * w.unit * dt
        x += vx * dt
        y += vy * dt
        vx *= max(0, 1 - 1.2 * dt)
        anim.show("jump", vy < 0 ? 1 : 2)
        if y >= w.floor {
            let hard = vy > 1400 * w.unit
            y = w.floor
            land()
            if hard { effects.append("!") }
        }
    }

    private func land() {
        vx = 0
        vy = 0
        enter(.land, nil, 0.25)
        anim.show("jump", 3)
    }
}
