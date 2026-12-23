package io.github.kevin19e.desktopcat

import kotlin.math.PI
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

// The break cat, without any Android code, so it can be unit tested.

/**
 * Decides when it is time for a break. It counts only the time between touches, so the cat never comes in the
 * middle of a film or while the phone shows you the way. All times are in seconds.
 */
class BreakClock {
    enum class News { SOON, NOW }

    /** A break after this much use (0 = never), and how long it lasts. */
    var every = 0
    var rest = 300

    /** How long the phone was used since the last break. */
    var used = 0.0
        private set
    private var last = Double.NaN              // the last touch, or when the screen went off
    private var dark = false                   // the screen was off since the last touch
    private var later = 0.0                    // no break before this much use
    private var warned = false

    /** The screen was touched. [free]: the cat may come now (there is no call, no alarm, ...). */
    fun touched(now: Double, free: () -> Boolean = { true }): News? {
        val gap = now - last
        if (gap >= (if (dark) rest else max(rest, LONG_PAUSE))) {
            restart()                          // that was a break already
        } else if (!dark && gap < SHORT_PAUSE) {
            used += gap
        }
        last = now
        dark = false
        val due = max(every.toDouble(), later)
        if (every == 0 || used < due - (if (warned) 0 else WARNING)) return null
        if (!free()) {
            later = used + 2 * WARNING
            warned = false
            return null
        }
        if (warned) return News.NOW
        later = max(due, used + WARNING)
        warned = true
        return News.SOON
    }

    fun screenOff(now: Double) {
        if (dark) return
        last = now
        dark = true
    }

    fun restart() {
        used = 0.0
        later = 0.0
        warned = false
    }

    /** "5 more minutes" */
    fun snooze() {
        later = used + SNOOZE
        warned = false
    }

    private companion object {
        const val WARNING = 60
        const val SNOOZE = 300
        const val SHORT_PAUSE = 90             // longer without a touch is a film, not scrolling
        const val LONG_PAUSE = 300
    }
}

/** One cat at one moment: its picture, where its feet are, pixels per cat-unit, and which way it looks. */
data class Pose(
    val sheet: String,
    val index: Int,
    val x: Double,
    val y: Double,
    val unit: Double,
    val facing: Int,
    val squash: Double = 1.0,
)

/** A sleeping cat in cat-units: its length, its height, and how far the tip of its face is from the middle. */
private const val LENGTH = 126.0
const val SLEEPING_HEIGHT = 71.0
private const val FACE = 62.0
private const val ROW = 0.72                   // cats lie on each other's backs, not on their ears
private val ROWS = listOf(listOf(1), listOf(1, 1), listOf(2, 1), listOf(2, 2), listOf(2, 2, 1))
const val MOST_CATS = 5

/** Beds for one to five sleeping giants between [left] and [right], on the [floor] and at most [room] high. */
fun pile(count: Int, left: Double, right: Double, floor: Double, room: Double, facing: Int): List<Pose> {
    val rows = ROWS[count - 1]
    val alone = rows[0] == 1                   // one cat fills the screen, two lie cheek to cheek
    val wide = right - left
    val middle = (left + right) / 2
    val unit = min(wide * (if (alone) 1.47 else 0.8) / LENGTH, room / (SLEEPING_HEIGHT * (1 + ROW * (rows.size - 1))))
    val beds = ArrayList<Pose>()
    for ((row, cats) in rows.withIndex()) {
        val feet = floor - row * ROW * SLEEPING_HEIGHT * unit
        fun bed(tip: Double, side: Int) {
            beds += Pose("sleep", 1, tip - side * FACE * unit, feet, unit, side)
        }
        if (cats == 2) {
            for (side in listOf(facing, -facing)) bed(middle + side * 0.02 * wide, side)
        } else if (alone) {
            val side = if (row == 0) facing else -facing
            bed(middle + side * min(LENGTH / 2 * unit, 0.56 * wide), side)
        } else {
            bed(middle + facing * LENGTH / 2 * unit, facing)
        }
    }
    return beds
}

/**
 * The break as a little show: your cat jumps up and lands huge, friends drop onto it, and they sleep until the
 * time is over. Then the friends leave, and your cat shrinks back to its old place.
 */
class Nap(private val count: Int) {
    /** Where your small cat was, and where everyone sleeps (your cat first). They change when the phone is turned. */
    var home = Pose("jump", 0, 0.0, 0.0, 1.0, 1)
    var beds = listOf(home)
    var width = 0.0
    var height = 0.0

    var time = 0.0
        private set

    /** Did a cat land in this moment? */
    var landed = false
        private set
    private var wokeAt = Double.NaN
    private var hurry = false

    val leaving get() = !wokeAt.isNaN()
    val gone get() = leaving && waking >= HOME + 0.05

