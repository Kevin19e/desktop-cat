import SwiftUI
import WidgetKit
import XCTest
@testable import DesktopCat

/// Every picture exists, and the widgets are drawn to files so they can be looked at.
@MainActor
final class PictureTests: XCTestCase {
    func testEveryAnimationHasItsPictures() {
        for cat in CatKind.allCases {
            let sprites = Sprites(cat)
            for spec in AnimSpec.all.values {
                for i in spec.frames { XCTAssertGreaterThan(sprites.box(spec.sheet, i).width, 20, "\(cat) \(spec.sheet) \(i)") }
            }
            for i in 0..<4 { XCTAssertLessThan(abs(sprites.box("jump", i).midX), 60) }
        }
    }

    func testEveryWidgetMomentHasAPicture() {
        for cat in CatKind.allCases {
            var lines = Set<String>()
            for i in 0..<500 {
                let moment = Moment.at(Date(timeIntervalSince1970: 1_800_000_000 + Double(i) * Moment.slotLength), cat)
                XCTAssertGreaterThan(Pictures.pose(cat, moment.sheet, moment.index).size.width, 20)
                lines.insert(moment.line)
            }
            XCTAssertGreaterThan(lines.count, 3, "\(cat)")
        }
    }

    func testDrawWidgets() throws {
        let noon = Calendar.current.date(bySettingHour: 12, minute: 0, second: 0, of: .now)!
        for cat in CatKind.allCases {
            let moment = Moment.at(noon, cat)
            try save("widget-\(cat.rawValue)", HomeCat(moment: moment).background { Room(hour: 12, small: true) }.frame(width: 170, height: 170))
        }
        let night = Moment(date: noon, cat: .fluffy, sheet: "sleep", index: 2, line: "Zzz")
        try save("widget-wide-night", HomeCat(moment: night).background { Room(hour: 1, small: true) }.frame(width: 364, height: 170))
        try save("widget-petted", HomeCat(moment: .petted(.siamese, noon)).background { Room(hour: 19, small: true) }.frame(width: 170, height: 170))
        for mood in [Mood.sitting, .happy, .eating, .sleeping] {
            try save("live-\(mood.rawValue)", LockScreenCat(state: .init(cat: .orange, name: "Mimi", mood: mood)).padding(14).frame(width: 351).background(Color.night))
        }
        try save("live-break", LockScreenCat(state: .init(cat: .tabby, name: "Mimi", mood: .sleeping, focusUntil: .now), breakTime: true)
            .padding(14).frame(width: 351).background(Color.night))
        try save("faces", HStack { ForEach(CatKind.allCases) { Face(cat: $0).frame(height: 46) } }.padding().background(.black))
    }

    func testFloatingWindowShowsAWalkingCat() throws {
        let floating = FloatingCat()
        floating.prepare(.orange, focusing: false)
        var places = Set<Int>()
        var now = Date.now
        for i in 0..<300 {                                 // 20 seconds
            if i == 60 { floating.engine?.brain.come(to: 320) }
            let picture = try XCTUnwrap(floating.nextPicture(now))
            let brain = try XCTUnwrap(floating.engine).brain
            places.insert(Int(brain.x / 20))
            if i == 30 || i == 80 || i == 299 {
                let image = CIImage(cvPixelBuffer: picture)
                let drawn = try XCTUnwrap(CIContext().createCGImage(image, from: image.extent))
                XCTAssertEqual(drawn.width, 720)
                try write("floating-\(i)", UIImage(cgImage: drawn))
            }
            now += 1 / 15
        }
        XCTAssertGreaterThan(places.count, 1, "it never walked")
    }

    private func write(_ name: String, _ image: UIImage) throws {
        guard let folder = ProcessInfo.processInfo.environment["SHOTS"] else { return }
        try XCTUnwrap(image.pngData()).write(to: URL(fileURLWithPath: "\(folder)/\(name).png"))
    }

    private func save(_ name: String, _ view: some View) throws {
        let renderer = ImageRenderer(content: view)
        renderer.scale = 2
        let data = try XCTUnwrap(renderer.uiImage?.pngData())
        if let folder = ProcessInfo.processInfo.environment["SHOTS"] {
            try data.write(to: URL(fileURLWithPath: "\(folder)/\(name).png"))
        }
    }
}
