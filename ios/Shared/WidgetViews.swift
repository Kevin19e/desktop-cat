import SwiftUI
import WidgetKit

/// What a widget shows at one moment.
struct Moment: TimelineEntry {
    var date: Date
    var cat: CatKind
    var sheet: String
    var index: Int
    var line: String
    var hearts = false

    static func petted(_ cat: CatKind, _ date: Date) -> Moment {
        Moment(date: date, cat: cat, sheet: "happy", index: 2, line: "Purrrr", hearts: true)
    }

    /// The same cat does the same thing at the same time: a new pose every 20 minutes, asleep at night.
    static func at(_ date: Date, _ cat: CatKind, calendar: Calendar = .current) -> Moment {
        let hour = calendar.component(.hour, from: date)
        if hour >= 23 || hour < 6 { return Moment(date: date, cat: cat, sheet: "sleep", index: 2, line: "Zzz") }
        let slot = UInt64(max(0, date.timeIntervalSince1970) / slotLength)
        var hash = (slot &+ UInt64(CatKind.allCases.firstIndex(of: cat)!) &* 7919) &* 0x9E37_79B9_7F4A_7C15
        hash ^= hash >> 32
        let options = poses[cat]! + everyone
        let pose = options[Int(hash % UInt64(options.count))]
        return Moment(date: date, cat: cat, sheet: pose.0, index: pose.1, line: pose.2)
    }

    static let slotLength = 20 * 60.0

    private typealias Idea = (String, Int, String)
    private static let everyone: [Idea] = [("sit", 0, "Hello, you"), ("idle", 0, "All good here"), ("sleep", 2, "Napping")]
    private static let poses: [CatKind: [Idea]] = [
        .tabby: [("look_around", 1, "What was that?"), ("walk", 2, "Exploring"), ("look_around", 3, "Hmm?")],
        .orange: [("run", 2, "Zoom!"), ("play", 1, "Got it!"), ("jump", 1, "Wheee!"), ("run", 4, "No brakes")],
        .tuxedo: [("sit", 0, "Good day"), ("sit", 2, "Quite so"), ("idle", 0, "Please, no photos")],
        .siamese: [("idle", 0, "Mew mew mew"), ("sit", 0, "And another thing"), ("walk", 1, "Are you listening?")],
        .fluffy: [("sleep", 2, "Five more minutes"), ("sleep", 3, "Zzz"), ("sleep", 1, "Do not disturb"), ("wake", 2, "Is it dinner?")],
    ]
}

/// A cat without empty space around it, standing on the bottom of its frame.
struct Pose: View {
    let cat: CatKind
    let sheet: String
    let index: Int

    var body: some View {
        Image(uiImage: Pictures.pose(cat, sheet, index))
            .resizable()
            .scaledToFit()
            .accessibilityLabel(cat.name)
    }
}

/// Home Screen widget: the cat in its room.
struct HomeCat: View {
    let moment: Moment

    var body: some View {
        GeometryReader { space in
            let h = space.size.height
            ZStack(alignment: .bottomLeading) {
                Text(moment.line)
                    .font(.system(size: 14, weight: .bold, design: .rounded))
                    .foregroundStyle(.white)
                    .lineLimit(2)
                    .minimumScaleFactor(0.8)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(.black.opacity(0.3), in: RoundedRectangle(cornerRadius: 11))
                    .frame(maxWidth: space.size.width * 0.58, maxHeight: .infinity, alignment: .topLeading)
                    .padding(12)
                Pose(cat: moment.cat, sheet: moment.sheet, index: moment.index)
                    .overlay(alignment: .topTrailing) {
                        if moment.hearts {
                            Image(uiImage: Pictures.prop("heart")).resizable().scaledToFit().frame(width: 22).offset(x: 12, y: -16)
                        }
                    }
                    .frame(maxWidth: space.size.width * 0.8, maxHeight: h * (["sleep"].contains(moment.sheet) ? 0.36 : 0.52), alignment: .bottom)
                    .frame(maxWidth: .infinity)
                    .padding(.bottom, h * (1 - Room.feet))
            }
        }
    }
}

/// Small round Lock Screen widget.
struct RoundCat: View {
    let moment: Moment

    var body: some View {
        ZStack {
            AccessoryWidgetBackground()
            Pose(cat: moment.cat, sheet: moment.sheet, index: moment.index).padding(9)
        }
    }
}

