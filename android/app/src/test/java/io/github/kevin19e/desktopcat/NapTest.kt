package io.github.kevin19e.desktopcat

import io.github.kevin19e.desktopcat.BreakClock.News
import kotlin.math.sin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NapTest {
    // -------------------------------------------------------------------- the clock
    private var now = 1000.0

    private fun clock(minutes: Int = 30, rest: Int = 300) = BreakClock().apply {
        every = minutes * 60
        this.rest = rest
    }

    /** Touches the screen every [step] seconds, and tells after how many minutes something happened. */
    private fun BreakClock.scroll(minutes: Double, step: Double = 10.0, free: Boolean = true): List<Pair<Int, News>> {
        val news = ArrayList<Pair<Int, News>>()
        val start = now
        while (now < start + minutes * 60) {
            touched(now) { free }?.let {
                news += ((now - start) / 60).toInt() to it
                if (it == News.NOW) return news
            }
            now += step
        }
        return news
    }

    @Test fun aBreakAfterHalfAnHourWithAWarning() {
        assertEquals(listOf(29 to News.SOON, 30 to News.NOW), clock().scroll(60.0))
        assertEquals(listOf(0 to News.SOON, 1 to News.NOW), clock(minutes = 1).scroll(60.0))
        assertTrue(clock(minutes = 0).scroll(600.0).isEmpty())
    }

    @Test fun neverInTheMiddleOfAFilm() {
        val clock = clock()
        clock.scroll(28.0)
        now += 2 * 3600                                    // a film, without touching the screen
        assertNull(clock.touched(now))                     // and not right after it
        assertEquals(0.0, clock.used, 0.0)
        val slowly = clock()                               // a touch every two minutes is watching, too
        assertTrue(slowly.scroll(240.0, step = 120.0).isEmpty())
    }

    @Test fun aRealBreakCounts() {
        val clock = clock(rest = 60)
        clock.scroll(25.0)
        clock.screenOff(now)
        now += 30
        clock.touched(now)
        assertTrue(clock.used > 24 * 60)                   // too short
        clock.screenOff(now)
        now += 40
        clock.screenOff(now)                               // it lit up in between, nobody touched it
        now += 40
        clock.touched(now)
        assertEquals(0.0, clock.used, 0.0)
        clock.scroll(1.0)
        now += 70                                          // looking at the screen for a minute is no break
        clock.touched(now)
        assertTrue(clock.used > 60)
    }

    @Test fun waitsUntilYourCallIsOver() {
        val clock = clock()
        assertTrue(clock.scroll(50.0, free = false).isEmpty())
        val news = clock.scroll(10.0)
        assertEquals(listOf(News.SOON, News.NOW), news.map { it.second })
        assertTrue(news[1].first - news[0].first >= 1)
    }

    @Test fun fiveMoreMinutes() {
        val clock = clock()
        clock.scroll(60.0)
        clock.snooze()
        assertEquals(listOf(4 to News.SOON, 5 to News.NOW), clock.scroll(60.0))
        assertEquals(35.0, clock.used / 60, 0.5)
        clock.restart()
        assertEquals(listOf(29 to News.SOON, 30 to News.NOW), clock.scroll(60.0))
    }

    // --------------------------------------------------------------------- the pile
    @Test fun everyFaceIsOnTheScreen() {
        for ((wide, tall) in listOf(1080.0 to 2300.0, 720.0 to 1200.0, 1600.0 to 2500.0, 1400.0 to 1000.0)) {
            for (count in 1..MOST_CATS) for (facing in listOf(1, -1)) {
                val room = tall * 0.55
                val beds = pile(count, 0.0, wide, tall, room, facing)
                assertEquals(count, beds.size)
                assertEquals(facing, beds[0].facing)
                for (bed in beds) {
                    for (part in listOf(8, 54)) {          // from one eye to the other
                        assertTrue("$count cats on $wide: $bed", bed.x + bed.facing * part * bed.unit in 0.0..wide)
                    }
                    assertTrue(bed.y <= tall)
                    assertTrue(bed.y - SLEEPING_HEIGHT * bed.unit >= tall - room - 1)
                }
                assertEquals("two cats in one place", count, beds.map { it.x.toInt() to it.y.toInt() }.toSet().size)
            }
        }
        assertTrue(126 * pile(1, 0.0, 1080.0, 2300.0, 1500.0, 1)[0].unit > 1080)       // it really is huge
    }

    // --------------------------------------------------------------------- the show
    private val small = Pose("jump", 0, 800.0, 2300.0, 1.8, -1)

    private fun nap(count: Int) = Nap(count).apply {
        home = small
        width = 1080.0
        height = 2400.0
        beds = pile(count, 0.0, 1080.0, 2300.0, 1300.0, -1)
    }

    private fun Nap.play(seconds: Double, check: () -> Unit = {}) = repeat((seconds * 60).toInt()) {
        update(1 / 60.0)
        check()
    }

    private fun assertAt(where: Pose, pose: Pose?) {
        assertNotNull(pose)
        assertEquals(where.x, pose!!.x, 0.01)
        assertEquals(where.y, pose.y, 0.01)
        assertEquals(where.unit, pose.unit, 0.01)
    }

    @Test fun itGrowsSleepsAndShrinksBack() {
        for (count in 1..MOST_CATS) {
            val nap = nap(count)
            assertAt(small, nap.pose(0))                   // starts exactly where the small cat was
            assertEquals(0.0, nap.dim, 0.0)
            var landings = 0
            nap.play(5.0) { if (nap.landed) landings++ }
            assertEquals(count, landings)
            assertTrue(nap.still)
            assertEquals(1.0, nap.words, 0.0)
            for (cat in 0 until count) {
                assertAt(nap.beds[cat], nap.pose(cat))
                assertEquals("sleep", nap.pose(cat)!!.sheet)
            }
            nap.leave(hurry = false)
            assertFalse(nap.still)
            var seconds = 0
            while (!nap.gone && seconds++ < 600) nap.update(1 / 60.0)
            assertTrue(seconds in 120..240)
            assertAt(small, nap.pose(0))                   // and ends there
            assertEquals(0.0, nap.dim, 0.01)
            assertEquals(0.0, nap.words, 0.0)
            for (cat in 1 until count) assertTrue(nap.pose(cat)!!.y > 2400 + 60 * nap.beds[cat].unit)
        }
    }

    @Test fun itSnoresWithClosedEyes() {
        for (count in 1..MOST_CATS) {
            val nap = nap(count)
            while (!nap.asleep) nap.update(1 / 60.0)
            for (cat in 0 until count) assertTrue(nap.pose(cat)!!.index > 0)
            nap.leave(hurry = false)
            assertFalse(nap.asleep)
        }
    }

    @Test fun notNowIsQuick() {
        val nap = nap(5)
        nap.play(1.6)                                      // the last friends are not even here yet
        nap.leave(hurry = true)
        var frames = 0
        while (!nap.gone && frames < 600) {
            nap.update(1 / 60.0)
            frames++
            for (cat in 0 until 5) nap.pose(cat)?.let { assertTrue("$it", it.x.isFinite() && it.y.isFinite() && it.unit > 0) }
        }
        assertTrue("$frames", frames < 70)
        assertAt(small, nap.pose(0))
    }

    @Test fun onlyPicturesThatExist() {
        val frames = mapOf("sleep" to 4, "wake" to 4, "jump" to 4)
        val nap = nap(5)
        fun check() = (0 until 5).mapNotNull(nap::pose).forEach { assertTrue("$it", it.index in 0 until frames.getValue(it.sheet)) }
        nap.play(20.0, ::check)
        nap.leave(hurry = false)
        nap.play(3.0, ::check)
    }

    // ------------------------------------------------------------------- the shaking
    private fun ShakeDetector.feel(seconds: Double, from: Double = 0.0, force: (Double) -> Double): Int {
        var times = 0
        var t = from
        while (t < from + seconds) {
            if (feel((t * 1000).toLong(), 0f, force(t).toFloat(), 0f)) times++
            t += 0.06
        }
        return times
    }

    @Test fun onlyRealShakingCounts() {
        assertEquals(0, ShakeDetector().feel(60.0) { 9.8 })                        // on the table
        assertEquals(0, ShakeDetector().feel(60.0) { 9.8 + 4 * sin(it * 12) })     // walking
        assertEquals(0, ShakeDetector().feel(60.0) { if (it % 5 < 0.13) 40.0 else 9.8 })   // put down hard
        val shaken = ShakeDetector()
        assertEquals(1, shaken.feel(2.0) { 9.8 + 45 * sin(it * 25) })
        assertEquals(0, shaken.feel(3.0, from = 2.0) { 9.8 + 45 * sin(it * 25) })  // still dizzy
        assertEquals(1, shaken.feel(3.0, from = 10.0) { 9.8 + 45 * sin(it * 25) })
    }
}
