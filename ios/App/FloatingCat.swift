import AVKit
import SwiftUI

/// The cat in a small window on top of other apps.
/// Apple allows such windows only for videos and video calls, so the cat's little room is shown like a call.
/// (A window for videos stays black on virtual iPhones and iPads, so it could never be tested.)
@MainActor
final class FloatingCat: NSObject, ObservableObject {
    static let size = CGSize(width: 360, height: 180)
    static let sharpness = 2.0
    static var possible: Bool { AVPictureInPictureController.isPictureInPictureSupported() }
    private static let picturesPerSecond = 15.0

    /// The window is open, or about to open.
    @Published private(set) var on = false
    @Published var problem = false
    /// The window grows out of this place in the app.
    let source = UIView()

    private(set) var engine: CatEngine?
    private let picture = UIView()
    private var controller: AVPictureInPictureController?
    private var waiting: NSKeyValueObservation?
    private var timer: Timer?
    private var room: UIImage?
    private var roomHour = -1

    // MARK: Open and close

    func start(_ cat: CatKind, focusing: Bool) {
        guard !on else { return }
        guard Self.possible else {
            problem = true
            return
        }
        on = true
        prepare(cat, focusing: focusing)
        // needed for a floating window; your music goes on
        let audio = AVAudioSession.sharedInstance()
        try? audio.setCategory(.playback, options: .mixWithOthers)
        try? audio.setActive(true)

        tick()
        let timer = Timer(timeInterval: 1 / Self.picturesPerSecond, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.tick() }
        }
        RunLoop.main.add(timer, forMode: .common)
        self.timer = timer

        let controller = self.controller ?? makeController()
        self.controller = controller
        waiting = controller.observe(\.isPictureInPicturePossible, options: [.initial, .new]) { [weak self] controller, _ in
            guard controller.isPictureInPicturePossible else { return }
            DispatchQueue.main.async { self?.open() }
        }
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(6))
            if let self, self.on, self.waiting != nil { self.fail() }
        }
    }

    private func makeController() -> AVPictureInPictureController {
        let window = AVPictureInPictureVideoCallViewController()
        window.preferredContentSize = Self.size
        picture.frame = window.view.bounds
        picture.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        picture.layer.contentsGravity = .resizeAspectFill
        picture.clipsToBounds = true
        window.view.addSubview(picture)
        let controller = AVPictureInPictureController(
            contentSource: .init(activeVideoCallSourceView: source, contentViewController: window))
        controller.delegate = self
        return controller
    }

    func stop() {
        if let controller, controller.isPictureInPictureActive { controller.stopPictureInPicture() }
        close()
    }

    private func open() {
        guard on, waiting != nil else { return }
        waiting = nil
        controller?.startPictureInPicture()
    }

    private func close() {
        waiting = nil
        timer?.invalidate()
        timer = nil
        engine = nil
        guard on else { return }
        on = false
        let audio = AVAudioSession.sharedInstance()
        try? audio.setActive(false, options: .notifyOthersOnDeactivation)
        try? audio.setCategory(.ambient, options: .mixWithOthers)
    }

    private func fail() {
        close()
        problem = true
    }

    // MARK: The cat

    /// Separate from opening the window, so it can be tested.
    func prepare(_ cat: CatKind, focusing: Bool) {
        engine = CatEngine(cat, silent: true)
        if focusing { engine?.brain.startFocus() }
    }

    func change(to cat: CatKind) { engine?.change(to: cat) }

    func focus(_ on: Bool) {
        if on { engine?.brain.startFocus() } else { engine?.brain.stopFocus() }
    }

    // MARK: The pictures

    private func tick() {
        guard let image = nextPicture(.now)?.cgImage else { return }
        CATransaction.begin()
        CATransaction.setDisableActions(true)              // no fading from one picture to the next
        picture.layer.contents = image
        CATransaction.commit()
    }

    func nextPicture(_ now: Date) -> UIImage? {
        guard let engine else { return nil }
        engine.step(now, room: Self.size, size: 0.85, wander: true, sound: false)
        refreshRoom(now)
        let format = UIGraphicsImageRendererFormat()
        format.scale = Self.sharpness
        format.opaque = true
        return UIGraphicsImageRenderer(size: Self.size, format: format).image { _ in
            room?.draw(in: CGRect(origin: .zero, size: Self.size))
            engine.drawPlain()
        }
    }

    /// The room changes only with the time of day. SwiftUI can draw it only while the app is in front.
    private func refreshRoom(_ now: Date) {
        let hour = Calendar.current.component(.hour, from: now)
        guard hour != roomHour, room == nil || UIApplication.shared.applicationState == .active else { return }
        let renderer = ImageRenderer(content: Room(hour: hour, small: true).frame(width: Self.size.width, height: Self.size.height))
        renderer.scale = Self.sharpness
        guard let drawn = renderer.uiImage else { return }
        room = drawn
        roomHour = hour
    }
}

extension FloatingCat: AVPictureInPictureControllerDelegate {
    func pictureInPictureController(_ controller: AVPictureInPictureController, failedToStartPictureInPictureWithError error: Error) {
        NSLog("Floating window: \(error)")
        fail()
    }

    func pictureInPictureControllerDidStopPictureInPicture(_ controller: AVPictureInPictureController) { close() }

    func pictureInPictureController(_ controller: AVPictureInPictureController,
                                    restoreUserInterfaceForPictureInPictureStopWithCompletionHandler done: @escaping (Bool) -> Void) {
        done(true)
    }
}

/// iOS wants to know where in the app the window comes from: behind the big room.
struct FloatingSource: UIViewRepresentable {
    let view: UIView
    func makeUIView(context: Context) -> UIView { view }
    func updateUIView(_ view: UIView, context: Context) {}
}
