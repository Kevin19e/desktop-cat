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
    @StateObject private var friends = Friends()
    @StateObject private var focus = FocusTimer()
    @StateObject private var floating = FloatingCat()
    @State private var naming = false
    @State private var newName = ""
    @State private var breakTime = false
    @State private var news: String?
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
            RoomView(engine: engine, size: size, wander: wander, sound: sound && !floating.on, paused: phase != .active,
                     name: friends.name(cat), pet: pet)
                .background { FloatingSource(view: floating.source).aspectRatio(2, contentMode: .fit).accessibilityHidden(true) }
                .ignoresSafeArea(edges: .top)
                .overlay(alignment: .top) { header }
                .overlay(alignment: .top) { newsBubble }
            VStack(spacing: 12) {
                careButtons
                modeAndFocus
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
            floating.change(to: cat)
            engine.brain.affection = friends[cat].affection
            tellLiveCat()
        }
        .onAppear {
            engine.brain.affection = friends[cat].affection
            if focus.until != nil { engine.brain.startFocus() }
        }
        .onReceive(Timer.publish(every: 1, on: .main, in: .common).autoconnect()) { now in
            if let until = focus.until, now >= until { finishFocus() }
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
        .sheet(isPresented: $showSettings) { SettingsView(size: $size, sound: $sound) }
        .sheet(isPresented: $showPlaces) { PlacesView() }
        .alert("What is your cat's name?", isPresented: $naming) {
            TextField("Name", text: $newName)
            Button("Save") {
                friends[cat].name = Friend.clean(newName)
                tellLiveCat()
            }
            Button("Cancel", role: .cancel) {}
        }
        .alert("Break time!", isPresented: $breakTime) {
            Button("Good idea") {}
        } message: {
            Text(FocusTimer.message(friends.name(cat), focus.minutes))
        }
        .alert("The floating window did not open", isPresented: $floating.problem) {
            Button("OK") {}
        } message: {
            Text(FloatingCat.possible ? "Close any other floating video, then try again." : "This iPhone does not have floating windows.")
        }
        .alert("Live Activities are off", isPresented: $liveProblem) {
            Button("Open Settings") { UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) }
            Button("Not now", role: .cancel) {}
        } message: {
            Text("Switch on Live Activities for Desktop Cat, then try again.")
        }
    }

    private var header: some View {
        HStack {
            Button {
                newName = friends[cat].name
                naming = true
            } label: {
                VStack(alignment: .leading, spacing: 0) {
                    HStack(spacing: 6) {
                        Text(friends.name(cat)).font(.title2.bold())
                        Image(systemName: "pencil").font(.footnote.bold()).opacity(0.8)
                    }
                    Label(friends[cat].title, systemImage: "heart.fill").font(.footnote.weight(.semibold)).labelStyle(TightLabel())
                }
                .lineLimit(1)
                .shadow(color: .black.opacity(0.45), radius: 4, y: 1)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .accessibilityLabel("\(friends.name(cat)), \(friends[cat].title)")
            .accessibilityHint("Changes the name")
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

    /// "You are now good friends", for a few seconds.
    @ViewBuilder private var newsBubble: some View {
        if let news {
            Text(news)
                .font(.callout.weight(.semibold)).foregroundStyle(.white)
                .padding(.horizontal, 16).padding(.vertical, 10)
                .background(Color.accent, in: Capsule())
                .padding(.top, 64)
                .transition(.scale.combined(with: .opacity))
                .task {
                    try? await Task.sleep(for: .seconds(4))
                    withAnimation { self.news = nil }
                }
        }
    }

    private var modeAndFocus: some View {
        HStack(spacing: 10) {
            Picker("What should it do?", selection: Binding(get: { wander }, set: setWander)) {
                Text("Walk around").tag(true)
                Text("Stay here").tag(false)
            }
            .pickerStyle(.segmented)
            if let until = focus.until {
                Button {
                    focus.stop()
                    engine.brain.stopFocus(greeting: false)
                    floating.focus(false)
                    tellLiveCat(.sitting)
                } label: {
                    HStack(spacing: 5) {
                        Image(systemName: "stop.fill").font(.caption)
                        Text(timerInterval: Date.now...max(until, .now), countsDown: true).monospacedDigit()
                    }
                    .modifier(SmallPill())
                }
                .accessibilityLabel("Stop focus timer")
            } else {
                Menu {
                    ForEach([15, 25, 50], id: \.self) { minutes in
                        Button("\(minutes) minutes") { startFocus(minutes) }
                    }
                } label: {
                    Label("Focus", systemImage: "timer").modifier(SmallPill())
                }
                .accessibilityHint("The cat naps while you work, then wakes you for a break")
            }
        }
        .padding(.horizontal, 20)
    }

    private var careButtons: some View {
        HStack(spacing: 10) {
            CareButton("Feed", "fork.knife") { care("feed", .eat) { $0.feed() } }
            CareButton("Play", "tennisball.fill") { care("play", .play) { $0.play() } }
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
                    Button { cat = kind } label: { CatCard(cat: kind, name: friends.name(kind), chosen: kind == cat) }
                        .buttonStyle(.plain)
                        .accessibilityLabel("\(friends.name(kind)), \(kind.motto)")
                        .accessibilityAddTraits(kind == cat ? .isSelected : [])
                }
            }
            .padding(.horizontal, 20)
        }
    }

    private var places: some View {
        HStack(spacing: 10) {
            PlaceTile(title: "Float on top", symbol: "pip.enter", state: floating.on ? "On" : "Off", on: floating.on) {
                setFloating(!floating.on)
            }
            .accessibilityHint("A small window with your walking cat, on top of other apps")
            .accessibilityIdentifier("float")
            PlaceTile(title: "Lock Screen", symbol: "lock.iphone", state: live ? "On" : "Off", on: live) { setLive(!live) }
                .accessibilityHint("Also in the Dynamic Island, while you use other apps")
                .accessibilityIdentifier("lock")
            PlaceTile(title: "Widgets", symbol: "square.grid.2x2.fill", state: "How to", on: false) { showPlaces = true }
                .accessibilityHint("And stickers for Messages")
                .accessibilityIdentifier("widgets")
        }
        .padding(.horizontal, 20)
    }

    // MARK: Actions

    private func pet() { care("pet", .happy) { $0.pet() } }

    private func care(_ what: String, _ wanted: CatBrain.State, _ command: (CatBrain) -> Void) {
        if engine.ask(command, for: wanted) { befriend(what) }
    }

    private func befriend(_ what: String) {
        let day = Calendar.current.dateComponents([.year, .month, .day], from: .now)
        guard friends[cat].add(what, on: "\(day.year!)-\(day.month!)-\(day.day!)") else { return }
        engine.brain.affection = friends[cat].affection
        engine.brain.celebrate()
        withAnimation(.spring) { news = "You and \(friends.name(cat)) are now \(friends[cat].title.lowercased())!" }
    }

    private func setWander(_ on: Bool) {
        wander = on
        if on { engine.brain.stroll() } else { engine.brain.stay() }
    }

    private func startFocus(_ minutes: Int) {
        focus.start(minutes, name: friends.name(cat))
        engine.brain.startFocus()
        floating.focus(true)
        tellLiveCat(.sleeping)
    }

    private func finishFocus() {
        focus.stop()
        engine.brain.stopFocus()
        floating.focus(false)
        befriend("focus")
        breakTime = true
        tellLiveCat(.happy)
    }

    /// Keeps the Lock Screen cat the same as this one.
    private func tellLiveCat(_ mood: Mood? = nil) {
        let (cat, name, until) = (self.cat, friends.name(self.cat), focus.until)
        Task {
            await LiveCat.change {
                $0.cat = cat
                $0.name = name
                $0.focusUntil = until
                if let mood { $0.mood = mood }
            }
        }
    }

    private func setFloating(_ on: Bool) {
        if on {
            floating.start(cat, focusing: focus.until != nil)
            if floating.on { withAnimation(.spring) { news = "Open any app, \(friends.name(cat)) stays on top!" } }
        } else {
            floating.stop()
        }
    }

    private func setLive(_ on: Bool) {
        if on {
            do {
                try LiveCat.start(.init(cat: cat, name: friends.name(cat), mood: focus.until == nil ? .sitting : .sleeping,
                                        focusUntil: focus.until))
            } catch {
                liveProblem = true
            }
            live = LiveCat.current != nil
        } else {
            live = false
            Task { await LiveCat.stop() }
        }
    }
}

