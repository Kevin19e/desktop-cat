import XCTest
@testable import DesktopCat

final class CatBrainTests: XCTestCase {
    private let room = World(right: 390, floor: 350)

    private func cat(_ kind: CatKind = .tabby, seed: UInt64 = 1) -> CatBrain {
        var state = seed &* 0x9E37_79B9_7F4A_7C15 | 1
        let brain = CatBrain(kind.personality) {           // repeatable chance (xorshift)
            state ^= state << 13
            state ^= state >> 7
            state ^= state << 17
            return Double(state >> 11) / Double(1 << 53)
        }
        brain.place(195, 350)
        return brain
    }

    private func run(_ brain: CatBrain, _ seconds: Double, _ world: World? = nil, check: () -> Void = {}) {
        for _ in 0..<Int(seconds / 0.05) {
            brain.update(0.05, world ?? room)
            check()
        }
    }

    func testEveryCatStaysInTheRoomForAnHour() {
        for kind in CatKind.allCases {
            var seen = Set<CatBrain.State>()
            let brain = cat(kind)
            run(brain, 3600) {
                seen.insert(brain.state)
                XCTAssert((60...330).contains(brain.x) && (250...350).contains(brain.y), "\(kind) \(brain.x) \(brain.y)")
            }
            XCTAssert(seen.isSuperset(of: [.idle, .sit, .walk, .sleep]), "\(kind): \(seen)")
        }
    }

    func testFluffySleepsMoreThanOrange() {
        func asleep(_ kind: CatKind) -> Int {
            var n = 0
            let brain = cat(kind)
            run(brain, 4 * 3600) { if brain.sleeping { n += 1 } }
            return n
        }
        XCTAssertGreaterThan(asleep(.fluffy), 2 * asleep(.orange))
    }

    func testDroppedCatFallsToTheFloor() {
        let brain = cat()
        brain.pickUp()
        brain.carry(to: 100, 90)
        brain.update(0.05, room)
        XCTAssertEqual(brain.y, 90)
        brain.letGo(900, -300, room)
        XCTAssertEqual(brain.state, .fall)
        run(brain, 3)
        XCTAssertEqual(brain.y, 350)
    }

    func testASpeedThatIsNotANumberDoesNotLoseTheCat() {
        for (x, y) in [(Double.nan, 0), (0, Double.nan), (Double.infinity, -Double.infinity)] {
            let brain = cat()
            brain.pickUp()
            brain.carry(to: 100, 90)
            brain.letGo(x, y, room)
            run(brain, 3)
            XCTAssert(brain.x >= 0 && brain.x <= room.right, "\(x) \(y): \(brain.x)")
            XCTAssertEqual(brain.y, 350)
        }
    }

    func testPettingWakesItAndTuxedoHasEnough() {
        let brain = cat(.tuxedo)
        brain.sleep()
        run(brain, 60)
        XCTAssert(brain.sleeping)
        brain.pet()
        run(brain, 3)
        XCTAssertEqual(brain.state, .happy)
        for _ in 0..<4 { brain.pet() }
        XCTAssertEqual(brain.state, .look)
        XCTAssert(brain.takeEffects().contains("hmph"))
    }

    func testTheBowlIsAlwaysInTheRoom() {
        for x in [60.0, 195, 330] {
            for seed in 1...20 {
                let brain = cat(.orange, seed: UInt64(seed))
                run(brain, Double(seed))
                brain.place(x, 350)
                if [.sleep, .wake].contains(brain.state) { continue }
                brain.feed()
                XCTAssert(brain.showBowl)
                XCTAssert((0...390).contains(brain.x + brain.facing * 105))
            }
        }
    }

    func testItComesWhenCalled() {
        let brain = cat()
        brain.update(0.05, room)
        brain.come(to: 300)
        while [.walk, .run].contains(brain.state) { brain.update(0.05, room) }
        XCTAssertEqual(brain.x, 300)
        brain.sleep()
        brain.come(to: 80)
        XCTAssert(brain.sleeping)
    }

    func testStayStopsItAndStrollStartsIt() {
        var still = room
        still.wander = false
        let brain = cat()
        run(brain, 1)
        brain.stroll()
        XCTAssert([.walk, .look].contains(brain.state))
        brain.stay()
        let x = brain.x
        run(brain, 600, still) { XCTAssertEqual(brain.x, x) }
    }

    func testFocusNapsAgainAfterPetting() {
        let brain = cat()
        run(brain, 1)
        brain.startFocus()
        run(brain, 5)
        brain.welcomeBack()
        XCTAssert(brain.sleeping)
        brain.pet()
        run(brain, 4)
        XCTAssertEqual(brain.state, .happy)
        run(brain, 60)
        XCTAssert(brain.sleeping)
        brain.stopFocus()
        run(brain, 4)
        XCTAssertFalse(brain.sleeping)
    }

    func testFriendshipGrowsALittleEveryDay() {
        var friend = Friend()
        XCTAssertEqual((1...50).filter { _ in friend.add("feed", on: "day 1") }.count, 1)
        XCTAssertEqual(friend.points, Friend.perDay)
        XCTAssertEqual(friend.title, "Good friends")
        for day in 2...30 { for _ in 0..<50 { _ = friend.add("play", on: "day \(day)") } }
        XCTAssertEqual(friend.title, "Inseparable")
        XCTAssertEqual(Friend.clean("  Mimi \n the cat "), "Mimi the cat")
        XCTAssertEqual(Friend.clean(String(repeating: "x", count: 99)).count, 20)
    }

    func testWithoutWalkingItStays() {
        var still = room
        still.wander = false
        let brain = cat(.orange)
        run(brain, 1800, still) { XCTAssertEqual(brain.x, 195) }
    }
}
