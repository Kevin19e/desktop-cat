import SwiftUI

/// Connects the cat's brain to the screen: time, pictures, sounds and floating hearts.
final class CatEngine: ObservableObject {
    /// For VoiceOver and for the Sleep button.
    @Published private(set) var doing = CatBrain.State.idle

    private(set) var cat: CatKind
    let brain: CatBrain
    private var sprites: Sprites
    private let sounds: Sounds?
    private var bits: [Bit] = []
    private var last: Date?
    private var world = World(right: 390, floor: 300)

    private let heart = Pictures.prop("heart")
    private let sparkle = Pictures.prop("sparkle")
    private let bowl = Pictures.prop("food_bowl")

    private struct Bit {
        let kind: String
        var x: Double
        var y: Double
        let vx: Double
        let vy: Double
        let life: Double
        var age = 0.0
        let phase = Double.random(in: 0..<6.28)
    }

    init(_ cat: CatKind, silent: Bool = false) {
        sounds = silent ? nil : Sounds()
        self.cat = cat
        brain = CatBrain(cat.personality)
        sprites = Sprites(cat)
    }

    func change(to cat: CatKind) {
        guard cat != self.cat else { return }
        self.cat = cat
        brain.personality = cat.personality
        sprites = Sprites(cat)
        brain.welcomeBack()
    }

    // MARK: Time

    func step(_ now: Date, room: CGSize, size: Double, wander: Bool, sound: Bool) {
        let hour = Calendar.current.component(.hour, from: now)
        world = World(right: room.width, floor: room.height * Room.feet, unit: size, wander: wander, night: hour >= 23 || hour < 6)
        guard let last else {                              // first picture: sit in the middle and say hello
            self.last = now
            brain.place(room.width / 2, world.floor)
            brain.welcomeBack()
            return
        }
        let dt = min(now.timeIntervalSince(last), 0.25)
        self.last = now
        if dt <= 0 { return }
        brain.update(dt, world)
        for name in brain.takeSounds() where sound { sounds?.play(name) }
        for kind in brain.takeEffects() { spawn(kind) }
        for i in bits.indices {
            bits[i].age += dt
            bits[i].x += bits[i].vx * dt
            bits[i].y += bits[i].vy * dt
        }
        bits.removeAll { $0.age >= $0.life }
        if doing != brain.state {
            let state = brain.state
            DispatchQueue.main.async { self.doing = state }    // not while the picture is being drawn
        }
    }

    private func spawn(_ kind: String) {
        if bits.count >= 20 { return }
        let u = world.unit
        let side = brain.facing
        let ears = brain.y + sprites.box(brain.anim.sheet, brain.anim.index).minY * u
        let x = brain.x + side * 20 * u
        let y = ears - 6 * u
        func spread(_ by: Double) -> Double { .random(in: -by...by) * u }
        switch kind {
        case "heart": bits.append(Bit(kind: kind, x: x + spread(14), y: y, vx: spread(6), vy: -32 * u, life: 1.6))
        case "sparkle": bits.append(Bit(kind: kind, x: x + spread(24), y: y + spread(10), vx: 0, vy: -12 * u, life: 1.1))
        case "zzz": bits.append(Bit(kind: "z", x: brain.x + side * 38 * u, y: ears + 4 * u, vx: side * 9 * u, vy: -16 * u, life: 2.6))
        case "mew", "hmph": bits.append(Bit(kind: kind + "!", x: x, y: y - 10 * u, vx: 0, vy: -5 * u, life: 1.8))
        default: bits.append(Bit(kind: kind, x: x, y: y - 6 * u, vx: 0, vy: -12 * u, life: 1.4))      // "?" and "!"
        }
    }

    // MARK: Touch

    /// Is this point on the cat (or very near it)?
    func touches(_ point: CGPoint) -> Bool {
        var box = sprites.box(brain.anim.sheet, brain.anim.index)
        if brain.facing < 0 { box.origin.x = -box.maxX }
        let u = world.unit
        return CGRect(x: brain.x + box.minX * u, y: brain.y + box.minY * u, width: box.width * u, height: box.height * u)
            .insetBy(dx: -14, dy: -14).contains(point)
    }

    func carry(to point: CGPoint) {
        if brain.state != .carry { brain.pickUp() }
        brain.carry(to: point.x, point.y + sprites.gripHeight * world.unit)
    }

    /// Runs a command; true if the cat did it (a sleeping cat wakes up first, a fed-up one refuses).
    func ask(_ command: (CatBrain) -> Void, for wanted: CatBrain.State) -> Bool {
        command(brain)
        return brain.state == wanted || brain.state == .wake
    }

    func letGo(_ speed: CGSize) { brain.letGo(speed.width, speed.height, world) }

