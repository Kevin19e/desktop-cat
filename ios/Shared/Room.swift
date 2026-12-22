import SwiftUI

extension Color {
    init(hex: UInt32) {
        self.init(red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255)
    }

    static let night = Color(hex: 0x1C1829)
    static let card = Color(hex: 0x2A2540)
    static let chosen = Color(hex: 0x352D55)
    static let accent = Color(hex: 0x8C64FF)
    static let soft = Color(hex: 0xB9B0D6)
}

/// The cat's room. The window shows the real time of day. Also the background of the widgets.
struct Room: View {
    static let feet = 0.89                  // where the cat stands, as a part of the height

    var hour = Calendar.current.component(.hour, from: .now)
    /// Widgets have less space: no picture, no plant.
    var small = false

    private enum Sky { case day, dusk, night }
    private var sky: Sky {
        switch hour {
        case 7..<17: .day
        case 5..<7, 17..<20: .dusk
        default: .night
        }
    }

    var body: some View {
        Canvas { context, size in
            let w = size.width, h = size.height
            let floorTop = h * 0.76
            let dark = sky == .night

            // wall
            context.fill(Path(CGRect(x: 0, y: 0, width: w, height: floorTop)), with: .linearGradient(
                Gradient(colors: dark ? [Color(hex: 0x3B3163), Color(hex: 0x4C4079)] : [Color(hex: 0x6C5AA6), Color(hex: 0x8873C4)]),
                startPoint: .zero, endPoint: CGPoint(x: 0, y: floorTop)))
            let stripe = max(w / 14, 22)
            for i in stride(from: 0, to: Int(w / stripe) + 1, by: 2) {
                context.fill(Path(CGRect(x: Double(i) * stripe, y: 0, width: stripe, height: floorTop)),
                             with: .color(.white.opacity(0.03)))
            }

            // floor
            context.fill(Path(CGRect(x: 0, y: floorTop, width: w, height: h - floorTop)), with: .linearGradient(
                Gradient(colors: dark ? [Color(hex: 0x5A3B35), Color(hex: 0x452C2B)] : [Color(hex: 0x9A6A4F), Color(hex: 0x7C5140)]),
                startPoint: CGPoint(x: 0, y: floorTop), endPoint: CGPoint(x: 0, y: h)))
            for i in 1..<4 {
                let y = floorTop + (h - floorTop) * pow(Double(i) / 4, 1.4)
                context.fill(Path(CGRect(x: 0, y: y, width: w, height: 1.5)), with: .color(.black.opacity(0.14)))
            }
            context.fill(Path(CGRect(x: 0, y: floorTop - 7, width: w, height: 7)),
                         with: .color(Color(hex: dark ? 0x9C8FBE : 0xE9E0F6)))

            // rug
            let rug = CGRect(x: w * 0.14, y: h * Self.feet - h * 0.055, width: w * 0.72, height: h * 0.11)
            context.fill(Path(ellipseIn: rug), with: .color(Color(hex: dark ? 0x7C3F63 : 0xB75C84)))
            context.stroke(Path(ellipseIn: rug.insetBy(dx: rug.width * 0.06, dy: rug.height * 0.12)),
                           with: .color(.white.opacity(0.28)), lineWidth: 2)

            // window
            let side = small ? min(w * 0.3, h * 0.42) : min(w * 0.36, floorTop * 0.44)
            let glass = small
                ? CGRect(x: w - side - w * 0.08, y: h * 0.09, width: side, height: side)
                : CGRect(x: w * 0.1, y: floorTop * 0.36, width: side, height: side * 1.15)
            window(context, glass)

            if !small {
                picture(context, CGRect(x: w * 0.6, y: floorTop * 0.44, width: w * 0.2, height: w * 0.155))
                plant(context, CGPoint(x: w * 0.9, y: floorTop + 8), size: min(floorTop * 0.3, 96), dark: dark)
            }
        }
        .accessibilityHidden(true)
    }

