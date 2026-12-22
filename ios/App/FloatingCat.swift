import AVKit
import SwiftUI

/// The cat in a small window on top of other apps.
/// Apple allows floating windows only for video, so this draws the cat's little room as a video, picture by picture.
/// Pause = the cat naps, play = it walks on.
@MainActor
final class FloatingCat: NSObject, ObservableObject {
    static let size = CGSize(width: 360, height: 180)
    static var possible: Bool { AVPictureInPictureController.isPictureInPictureSupported() }
    private static let sharpness = 2.0
    private static let picturesPerSecond = 15.0

    /// The window is open, or about to open.
    @Published private(set) var on = false
    @Published var problem = false
    let view = VideoView()

    private(set) var engine: CatEngine?
    private var controller: AVPictureInPictureController?
    private var waiting: NSKeyValueObservation?
    private var timer: Timer?
    private var paused = false
    private var room: UIImage?
    private var roomHour = -1
    private var pool: CVPixelBufferPool?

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

        let controller = self.controller ?? AVPictureInPictureController(
            contentSource: .init(sampleBufferDisplayLayer: view.video, playbackDelegate: self))
        controller.delegate = self
        controller.requiresLinearPlayback = true           // no "skip 15 seconds" buttons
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
        paused = false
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
        guard let picture = nextPicture(.now) else { return }
        var format: CMVideoFormatDescription?
        CMVideoFormatDescriptionCreateForImageBuffer(allocator: nil, imageBuffer: picture, formatDescriptionOut: &format)
        guard let format else { return }
        var timing = CMSampleTimingInfo(duration: .invalid, presentationTimeStamp: CMClockGetTime(CMClockGetHostTimeClock()),
                                        decodeTimeStamp: .invalid)
        var sample: CMSampleBuffer?
        CMSampleBufferCreateReadyWithImageBuffer(allocator: nil, imageBuffer: picture, formatDescription: format,
                                                 sampleTiming: &timing, sampleBufferOut: &sample)
        guard let sample else { return }
        if let notes = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: true) as NSArray?,
           let note = notes.firstObject as? NSMutableDictionary {
            note[kCMSampleAttachmentKey_DisplayImmediately] = true
        }
        let video = view.video.sampleBufferRenderer
        if video.status == .failed || video.requiresFlushToResumeDecoding { video.flush() }
        video.enqueue(sample)
    }

    func nextPicture(_ now: Date) -> CVPixelBuffer? {
        guard let engine else { return nil }
        engine.step(now, room: Self.size, size: 0.85, wander: true, sound: false)
        refreshRoom(now)

        let width = Int(Self.size.width * Self.sharpness), height = Int(Self.size.height * Self.sharpness)
        if pool == nil {
            let kind: [CFString: Any] = [
                kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_32BGRA,
                kCVPixelBufferWidthKey: width, kCVPixelBufferHeightKey: height,
                kCVPixelBufferIOSurfacePropertiesKey: [String: Any](),
            ]
            CVPixelBufferPoolCreate(nil, nil, kind as CFDictionary, &pool)
        }
        var made: CVPixelBuffer?
        guard let pool, CVPixelBufferPoolCreatePixelBuffer(nil, pool, &made) == kCVReturnSuccess, let picture = made else { return nil }
        CVPixelBufferLockBaseAddress(picture, [])
        defer { CVPixelBufferUnlockBaseAddress(picture, []) }
        guard let context = CGContext(
            data: CVPixelBufferGetBaseAddress(picture), width: width, height: height, bitsPerComponent: 8,
            bytesPerRow: CVPixelBufferGetBytesPerRow(picture), space: CGColorSpace(name: CGColorSpace.sRGB)!,
            bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue
        ) else { return nil }
        context.translateBy(x: 0, y: Double(height))
        context.scaleBy(x: Self.sharpness, y: -Self.sharpness)
        UIGraphicsPushContext(context)
        room?.draw(in: CGRect(origin: .zero, size: Self.size))
        engine.drawPlain()
        UIGraphicsPopContext()
        return picture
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
        print("Floating window: \(error)")
        fail()
    }

    func pictureInPictureControllerDidStopPictureInPicture(_ controller: AVPictureInPictureController) { close() }

    func pictureInPictureController(_ controller: AVPictureInPictureController,
                                    restoreUserInterfaceForPictureInPictureStopWithCompletionHandler done: @escaping (Bool) -> Void) {
        done(true)
    }
}

extension FloatingCat: AVPictureInPictureSampleBufferPlaybackDelegate {
    func pictureInPictureController(_ controller: AVPictureInPictureController, setPlaying playing: Bool) {
        paused = !playing
        if playing { engine?.brain.wakeUp() } else { engine?.brain.sleep() }
        controller.invalidatePlaybackState()
    }

    func pictureInPictureControllerTimeRangeForPlayback(_ controller: AVPictureInPictureController) -> CMTimeRange {
        CMTimeRange(start: .negativeInfinity, duration: .positiveInfinity)      // endless, like live TV
    }

    func pictureInPictureControllerIsPlaybackPaused(_ controller: AVPictureInPictureController) -> Bool { paused }

    func pictureInPictureController(_ controller: AVPictureInPictureController, didTransitionToRenderSize size: CMVideoDimensions) {}

    func pictureInPictureController(_ controller: AVPictureInPictureController, skipByInterval interval: CMTime,
                                    completion done: @escaping () -> Void) { done() }
}

final class VideoView: UIView {
    override class var layerClass: AnyClass { AVSampleBufferDisplayLayer.self }
    var video: AVSampleBufferDisplayLayer { layer as! AVSampleBufferDisplayLayer }
}

/// iOS wants the video to be somewhere in the app. It hides behind the big room.
struct FloatingSource: UIViewRepresentable {
    let view: VideoView
    func makeUIView(context: Context) -> VideoView { view }
    func updateUIView(_ view: VideoView, context: Context) {}
}