    // MARK: Drawing

    func draw(_ context: GraphicsContext) {
        let u = world.unit
        let air = max(0, world.floor - brain.y)
        let shade = 48 * u * max(0.45, 1 - air / 400)
        context.fill(Path(ellipseIn: CGRect(x: brain.x - shade, y: world.floor - 5 * u, width: 2 * shade, height: 11 * u)),
                     with: .color(.black.opacity(0.22 * max(0.3, 1 - air / 300))))

        var flipped = context
        flipped.translateBy(x: brain.x, y: brain.y)
        flipped.scaleBy(x: brain.facing * u, y: u)
        flipped.draw(Image(uiImage: sprites.image(brain.anim.sheet, brain.anim.index)), in: sprites.frame)

        if brain.showBowl {
            picture(context, bowl, brain.x + brain.facing * 78 * u, brain.y - bowl.size.height * 0.3 * u, 0.6)
        }
        for bit in bits {
            let t = bit.age / bit.life
            var fading = context
            fading.opacity = min(1, (1 - t) / 0.4)
            switch bit.kind {
            case "heart": picture(fading, heart, bit.x + sin(bit.age * 4 + bit.phase) * 4 * u, bit.y, 0.5)
            case "sparkle": picture(fading, sparkle, bit.x, bit.y, 0.5 + 0.12 * sin(bit.age * 9 + bit.phase))
            case "z": word(fading, bit, (15 + 10 * t) * u)
            case "?", "!": word(fading, bit, 26 * u)
            default: word(fading, bit, 19 * u * min(1, 0.5 + bit.age * 4))
            }
        }
    }

    /// The same picture without SwiftUI: that also works while another app is in front (the floating window).
    func drawPlain() {
        guard let context = UIGraphicsGetCurrentContext() else { return }
        let u = world.unit
        let air = max(0, world.floor - brain.y)
        let shade = 48 * u * max(0.45, 1 - air / 400)
        context.setFillColor(UIColor.black.withAlphaComponent(0.22 * max(0.3, 1 - air / 300)).cgColor)
        context.fillEllipse(in: CGRect(x: brain.x - shade, y: world.floor - 5 * u, width: 2 * shade, height: 11 * u))

        context.saveGState()
        context.translateBy(x: brain.x, y: brain.y)
        context.scaleBy(x: brain.facing * u, y: u)
        sprites.image(brain.anim.sheet, brain.anim.index).draw(in: sprites.frame)
        context.restoreGState()

        for bit in bits {
            let opacity = min(1, (1 - bit.age / bit.life) / 0.4)
            if bit.kind == "heart" || bit.kind == "sparkle" {
                let image = bit.kind == "heart" ? heart : sparkle
                let w = image.size.width * 0.5 * u, h = image.size.height * 0.5 * u
                let sway = bit.kind == "heart" ? sin(bit.age * 4 + bit.phase) * 4 * u : 0
                image.draw(in: CGRect(x: bit.x + sway - w / 2, y: bit.y - h / 2, width: w, height: h), blendMode: .normal, alpha: opacity)
            } else {
                let word = NSAttributedString(string: bit.kind, attributes: [
                    .font: UIFont.systemFont(ofSize: 20 * u, weight: .heavy),
                    .foregroundColor: UIColor.white.withAlphaComponent(opacity),
                    .strokeColor: UIColor(Color(hex: 0x32283C)).withAlphaComponent(opacity),
                    .strokeWidth: -12,
                ])
                let size = word.size()
                word.draw(at: CGPoint(x: bit.x - size.width / 2, y: bit.y - size.height / 2))
            }
        }
    }

    private func picture(_ context: GraphicsContext, _ image: UIImage, _ x: Double, _ y: Double, _ scale: Double) {
        let w = image.size.width * scale * world.unit, h = image.size.height * scale * world.unit
        context.draw(Image(uiImage: image), in: CGRect(x: x - w / 2, y: y - h / 2, width: w, height: h))
    }

    private func word(_ context: GraphicsContext, _ bit: Bit, _ size: Double) {
        let text = Text(bit.kind).font(.system(size: size, weight: .heavy, design: .rounded))
        let edge = context.resolve(text.foregroundColor(Color(hex: 0x32283C)))
        for i in 0..<8 {
            let angle = Double(i) * .pi / 4
            context.draw(edge, at: CGPoint(x: bit.x + cos(angle) * size / 9, y: bit.y + sin(angle) * size / 9))
        }
        context.draw(text.foregroundColor(Color(hex: bit.kind == "!" ? 0xFFD640 : 0xFAF6FF)), at: CGPoint(x: bit.x, y: bit.y))
    }
}
