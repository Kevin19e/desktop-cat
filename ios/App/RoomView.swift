import SwiftUI

/// The room with the living cat: tap to pet, drag to carry, tap the floor to call it.
struct RoomView: View {
    @ObservedObject var engine: CatEngine
    let size: Double
    let wander: Bool
    let sound: Bool
    let paused: Bool
    let name: String
    let pet: () -> Void

    @State private var onCat: Bool?
    @State private var carrying = false

    var body: some View {
        ZStack {
            TimelineView(.everyMinute) { time in
                Room(hour: Calendar.current.component(.hour, from: time.date))
            }
            TimelineView(.animation(minimumInterval: 1 / 30, paused: paused)) { time in
                Canvas { context, room in
                    engine.step(time.date, room: room, size: size, wander: wander, sound: sound)
                    engine.draw(context)
                }
            }
        }
        .contentShape(Rectangle())
        .gesture(
            DragGesture(minimumDistance: 0)
                .onChanged { touch in
                    let started = onCat ?? engine.touches(touch.startLocation)
                    onCat = started
                    if started && (carrying || hypot(touch.translation.width, touch.translation.height) > 8) {
                        carrying = true
                        engine.carry(to: touch.location)
                    }
                }
                .onEnded { touch in
                    if carrying {
                        engine.letGo(touch.velocity)
                    } else if onCat == true {
                        pet()
                        UIImpactFeedbackGenerator(style: .soft).impactOccurred()
                    } else {
                        engine.brain.come(to: touch.location.x)
                    }
                    onCat = nil
                    carrying = false
                }
        )
        .accessibilityElement()
        .accessibilityIdentifier("room")
        .accessibilityLabel("Your cat, \(name)")
        .accessibilityValue(engine.doing.spoken)
        .accessibilityHint("Pets the cat")
        .accessibilityAction { pet() }
    }
}

extension CatBrain.State {
    var spoken: String {
        switch self {
        case .idle: "standing"
        case .sit: "sitting"
        case .look: "looking around"
        case .walk: "walking"
        case .run: "running"
        case .sleep: "sleeping"
        case .wake: "waking up"
        case .happy: "purring"
        case .eat: "eating"
        case .play: "playing"
        case .jump: "jumping"
        case .carry: "being carried"
        case .fall: "falling"
        case .land: "landing"
        }
    }
}
