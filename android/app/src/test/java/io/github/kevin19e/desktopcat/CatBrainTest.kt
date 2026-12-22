package io.github.kevin19e.desktopcat

import kotlin.random.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CatBrainTest {
    private val phone = World(0.0, 60.0, 1080.0, 2300.0, unit = 2.0)

    private fun cat(name: String = "tabby", seed: Int = 1) =
        CatBrain(PERSONALITIES.getValue(name), Random(seed)).apply { place(500.0, 2300.0) }

    private fun CatBrain.run(seconds: Double, w: World = phone, check: () -> Unit = {}) {
        repeat((seconds / 0.05).toInt()) {
            update(0.05, w)
            check()
        }
    }

    @Test fun everyCatStaysOnScreenForAnHour() {
        for (name in PERSONALITIES.keys) {
            val seen = mutableSetOf<State>()
            val brain = cat(name)
            brain.run(3600.0) {
                seen += brain.state
                assertTrue(brain.x in 120.0..960.0)
                assertTrue(brain.y in 2100.0..2300.0)
            }
            assertTrue("$name: $seen", seen.containsAll(listOf(State.IDLE, State.SIT, State.WALK, State.SLEEP)))
        }
    }

    @Test fun fluffySleepsMoreThanOrange() {
        fun asleep(name: String): Int {
            var n = 0
            val brain = cat(name)
            brain.run(4 * 3600.0) { if (brain.sleeping) n++ }
            return n
        }
        assertTrue(asleep("fluffy") > 2 * asleep("orange"))
    }

    @Test fun theBowlIsAlwaysOnScreen() {
        for (x in listOf(120.0, 500.0, 960.0)) for (seed in 1..20) {
            val brain = cat("orange", seed)
            brain.run(seed.toDouble())
            brain.place(x, 2300.0)
            if (brain.sleeping || brain.state == State.WAKE) continue
            brain.feed()
            assertTrue(brain.showBowl)
            assertTrue(brain.x + brain.facing * 105 * phone.unit in 0.0..1080.0)
        }
    }

    @Test fun stayStopsItAndStrollStartsIt() {
        val brain = cat()
        brain.run(1.0)
        brain.stroll()
        assertTrue(brain.state == State.WALK || brain.state == State.LOOK)
        brain.stay()
        val x = brain.x
        brain.run(600.0, phone.copy(wander = false))
        assertEquals(x, brain.x, 0.0)
    }

    @Test fun focusNapsAgainAfterPetting() {
        val brain = cat()
        brain.run(1.0)
        brain.startFocus()
        brain.run(5.0)
        assertTrue(brain.sleeping)
        brain.welcomeBack()                              // unlocking the phone does not wake it
        assertTrue(brain.sleeping)
        brain.pet()
        brain.run(4.0)
        assertEquals(State.HAPPY, brain.state)
        brain.run(60.0)
        assertTrue(brain.sleeping)
        brain.stopFocus()
        brain.run(4.0)
        assertFalse(brain.sleeping)
    }

    @Test fun friendshipGrowsALittleEveryDay() {
        val friend = Friend()
        assertEquals("New friends", friend.title)
        assertEquals(1, (1..50).count { friend.add("feed", "day 1") })
        assertEquals(Friend.PER_DAY, friend.points)
        assertEquals("Good friends", friend.title)
        for (day in 2..30) repeat(50) { friend.add("play", "day $day") }
        assertEquals("Inseparable", friend.title)
        assertEquals(0, friend.missing)
        assertEquals("Mimi the cat", Friend.cleanName("  Mimi   the cat "))
        assertEquals(20, Friend.cleanName("x".repeat(99)).length)
    }

    @Test fun itWaitsNextToItsMenu() {
        val brain = cat("orange")
        while (brain.state != State.WALK) brain.update(0.05, phone)
        brain.waitForYou()
        val x = brain.x
        brain.run(10.0)
        assertEquals(x, brain.x, 0.0)
    }

    @Test fun droppedCatFallsToTheFloor() {
        val brain = cat()
        brain.pickUp()
        brain.carryTo(400.0, 900.0)
        brain.update(0.05, phone)
        assertEquals(900.0, brain.y, 0.0)
        brain.letGo(2000.0, -1000.0, phone)
        assertEquals(State.FALL, brain.state)
        brain.run(3.0)
        assertEquals(2300.0, brain.y, 0.0)
    }

    @Test fun aSpeedThatIsNotANumberDoesNotLoseTheCat() {
        for ((sx, sy) in listOf(Double.NaN to 0.0, 0.0 to Double.NaN, Double.NaN to Double.NaN, Double.POSITIVE_INFINITY to Double.NEGATIVE_INFINITY)) {
            val brain = cat()
            brain.pickUp()
            brain.carryTo(400.0, 900.0)
            brain.letGo(sx, sy, phone)
            brain.run(3.0)
            assertTrue("$sx $sy: ${brain.x}", brain.x in phone.left..phone.right)
            assertEquals(2300.0, brain.y, 0.0)
        }
        val lost = cat()
        lost.pickUp()
        lost.carryTo(Double.NaN, Double.NaN)
        lost.run(1.0)
        assertTrue(lost.x in phone.left..phone.right)
    }

    @Test fun withoutGravityItStaysWhereYouPutIt() {
        val floating = phone.copy(gravity = false, wander = false)
        val brain = cat()
        brain.pickUp()
        brain.carryTo(400.0, 900.0)
        brain.letGo(0.0, 0.0, floating)
        brain.run(60.0, floating)
        assertEquals(900.0, brain.y, 0.0)
    }

    @Test fun pettingAndPatience() {
        val brain = cat("tuxedo")
        brain.pet()
        assertEquals(State.HAPPY, brain.state)
        assertTrue("heart" in brain.effects && "purr" in brain.sounds)
        repeat(4) { brain.pet() }
        assertEquals("hmph", brain.effects.last())
        assertEquals(State.LOOK, brain.state)
    }

    @Test fun feedingASleepingCatWakesItFirst() {
        val brain = cat()
        brain.sleep()
        brain.run(3600.0)
        assertTrue(brain.sleeping)
        brain.feed()
        assertEquals(State.WAKE, brain.state)
        brain.run(3.0)
        assertTrue(brain.showBowl)
        brain.run(6.0)
        assertFalse(brain.showBowl)
    }

    @Test fun greetsYouWhenYouComeBack() {
        val brain = cat()
        brain.place(200.0, 2300.0)
        brain.run(0.1)
        brain.sleep()
        brain.run(1.0)
        brain.welcomeBack()
        brain.run(6.0)
        assertEquals(540.0, brain.x, 5.0)
        assertTrue("heart" in brain.effects)
    }

    @Test fun turningThePhoneMovesTheCatBackOnScreen() {
        val brain = cat()
        brain.place(1000.0, 2300.0)
        brain.run(3.0, World(0.0, 60.0, 800.0, 1000.0, unit = 2.0))
        assertTrue(brain.x <= 680.0)
        assertEquals(1000.0, brain.y, 0.0)
    }

    @Test fun personalitiesOnlyUseKnownBehaviours() {
        assertEquals(5, PERSONALITIES.size)
        PERSONALITIES.values.forEach { assertTrue(WEIGHTS.keys.containsAll(it.likes.keys)) }
    }
}