    /** Everybody lies down: a few pictures per second are enough. */
    val still get() = !leaving && time > landing(count - 1) + 0.6
    val asleep get() = !leaving && time > landing(count - 1) + EYES_CLOSE
    private val waking get() = time - wokeAt + (if (hurry) LEAVE else 0.0)

    /** How dark it is around the cats, and how clear the words are (0 to 1). */
    val dim get() = if (leaving) 1 - ramp(waking, LEAVE, HOME) else ramp(time, 0.1, LANDING)
    val words get() = if (leaving) 1 - ramp(time - wokeAt, 0.0, 0.25) else ramp(time, 1.2, 1.55)

    fun update(seconds: Double) {
        val before = time
        time += seconds.coerceIn(0.0, 0.1)
        landed = !leaving && (0 until count).any { landing(it) > before && landing(it) <= time }
    }

    /** The time is over, or ([hurry]) you do not want a break now. */
    fun leave(hurry: Boolean) {
        if (leaving) return
        this.hurry = hurry
        wokeAt = time
    }

    /** What a cat does now (0 = yours), or null if it is not here. */
    fun pose(cat: Int): Pose? = when {
        cat == 0 -> if (leaving) wakeUp() else comeIn()
        leaving -> if (wokeAt < landing(cat)) null else runOff(cat)
        else -> dropIn(cat)
    }

    private fun comeIn(): Pose = when {
        time < JUMP -> home.copy(sheet = "jump", index = 0)
        time < LANDING -> leap(home, beds[0], (time - JUMP) / (LANDING - JUMP))
        else -> settle(beds[0], time - LANDING, 0)
    }

    private fun dropIn(cat: Int): Pose? {
        val bed = beds[cat]
        val t = time - landing(cat)
        if (t < -DROP) return null
        if (t >= 0) return settle(bed, t, cat)
        val fallen = 1 + t / DROP
        return bed.copy(sheet = "jump", index = 2, y = bed.y * fallen * fallen)
    }

    /** Lands with a thud, lies down, closes its eyes. */
    private fun settle(bed: Pose, t: Double, cat: Int): Pose {
        if (t < 0.26) return bed.copy(sheet = "jump", index = 3, squash = 1 - 0.14 * sin(t / 0.26 * PI))
        if (t < EYES_CLOSE) return bed.copy(sheet = "sleep", index = 0)
        val breath = (t - EYES_CLOSE + cat * 1.7) % 4.2
        return bed.copy(sheet = "sleep", index = if (breath < 1) 1 else if (breath in 2.0..3.2) 3 else 2)
    }

    private fun wakeUp(): Pose {
        val bed = beds[0]
        val t = waking
        return when {
            t < 0.45 -> bed.copy(sheet = "wake", index = 0)
            t < 1.0 -> bed.copy(sheet = "wake", index = 1)
            t < LEAVE -> bed.copy(sheet = "wake", index = 2)          // a good stretch
            t < LEAVE + 0.2 -> bed.copy(sheet = "jump", index = 0)
            t < HOME -> leap(bed, home, (t - LEAVE - 0.2) / (HOME - LEAVE - 0.2))
            else -> home.copy(sheet = "jump", index = 3)
        }
    }

    /** Friends jump down to the nearer side, the top of the pile first. */
    private fun runOff(cat: Int): Pose {
        val bed = beds[cat]
        val t = waking - (if (hurry) LEAVE else 1.1 + 0.15 * (count - 1 - cat))
        if (t < 0) return bed.copy(sheet = "wake", index = if (waking < 0.3 + 0.1 * cat) 0 else 1)
        val side = if (bed.x < width / 2) -1 else 1
        return bed.copy(
            sheet = "jump", index = if (t < 0.3) 1 else 2, facing = side,
            x = bed.x + side * t * width * 1.2, y = bed.y - height * (0.5 * t - 1.7 * t * t),
        )
    }

    private fun leap(from: Pose, to: Pose, part: Double): Pose {
        val p = part * part * (3 - 2 * part)
        return from.copy(
            sheet = "jump", index = if (part < 0.5) 1 else 2,
            x = from.x + (to.x - from.x) * p,
            y = from.y + (to.y - from.y) * p - height * 0.64 * part * (1 - part),
            unit = from.unit * (to.unit / from.unit).pow(p),
        )
    }

    private fun landing(cat: Int) = if (cat == 0) LANDING else 1.75 + 0.42 * (cat - 1)

    private fun ramp(t: Double, from: Double, to: Double) = ((t - from) / (to - from)).coerceIn(0.0, 1.0)

    private companion object {
        const val JUMP = 0.22                  // it crouches first
        const val LANDING = 0.92
        const val DROP = 0.4
        const val EYES_CLOSE = 1.4             // after landing
        const val LEAVE = 1.9                  // after waking up and stretching
        const val HOME = 2.75
    }
}
