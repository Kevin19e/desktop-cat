import SwiftUI

@main
struct DesktopCatApp: App {
    var body: some Scene {
        WindowGroup { HomeView() }
    }
}

struct HomeView: View {
    @AppStorage("cat") private var cat = CatKind.tabby
    @AppStorage("size") private var size = 1.1
    @AppStorage("sound") private var sound = true
    @AppStorage("wander") private var wander = true

    @StateObject private var engine: CatEngine
    @State private var live = LiveCat.current != nil
    @State private var liveProblem = false
    @State private var showSettings = false
    @State private var showPlaces = false
    @State private var leftAt: Date?
    @Environment(\.scenePhase) private var phase

    init() {
        let saved = UserDefaults.standard.string(forKey: "cat").flatMap(CatKind.init) ?? .tabby
        _engine = StateObject(wrappedValue: CatEngine(saved))
    }

    var body: some View {
        VStack(spacing: 0) {
            RoomView(engine: engine, size: size, wander: wander, sound: sound, paused: phase != .active)
                .ignoresSafeArea(edges: .top)
                .overlay(alignment: .top) { header }
            VStack(spacing: 14) {
                care
                cats
                places
            }
            .padding(.vertical, 14)
            .background(Color.night)
        }
        .background(Color.night.ignoresSafeArea())
        .fontDesign(.rounded)
        .onChange(of: cat) {
            engine.change(to: cat)
            Task { await LiveCat.change(cat: cat) }
        }
        .onChange(of: phase) {
            switch phase {
            case .active:
                live = LiveCat.current != nil
                if let leftAt, Date.now.timeIntervalSince(leftAt) > 300 { engine.brain.welcomeBack() }
                leftAt = nil
            case .background:
                leftAt = .now
            default:
                break
            }
        }
        .sheet(isPresented: $showSettings) { SettingsView(size: $size, sound: $sound, wander: $wander) }
        .sheet(isPresented: $showPlaces) { PlacesView() }
        .alert("Live Activities are off", isPresented: $liveProblem) {
            Button("Open Settings") { UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) }
            Button("Not now", role: .cancel) {}
        } message: {
            Text("Switch on Live Activities for Desktop Cat, then try again.")
        }
    }

    private var header: some View {
        HStack {
            Text("Desktop Cat").font(.title2.bold()).shadow(color: .black.opacity(0.35), radius: 4, y: 1)
            Spacer()
            Button { showSettings = true } label: {
                Image(systemName: "gearshape.fill").font(.system(size: 17)).frame(width: 44, height: 44)
                    .background(.black.opacity(0.28), in: Circle())
            }
            .accessibilityLabel("Settings")
        }
        .foregroundStyle(.white)
        .padding(.horizontal, 20)
        .padding(.top, 4)
    }

    private var care: some View {
        HStack(spacing: 10) {
            CareButton("Feed", "fork.knife") { engine.brain.feed() }
            CareButton("Play", "tennisball.fill") { engine.brain.play() }
            if engine.doing == .sleep {
                CareButton("Wake up", "sun.max.fill") { engine.brain.wakeUp() }
            } else {
                CareButton("Sleep", "moon.zzz.fill") { engine.brain.sleep() }
            }
        }
        .padding(.horizontal, 20)
    }

    private var cats: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 10) {
                ForEach(CatKind.allCases) { kind in
                    Button { cat = kind } label: { CatCard(cat: kind, chosen: kind == cat) }
                        .buttonStyle(.plain)
                        .accessibilityLabel("\(kind.name), \(kind.motto)")
                        .accessibilityAddTraits(kind == cat ? .isSelected : [])
                }
            }
            .padding(.horizontal, 20)
        }
    }

    private var places: some View {
        VStack(spacing: 0) {
            Toggle(isOn: Binding(get: { live }, set: setLive)) {
                Row("Show on Lock Screen", "And in the Dynamic Island, while you use other apps")
            }
            .tint(.accent)
            .padding(.vertical, 9)
            Divider().overlay(.white.opacity(0.08))
            Button { showPlaces = true } label: {
                HStack {
                    Row("Widgets and stickers", "More places for your cat")
                    Spacer()
                    Image(systemName: "chevron.right").foregroundStyle(Color.soft)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .padding(.vertical, 9)
        }
        .padding(.horizontal, 16)
        .background(Color.card, in: RoundedRectangle(cornerRadius: 16))
        .padding(.horizontal, 20)
    }

    private func setLive(_ on: Bool) {
        if on {
            do { try LiveCat.start(cat) } catch { liveProblem = true }
            live = LiveCat.current != nil
        } else {
            live = false
            Task { await LiveCat.stop() }
        }
    }
}

struct Row: View {
    let title: String
    let detail: String

    init(_ title: String, _ detail: String) {
        self.title = title
        self.detail = detail
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(title).font(.body.weight(.semibold)).foregroundStyle(.white)
            Text(detail).font(.footnote).foregroundStyle(Color.soft)
        }
        .fixedSize(horizontal: false, vertical: true)
    }
}

struct CareButton: View {
    let title: String
    let symbol: String
    let action: () -> Void

    init(_ title: String, _ symbol: String, action: @escaping () -> Void) {
        self.title = title
        self.symbol = symbol
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            Label(title, systemImage: symbol)
                .font(.body.weight(.semibold))
                .lineLimit(1)
                .minimumScaleFactor(0.7)
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, minHeight: 48)
                .background(Color.accent.opacity(0.9), in: Capsule())
        }
        .buttonStyle(.plain)
    }
}

struct CatCard: View {
    let cat: CatKind
    let chosen: Bool

    var body: some View {
        VStack(spacing: 4) {
            Pose(cat: cat, sheet: "sit", index: 0).frame(height: 54)
            Text(cat.name).font(.footnote.bold()).foregroundStyle(.white)
            Text(cat.motto).font(.caption2).foregroundStyle(Color.soft)
        }
        .lineLimit(1)
        .minimumScaleFactor(0.8)
        .padding(.horizontal, 6)
        .padding(.vertical, 10)
        .frame(width: 122)
        .background(chosen ? Color.chosen : Color.card, in: RoundedRectangle(cornerRadius: 16))
        .overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(chosen ? Color.accent : .clear, lineWidth: 2))
    }
}