    private func window(_ base: GraphicsContext, _ glass: CGRect) {
        let corner = glass.width * 0.07
        base.fill(Path(roundedRect: glass.insetBy(dx: -6, dy: -6), cornerRadius: corner + 5), with: .color(Color(hex: 0xEFE8FA)))
        var context = base
        context.clip(to: Path(roundedRect: glass, cornerRadius: corner))
        let colors: [Color] = switch sky {
        case .day: [Color(hex: 0x6DB9F2), Color(hex: 0xCBEBFF)]
        case .dusk: [Color(hex: 0x5B4B9A), Color(hex: 0xF7A072)]
        case .night: [Color(hex: 0x0E1233), Color(hex: 0x2B2F66)]
        }
        context.fill(Path(glass), with: .linearGradient(
            Gradient(colors: colors), startPoint: glass.origin, endPoint: CGPoint(x: glass.minX, y: glass.maxY)))
        func circle(_ x: Double, _ y: Double, _ r: Double, _ color: Color) {
            context.fill(Path(ellipseIn: CGRect(x: glass.minX + (x - r) * glass.width, y: glass.minY + y * glass.height - r * glass.width,
                                                width: 2 * r * glass.width, height: 2 * r * glass.width)), with: .color(color))
        }
        switch sky {
        case .day:
            circle(0.74, 0.26, 0.12, Color(hex: 0xFFE27A))
            for (x, r) in [(0.2, 0.08), (0.31, 0.11), (0.43, 0.08)] { circle(x, 0.42, r, .white.opacity(0.9)) }
        case .dusk:
            circle(0.68, 0.66, 0.15, Color(hex: 0xFFD08A))
        case .night:
            circle(0.7, 0.28, 0.12, Color(hex: 0xF6EFC8))
            circle(0.64, 0.25, 0.1, Color(hex: 0x141940))
            for (x, y) in [(0.15, 0.2), (0.34, 0.36), (0.2, 0.56), (0.46, 0.14), (0.85, 0.52), (0.4, 0.62)] {
                circle(x, y, 0.014, .white.opacity(0.9))
            }
        }
        let hill = sky == .night ? Color(hex: 0x1A2A3E) : sky == .dusk ? Color(hex: 0x54497A) : Color(hex: 0x79C47C)
        context.fill(Path(ellipseIn: CGRect(x: glass.minX - glass.width * 0.3, y: glass.minY + glass.height * 0.8,
                                            width: glass.width * 1.1, height: glass.height * 0.6)), with: .color(hill))
        context.fill(Path(ellipseIn: CGRect(x: glass.minX + glass.width * 0.4, y: glass.minY + glass.height * 0.86,
                                            width: glass.width, height: glass.height * 0.5)), with: .color(hill.opacity(0.85)))
        let bar = Color(hex: 0xEFE8FA)
        context.fill(Path(CGRect(x: glass.midX - 2, y: glass.minY, width: 4, height: glass.height)), with: .color(bar))
        context.fill(Path(CGRect(x: glass.minX, y: glass.midY - 2, width: glass.width, height: 4)), with: .color(bar))
        base.fill(Path(roundedRect: CGRect(x: glass.minX - 11, y: glass.maxY + 5, width: glass.width + 22, height: 7), cornerRadius: 3),
                  with: .color(bar))
    }

    private func picture(_ context: GraphicsContext, _ frame: CGRect) {
        context.fill(Path(roundedRect: frame.insetBy(dx: -5, dy: -5), cornerRadius: 4), with: .color(Color(hex: 0xB98352)))
        context.fill(Path(frame), with: .color(Color(hex: 0xF4ECDD)))
        let fish = Pictures.prop("fish")
        let width = frame.width * 0.7
        let height = width * fish.size.height / max(fish.size.width, 1)
        context.draw(Image(uiImage: fish), in: CGRect(x: frame.midX - width / 2, y: frame.midY - height / 2, width: width, height: height))
    }

    private func plant(_ context: GraphicsContext, _ foot: CGPoint, size: Double, dark: Bool) {
        let green = Color(hex: dark ? 0x3E7A5C : 0x5DB07F)
        for angle in [-52.0, -26, 0, 26, 52] {
            var leaf = context
            leaf.translateBy(x: foot.x, y: foot.y - size * 0.34)
            leaf.rotate(by: .degrees(angle))
            let length = size * (0.7 - abs(angle) / 260)
            leaf.fill(Path(ellipseIn: CGRect(x: -size * 0.075, y: -length, width: size * 0.15, height: length)),
                      with: .color(green.opacity(angle == 0 ? 1 : 0.88)))
        }
        var pot = Path()
        pot.move(to: CGPoint(x: foot.x - size * 0.21, y: foot.y - size * 0.38))
        pot.addLine(to: CGPoint(x: foot.x + size * 0.21, y: foot.y - size * 0.38))
        pot.addLine(to: CGPoint(x: foot.x + size * 0.15, y: foot.y))
        pot.addLine(to: CGPoint(x: foot.x - size * 0.15, y: foot.y))
        pot.closeSubpath()
        context.fill(pot, with: .color(Color(hex: dark ? 0xA8604A : 0xD98262)))
    }
}