/// Wide Lock Screen widget.
struct WideCat: View {
    let moment: Moment

    var body: some View {
        HStack(spacing: 8) {
            Pose(cat: moment.cat, sheet: moment.sheet, index: moment.index).frame(maxWidth: 64)
            VStack(alignment: .leading, spacing: 1) {
                Text(moment.cat.name).font(.headline).lineLimit(1).minimumScaleFactor(0.7)
                Text(moment.line).font(.caption).lineLimit(2).minimumScaleFactor(0.8)
            }
            Spacer(minLength: 0)
        }
    }
}

/// The cat's face, for the smallest places in the Dynamic Island.
struct Face: View {
    let cat: CatKind

    var body: some View {
        Image(uiImage: face).resizable().scaledToFit().accessibilityLabel(cat.name)
    }

    private var face: UIImage {
        let sitting = Pictures.pose(cat, "sit", 0)
        guard let cg = sitting.cgImage else { return sitting }
        let w = Double(cg.width), h = Double(cg.height)
        let head = CGRect(x: w * 0.33, y: 0, width: w * 0.67, height: h * 0.56)
        return cg.cropping(to: head).map { UIImage(cgImage: $0) } ?? sitting
    }
}

/// The cat of the Live Activity with whatever it is doing.
struct LivePose: View {
    let state: CatAttributes.ContentState

    var body: some View {
        HStack(alignment: .bottom, spacing: 3) {
            Pose(cat: state.cat, sheet: state.mood.pose.sheet, index: state.mood.pose.index)
                .overlay(alignment: .topTrailing) {
                    if state.mood == .happy {
                        Image(uiImage: Pictures.prop("heart")).resizable().scaledToFit().frame(width: 16).offset(x: 10, y: -4)
                    }
                }
            if state.mood == .eating {
                Image(uiImage: Pictures.prop("food_bowl")).resizable().scaledToFit().frame(width: 26)
            }
        }
        .id(state)
        .transition(.opacity)
    }
}

struct LiveButtons: View {
    let state: CatAttributes.ContentState

    var body: some View {
        HStack(spacing: 6) {
            Button(intent: PetLiveCat()) { label("Pet", "heart.fill") }
            Button(intent: FeedLiveCat()) { label("Feed", "fork.knife") }
            Button(intent: RestLiveCat()) {
                state.mood == .sleeping ? label("Wake", "sun.max.fill") : label("Sleep", "moon.zzz.fill")
            }
        }
        .buttonStyle(.plain)
    }

    private func label(_ title: String, _ symbol: String) -> some View {
        HStack(spacing: 4) {
            Image(systemName: symbol).font(.system(size: 11))
            Text(title).fixedSize()
        }
        .font(.system(size: 13, weight: .semibold, design: .rounded))
        .foregroundStyle(Color(hex: 0xDCD0FF))
        .padding(.horizontal, 10)
        .frame(minHeight: 34)
        .background(Color(hex: 0x4A3F78), in: Capsule())
    }
}

/// What the cat is doing, or how long you still focus.
struct LiveWords: View {
    let state: CatAttributes.ContentState
    let breakTime: Bool

    var body: some View {
        Group {
            if let until = state.focusUntil {
                if breakTime || until <= .now {
                    Text("Break time! Stretch like a cat")
                } else {
                    HStack(spacing: 4) {
                        Text("Focus")
                        Text(timerInterval: Date.now...until, countsDown: true).monospacedDigit()
                    }
                }
            } else {
                Text(state.mood.words)
            }
        }
        .font(.system(size: 13, design: .rounded))
        .foregroundStyle(Color.soft)
        .lineLimit(1)
    }
}

/// The Live Activity on the Lock Screen and in the opened Dynamic Island.
struct LockScreenCat: View {
    let state: CatAttributes.ContentState
    var breakTime = false

    var body: some View {
        HStack(spacing: 12) {
            LivePose(state: state).frame(width: 96, height: 80, alignment: .bottom)
            VStack(alignment: .leading, spacing: 8) {
                VStack(alignment: .leading, spacing: 0) {
                    Text(state.name).font(.system(size: 16, weight: .bold, design: .rounded)).lineLimit(1)
                    LiveWords(state: state, breakTime: breakTime)
                }
                LiveButtons(state: state)
            }
            .foregroundStyle(.white)
            Spacer(minLength: 0)
        }
    }
}
