import XCTest

/// Uses the app like a person, and saves a picture of every step.
final class TourTests: XCTestCase {
    private let app = XCUIApplication()
    private let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    private var room: XCUIElement { app.descendants(matching: .any)["room"].firstMatch }

    override func setUp() {
        continueAfterFailure = true
        XCUIDevice.shared.orientation = .portrait
        // the cat stays in the middle, so the test knows where to touch it
        app.launchArguments = ["-wander", "NO", "-cat", "orange"]
    }

    private func shot(_ name: String) {
        guard let folder = ProcessInfo.processInfo.environment["SHOTS"] else { return }
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(folder)/\(name).png"))
    }

    private func waitFor(_ doing: String, _ seconds: Double = 8, line: UInt = #line) {
        let seen = NSPredicate(format: "value == %@", doing)
        let done = XCTWaiter.wait(for: [expectation(for: seen, evaluatedWith: room)], timeout: seconds)
        XCTAssertEqual(done, .completed, "wanted \(doing), it is \(room.value ?? "")", line: line)
    }

    private func place(_ name: String) -> XCUIElement { app.descendants(matching: .any)[name].firstMatch }

    private func at(_ x: Double, _ y: Double) -> XCUICoordinate {
        room.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y))
    }

    func testTour() {
        app.launch()
        XCTAssert(room.waitForExistence(timeout: 20))
        sleep(2); shot("01-start")

        app.buttons["Feed"].tap(); waitFor("eating"); sleep(1); shot("02-feed")
        app.buttons["Play"].tap(); waitFor("playing"); sleep(1); shot("03-play")
        app.buttons["Sleep"].tap(); waitFor("sleeping"); sleep(4); shot("04-sleep")
        at(0.5, 0.86).tap()
        let purrs = expectation(for: NSPredicate(format: "value == 'purring'"), evaluatedWith: room)
        if XCTWaiter.wait(for: [purrs], timeout: 8) != .completed {    // it purrs for a few seconds only; a slow virtual iPhone can miss that
            XCTAssertNotEqual(room.value as? String, "sleeping", "a touch does not wake it")
            at(0.5, 0.84).tap(); waitFor("purring")
        }
        shot("05-pet")

        at(0.5, 0.84).press(forDuration: 0.1, thenDragTo: at(0.3, 0.3), withVelocity: .slow, thenHoldForDuration: 1.5)
        sleep(2); shot("06-dropped")
        XCTAssertNotEqual(room.value as? String, "being carried")

        app.buttons["Settings"].tap(); sleep(1); shot("07-settings")
        app.buttons["Large"].tap(); app.buttons["Done"].tap(); sleep(1)
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Tuxedo'")).firstMatch.tap(); sleep(3); shot("08-tuxedo-large")
        app.buttons["Settings"].tap(); app.buttons["Normal"].tap(); app.buttons["Done"].tap()
        place("widgets").tap(); sleep(1); shot("09-places")
        app.buttons["Done"].tap(); sleep(1)
        XCTAssert(app.state == .runningForeground)
    }

    func testModesNameAndFocus() {
        app.launchArguments = ["-cat", "tabby", "-testFocus", "40"]
        app.launch()
        XCTAssert(room.waitForExistence(timeout: 20))
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Grey Tabby, New'")).firstMatch.tap()
        let field = app.alerts.textFields.firstMatch
        XCTAssert(field.waitForExistence(timeout: 5))
        field.typeText("Mimi"); app.alerts.buttons["Save"].tap(); sleep(1)
        XCTAssert(app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Mimi'")).firstMatch.exists)

        app.buttons["Stay here"].firstMatch.tap(); sleep(5)
        for _ in 0..<8 {
            XCTAssertFalse(["walking", "running"].contains(room.value as? String ?? ""), "it walks in stay mode")
            sleep(1)
        }
        app.buttons["Walk around"].firstMatch.tap(); shot("16-walk-mode")

        app.buttons["Focus"].firstMatch.tap(); sleep(1); shot("17-focus-menu")
        app.buttons["25 minutes"].tap()
        let allow = springboard.buttons["Allow"].firstMatch
        if allow.waitForExistence(timeout: 4) { allow.tap() }
        waitFor("sleeping"); shot("18-focus")
        XCTAssert(app.alerts["Break time!"].waitForExistence(timeout: 60)); shot("19-break")
        app.alerts.buttons.firstMatch.tap()
        XCTAssert(app.buttons["Focus"].firstMatch.waitForExistence(timeout: 3))
    }

    func testLiveActivity() throws {
        app.launch()
        XCTAssert(room.waitForExistence(timeout: 20))
        let toggle = place("lock")
        toggle.tap()
        sleep(1)
        XCTAssertEqual(toggle.value as? String, "On", "the Live Activity did not start")
        shot("10-live-on")
        XCUIDevice.shared.press(.home); sleep(3); shot("11-island"); sleep(10); shot("11b-island-later")
        springboard.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.035)).press(forDuration: 1.5); sleep(2); shot("12-island-open")
        XCUIDevice.shared.press(.home); sleep(1)

        XCUIDevice.shared.perform(NSSelectorFromString("pressLockButton")); sleep(2)
        XCUIDevice.shared.perform(NSSelectorFromString("pressLockButton")); sleep(3)
        let allow = springboard.buttons["Allow"].firstMatch       // iOS asks this once
        if allow.waitForExistence(timeout: 8) { shot("13-lock-screen-first"); allow.tap(); sleep(3) }
        shot("13-lock-screen")
        let feed = springboard.buttons["Feed"].firstMatch
        if feed.waitForExistence(timeout: 5) {
            // it eats for 5 seconds, then purrs; a busy virtual iPhone starts late and can miss the first
            let fed = NSPredicate(format: "label IN {'Crunch, crunch', 'Purrrr'}")
            var ate = false
            for _ in 1...3 where !ate {     // seconds after installing, iOS may not know the app's buttons yet
                feed.tap()
                ate = springboard.staticTexts.matching(fed).firstMatch.waitForExistence(timeout: 45)
            }
            shot("14-lock-screen-feed")
            XCTAssert(ate, "the Feed button did nothing")
        } else {
            XCTFail("the cat is not on the Lock Screen")
        }

        app.activate(); sleep(2)
        toggle.tap(); sleep(1)
        XCTAssertEqual(toggle.value as? String, "Off")
        XCUIDevice.shared.press(.home); sleep(2); shot("15-live-off")
    }

    /// The cat walks in a small window while another app is open.
    func testFloatingWindow() throws {
        app.launchArguments = ["-cat", "orange"]
        app.launch()
        XCTAssert(room.waitForExistence(timeout: 20))
        let float = place("float")
        float.tap(); sleep(1); shot("30-float-starting"); sleep(7)
        if app.alerts["The floating window did not open"].exists {
            shot("30-float-problem")
            throw XCTSkip("this virtual iPhone has no floating windows")
        }
        shot("30-float-app")
        XCTAssertEqual(float.value as? String, "On")
        XCUIDevice.shared.press(.home)
        for i in 1...5 { sleep(4); shot("31-float-home-\(i)") }
        let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
        safari.launch(); sleep(6); shot("32-float-safari")
        app.activate(); sleep(2)
        XCTAssertEqual(float.value as? String, "On", "it closed while another app was open")
        float.tap(); sleep(2)
        XCTAssertEqual(float.value as? String, "Off"); shot("33-float-off")
    }

    /// Adds the widget to the Home Screen and pets it there. Apple's own screens change between versions.
    func testWidget() throws {
        app.launch(); sleep(1)
        XCUIDevice.shared.press(.home); sleep(1)
        springboard.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.72)).press(forDuration: 2.5); sleep(1)
        let edit = springboard.buttons["Edit"].firstMatch
        if edit.waitForExistence(timeout: 4) { edit.tap(); sleep(1) }
        let add = springboard.buttons["Add Widget"].firstMatch
        guard add.waitForExistence(timeout: 4) else { shot("20-no-add-widget"); throw XCTSkip("no Add Widget button") }
        add.tap(); sleep(3)
        // the App Library, off to the side, has a search field too
        let search = springboard.searchFields.matching(NSPredicate(format: "identifier != 'dewey-search-field'")).firstMatch
        guard search.waitForExistence(timeout: 6) else { shot("20-no-search"); throw XCTSkip("no search field") }
        search.tap(); sleep(2)
        if !springboard.keyboards.firstMatch.exists { search.tap(); sleep(2) }
        search.typeText("Desktop Cat"); sleep(3); shot("20-gallery")
        let found = springboard.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'Desktop Cat' AND NOT (elementType == 45)"))
        _ = found.firstMatch.waitForExistence(timeout: 10)
        let ours = found.allElementsBoundByIndex.last { $0.isHittable && $0.frame.minY > 125 }
        guard let ours else { shot("20-not-found"); throw XCTSkip("the widget is not in the search results") }
        ours.tap(); sleep(3); shot("21-widget-choice")
        let place = springboard.buttons.matching(NSPredicate(format: "label CONTAINS 'Add Widget'")).firstMatch
        guard place.waitForExistence(timeout: 4) else { throw XCTSkip("no button to place it") }
        place.tap(); sleep(2)
        XCUIDevice.shared.press(.home); sleep(3); shot("22-widget-home")
        let widget = springboard.buttons.matching(NSPredicate(format: "label CONTAINS 'Grey Tabby'")).firstMatch
        guard widget.waitForExistence(timeout: 4) else { throw XCTSkip("cannot find the placed widget") }
        widget.tap()
        let purring = springboard.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'Purrrr'")).firstMatch
        let purred = purring.waitForExistence(timeout: 15)
        shot("23-widget-petted")
        XCTAssert(purred, "petting the widget did nothing: \(widget.label)")

        // pick another cat
        springboard.buttons.matching(NSPredicate(format: "label CONTAINS 'Grey Tabby'")).firstMatch.press(forDuration: 1.5); sleep(1)
        let change = springboard.buttons["Edit Widget"].firstMatch
        guard change.waitForExistence(timeout: 5) else { shot("24-no-edit"); throw XCTSkip("no Edit Widget button") }
        change.tap(); sleep(2)
        // the widget behind it is called Grey Tabby too, so look for the row that says only that
        let rows = springboard.descendants(matching: .any).matching(NSPredicate(format: "label == 'Grey Tabby' OR label == 'Cat, Grey Tabby' OR value == 'Grey Tabby'"))
        _ = rows.firstMatch.waitForExistence(timeout: 40); sleep(1); shot("24-widget-edit")
        guard let row = rows.allElementsBoundByIndex.last(where: { $0.isHittable }) else {
            throw XCTSkip("cannot find the cat choice")
        }
        row.tap()
        let choices = springboard.descendants(matching: .any).matching(NSPredicate(format: "label == 'Orange Tabby'"))
        _ = choices.firstMatch.waitForExistence(timeout: 40); sleep(1); shot("25-widget-cats")
        let orange = choices.allElementsBoundByIndex.last { $0.isHittable }
        guard let orange else { throw XCTSkip("cannot find the orange cat") }
        orange.tap(); sleep(3); shot("25-widget-chosen")
        XCUIDevice.shared.press(.home); sleep(3)                  // closes the edit screen; once more would go to the first page
        let changed = springboard.buttons.matching(NSPredicate(format: "label CONTAINS 'Orange Tabby'")).firstMatch.waitForExistence(timeout: 60)
        shot("26-widget-orange")
        XCTAssert(changed, "the widget did not change its cat")
    }
}
