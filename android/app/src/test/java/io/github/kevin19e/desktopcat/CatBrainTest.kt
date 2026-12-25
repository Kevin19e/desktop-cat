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

    @Test fun theBowlAndTheBallAreAlwaysOnScreen() {
        for (x in listOf(120.0, 500.0, 960.0)) for (seed in 1..20) for (ball in listOf(false, true)) {
            val brain = cat("orange", seed)
            brain.run(seed.toDouble())
            brain.place(x, 2300.0)
            if (brain.sleeping || brain.state == State.WAKE) continue
            if (ball) brain.play() else brain.feed()
            assertEquals(!ball, brain.showBowl)
            assertTrue(brain.x + brain.facing * (if (ball) 112 else 105) * phone.unit in 0.0..1080.0)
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

    // --------------------------------------------------------------- the phone
    @Test fun dancesToMusicAndStaysInPlace() {
        for (name in PERSONALITIES.keys) {
            val brain = cat(name)
            brain.run(1.0)
            brain.dance()
            assertEquals(State.DANCE, brain.state)
            val x = brain.x
            var highest = 0.0
            val pictures = mutableSetOf<Pair<String, Int>>()
            val sides = mutableSetOf<Int>()
            brain.run(7.2) {
                assertEquals(State.DANCE, brain.state)
                assertEquals(x, brain.x, 0.0)
                assertTrue(brain.lift >= 0)
                highest = maxOf(highest, brain.lift)
                pictures += brain.anim.sheet to brain.anim.index
                sides += brain.facing
            }
            assertTrue(highest > 25)
            assertEquals(5, pictures.size)
            assertEquals(2, sides.size)
            assertTrue("note" in brain.effects)
            brain.run(0.5)
            assertEquals(State.HAPPY, brain.state)
            assertEquals(0.0, brain.lift, 0.0)
        }
    }

    @Test fun whileMusicPlaysItDancesNowAndThen() {
        fun dances(music: Boolean): Int {
            val brain = cat("tabby", 5)
            brain.music = music
            var n = 0
            var before = brain.state
            brain.run(3600.0) {
                if (brain.state == State.DANCE && before != State.DANCE) n++
                before = brain.state
            }
            return n
        }
        assertEquals(0, dances(false))
        assertTrue(dances(true) in 5..120)
    }

    @Test fun nothingOnThePhoneWakesACatYouPutToSleep() {
        val brain = cat()
        brain.run(1.0)
        brain.sleep()
        assertTrue(brain.toldToSleep)
        brain.dance()
        brain.charge()
        brain.hunt()
        brain.tire(true)
        brain.run(60.0)
        assertTrue(brain.toldToSleep)
        val napping = cat()                                // but its own nap can wait
        napping.run(1.0)
        napping.tire(true)
        assertTrue(napping.sleeping && !napping.toldToSleep)
        assertTrue("battery" in napping.effects)
        napping.tire(false)
        napping.charge()
        napping.run(4.0)
        assertEquals(State.EAT, napping.state)
    }

    @Test fun atNightASleepingCatSleepsOnUnlessYouShakeIt() {
        val night = phone.copy(night = true)
        val brain = cat()
        brain.run(1.0, night)
        brain.tire(true)                                   // it lies down by itself
        assertTrue(brain.sleeping && !brain.toldToSleep)
        brain.charge()
        brain.dance()
        brain.hunt()
        brain.lightOff()
        brain.run(10.0, night)
        assertTrue(brain.sleeping)
        brain.shake()
        assertEquals(State.FALL, brain.state)
    }

    @Test fun theChargerIsFood() {
        val brain = cat()
        brain.run(1.0)
        brain.sounds.clear()
        brain.charge()
        assertTrue(brain.showBowl && "bolt" in brain.effects)
        assertFalse("meow" in brain.sounds)                // it does not wake anybody at night
        brain.run(6.0)
        assertFalse(brain.showBowl)
    }

    @Test fun aLowBatteryMakesItSleepy() {
        fun asleep(weak: Boolean): Int {
            val brain = cat("orange")
            brain.run(1.0)
            brain.tire(weak)
            var n = 0
            brain.run(1200.0) {
                if (brain.sleeping) n++
                if (weak) assertFalse(brain.state in setOf(State.RUN, State.PLAY))
            }
            return n
        }
        assertEquals(0, asleep(false))                     // not tired yet
        assertTrue(asleep(true) > 10_000)                  // of 24,000 moments
    }

    @Test fun itHuntsTheLightButNeverLeavesTheScreen() {
        // also a large cat, which has little room to run
        for (w in listOf(phone, phone.copy(unit = 2.8))) for (seed in 1..30) for (at in listOf(0.0, 0.5, 1.0)) {
            val lo = 60 * w.unit
            val hi = 1080 - lo
            val brain = cat("orange", seed)
            brain.run(0.1, w)
            brain.place(lo + at * (hi - lo), 2300.0)
            brain.hunt()
            assertEquals(State.HUNT, brain.state)
            var lit = 0
            var from: Double? = null                       // where it was when the light came
            var seconds = 0.0
            while (brain.state == State.HUNT && seconds < 60) {
                brain.update(0.033, w)
                seconds += 0.033
                assertTrue(brain.x in lo..hi && brain.y in 2300 - 75 * w.unit..2300.0)
                val light = brain.light
                if (light != null) {
                    lit++
                    if (from == null) from = brain.x
                    assertTrue("$light", light in 0.0..1080.0)
                    assertTrue(kotlin.math.abs(light - brain.x) <= (LIGHT_AHEAD + 5) * w.unit)
                } else if (from != null) {                 // it ran after it, it did not jump on the spot
                    assertTrue("$seed ${w.unit} $at", kotlin.math.abs(brain.x - from) > 100 * w.unit)
                    from = null
                }
            }
            assertTrue("$seconds", seconds in 4.0..25.0)
            assertTrue(lit > 20)
            assertEquals(State.LOOK, brain.state)
            assertEquals("?", brain.effects.last())
            assertEquals(null, brain.light)
        }
    }

    @Test fun theLightGoesOffOrTheCatMustStay() {
        val brain = cat()
        brain.run(0.1)
        brain.hunt()
        brain.run(1.0)
        brain.lightOff()
        assertEquals(State.LOOK, brain.state)
        val staying = phone.copy(wander = false)
        val calm = cat()
        calm.run(0.1, staying)
        val x = calm.x
        calm.hunt()
        assertTrue("!" in calm.effects)
        calm.run(10.0, staying)
        assertEquals(x, calm.x, 0.0)
        val sleepy = cat()                                 // off again before it is awake
        sleepy.run(1.0)
        sleepy.tire(true)
        sleepy.tire(false)
        sleepy.hunt()
        sleepy.lightOff()
        sleepy.run(4.0)
        assertFalse(sleepy.state == State.HUNT)
    }

    @Test fun turningThePhoneInTheMiddleOfAJumpEndsWell() {
        val sideways = World(0.0, 60.0, 2300.0, 1000.0, unit = 2.0, wander = false)
        for (steps in 1..150 step 7) {
            val brain = cat("orange", steps)
            brain.run(0.1)
            brain.hunt()
            repeat(steps) { brain.update(0.033, phone) }
            brain.run(20.0, sideways)
            assertEquals("$steps", 1000.0, brain.y, 0.0)
            assertFalse(brain.state == State.HUNT)
        }
        for (steps in 1..150 step 7) {                     // and upright again: it does not go on hunting in mid-air
            val wide = sideways.copy(wander = true)
            val brain = cat("orange", steps)
            brain.run(0.1, wide)
            brain.hunt()
            repeat(steps) { brain.update(0.033, wide) }
            assertEquals(State.HUNT, brain.state)
            brain.run(0.5, phone)
            assertFalse("$steps", brain.state == State.HUNT)
            while (brain.state == State.FALL) brain.update(0.05, phone)
            assertEquals("$steps", 2300.0, brain.y, 0.0)
        }
        val brain = cat("orange")                          // the same for an ordinary jump
        while (brain.state != State.JUMP) brain.update(0.05, phone)
        brain.update(0.2, phone)
        brain.run(3.0, sideways)
        assertFalse(brain.state == State.JUMP)
        assertEquals(1000.0, brain.y, 0.0)
    }

    @Test fun shakingMakesItDizzy() {
        val brain = cat()
        brain.run(1.0)
        brain.sleep()
        brain.shake()
        assertEquals(State.FALL, brain.state)
        var highest = brain.y
        brain.run(0.9) { highest = minOf(highest, brain.y) }
        assertTrue("$highest", highest < 2300 - 80 * phone.unit)
        assertEquals(State.DIZZY, brain.state)
        brain.shake()
        assertEquals(State.DIZZY, brain.state)
        brain.run(3.2)
        assertEquals("hmph", brain.effects.last())
        assertEquals(State.LOOK, brain.state)
        val floating = phone.copy(gravity = false)
        val high = cat()
        high.place(500.0, 900.0)
        high.run(0.1, floating)
        high.shake()
        assertEquals(State.DIZZY, high.state)
        high.run(2.0, floating)
        assertEquals(900.0, high.y, 0.0)
    }

    @Test fun itSaysThatABreakComesAndIsHappyAfterwards() {
        val brain = cat()
        brain.run(1.0)
        brain.announceBreak()
        assertTrue(brain.effects.any { it.startsWith(SAY) })
        assertEquals("wake", brain.anim.sheet)
        brain.run(5.0)
        for (more in listOf(true, false)) {                // it only promises a friend when one will come
            brain.effects.clear()
            brain.backFromBreak(rested = true, more = more, asleep = false)
            assertEquals("jump" to 3, brain.anim.sheet to brain.anim.index)      // it lands like the big cat did
            brain.run(0.4)
            assertEquals(State.HAPPY, brain.state)
            assertEquals(more, "friend" in brain.effects.first { it.startsWith(SAY) })
        }
        brain.effects.clear()
        brain.backFromBreak(rested = false, more = true, asleep = false)
        brain.run(0.4)
        assertEquals(State.SIT, brain.state)
        assertTrue(brain.effects.isEmpty())
        brain.backFromBreak(rested = false, more = true, asleep = true)
        brain.run(0.4)
        assertTrue(brain.toldToSleep)
    }

    @Test fun itIsHappyAfterABreakAlsoWhenThePhoneWasTurned() {
        val brain = cat()
        brain.run(1.0)
        brain.crouch()
        assertEquals("jump" to 0, brain.anim.sheet to brain.anim.index)
        brain.backFromBreak(rested = true, more = true, asleep = false)
        val deeper = phone.copy(floor = phone.floor + 300)                       // now there is more room below it
        brain.run(0.2, deeper)
        assertEquals(State.FALL, brain.state)
        brain.run(2.0, deeper)
        assertEquals(State.HAPPY, brain.state)
        assertTrue(brain.effects.any { it.startsWith(SAY) })
    }

    @Test fun personalitiesOnlyUseKnownBehaviours() {
        assertEquals(5, PERSONALITIES.size)
        PERSONALITIES.values.forEach { assertTrue(WEIGHTS.keys.containsAll(it.likes.keys)) }
    }
}
