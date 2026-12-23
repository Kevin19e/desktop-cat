package io.github.kevin19e.desktopcat

/** Which sprite frames, in what order, for how long. Mirrors desktop_cat/animation.py. */
class AnimSpec(
    val sheet: String,
    val frames: IntArray,
    val seconds: DoubleArray,
    val loop: Boolean = true,
    val loopFrom: Int = 0,
) {
    init { require(frames.size == seconds.size && frames.isNotEmpty()) { sheet } }
}

private fun even(sheet: String, count: Int, seconds: Double) =
    AnimSpec(sheet, IntArray(count) { it }, DoubleArray(count) { seconds })

val SPECS: Map<String, AnimSpec> = mapOf(
    "idle" to AnimSpec("idle", intArrayOf(0, 1, 0, 2, 3, 2), doubleArrayOf(0.9, 0.18, 0.7, 0.8, 0.8, 0.5)),
    "sit" to AnimSpec("sit", intArrayOf(0, 1, 2, 1), doubleArrayOf(1.1, 0.9, 1.4, 0.7)),
    "look" to AnimSpec("look_around", intArrayOf(0, 1, 2, 3), doubleArrayOf(0.7, 0.7, 0.8, 1.0), loop = false),
    "walk" to even("walk", 6, 0.11),
    "run" to even("run", 6, 0.07),
    "sleep" to AnimSpec("sleep", intArrayOf(0, 1, 2, 3, 2), doubleArrayOf(1.4, 1.0, 1.0, 1.2, 1.0), loopFrom = 1),
    "wake" to AnimSpec("wake", intArrayOf(0, 1, 2, 3), doubleArrayOf(0.5, 0.5, 0.9, 0.6), loop = false),
    "stretch" to AnimSpec("wake", intArrayOf(3, 2, 3), doubleArrayOf(0.35, 1.3, 0.35), loop = false),
    "play" to AnimSpec("play", intArrayOf(0, 1, 2, 3), doubleArrayOf(0.22, 0.22, 0.22, 0.3)),
    "happy" to AnimSpec("happy", intArrayOf(0, 1, 2, 3, 2, 1), doubleArrayOf(0.4, 0.35, 0.35, 0.5, 0.35, 0.35)),
    "carry" to AnimSpec("carry", intArrayOf(0, 1), doubleArrayOf(0.45, 0.45)),
)

class Animator {
    private var spec = SPECS.getValue("idle")
    private var pos = 0
    private var elapsed = 0.0
    private var held: Pair<String, Int>? = null
    var finished = false
        private set

    fun play(name: String) {
        spec = SPECS.getValue(name)
        pos = 0
        elapsed = 0.0
        finished = false
        held = null
    }

    /** Hold one frame (jumping and falling). */
    fun show(sheet: String, index: Int) {
        held = sheet to index
        finished = true
    }

    fun update(dt: Double) {
        if (held != null || finished) return
        elapsed += dt
        while (elapsed >= spec.seconds[pos]) {
            elapsed -= spec.seconds[pos]
            if (pos + 1 < spec.frames.size) {
                pos++
            } else if (spec.loop) {
                pos = spec.loopFrom
            } else {
                finished = true
                return
            }
        }
    }

    val sheet: String get() = held?.first ?: spec.sheet
    val index: Int get() = held?.second ?: spec.frames[pos]
}