/// One of the places where the cat can be, besides this app.
struct PlaceTile: View {
    let title: String
    let symbol: String
    let state: String
    let on: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 3) {
                Image(systemName: symbol).font(.system(size: 20, weight: .semibold)).frame(height: 26)
                    .foregroundStyle(on ? .white : Color(hex: 0xC4B2FF))
                Text(title).font(.footnote.bold()).foregroundStyle(.white)
                Text(state).font(.caption2).foregroundStyle(on ? .white : Color.soft)
            }
            .lineLimit(1)
            .minimumScaleFactor(0.8)
            .padding(.horizontal, 6)
            .frame(maxWidth: .infinity, minHeight: 78)
            .background(on ? Color.accent : Color.card, in: RoundedRectangle(cornerRadius: 16))
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(title)
        .accessibilityValue(state)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction(.default, action)
    }
}

struct TightLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 4) {
            configuration.icon.imageScale(.small)
            configuration.title
        }
    }
}

struct SmallPill: ViewModifier {
    func body(content: Content) -> some View {
        content
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(.white)
            .lineLimit(1)
            .padding(.horizontal, 14)
            .frame(minWidth: 96, minHeight: 36)
            .background(Color.chosen, in: Capsule())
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
    let name: String
    let chosen: Bool

    var body: some View {
        VStack(spacing: 4) {
            Pose(cat: cat, sheet: "sit", index: 0).frame(height: 54)
            Text(name).font(.footnote.bold()).foregroundStyle(.white)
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
