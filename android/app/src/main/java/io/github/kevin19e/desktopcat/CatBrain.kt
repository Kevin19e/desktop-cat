package io.github.kevin19e.desktopcat

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

private const val WALK_SPEED = 55.0
private const val RUN_SPEED = 190.0
private const val GRAVITY = 2400.0
private const val JUMP_HEIGHT = 70.0
const val HALF_WIDTH = 60.0
private const val HEADROOM = 125.0
private const val MAX_DT = 0.25
private const val TIRED = 0.35
private const val FOREVER = 1e9
private const val BEAT = 0.46                 // about 130 beats per minute suits most songs
private const val DIZZY_TIME = 3.2
const val LIGHT_AHEAD = 95.0                  // the spot of light always stays just out of reach
const val SAY = "say:"                        // starts an effect that is a sentence in a speech bubble

val WEIGHTS = mapOf(
    "idle" to 3.0, "sit" to 2.0, "look" to 1.0, "walk" to 2.0, "run" to 0.3, "play" to 0.4, "jump" to 0.2,
)

enum class State { IDLE, SIT, LOOK, WALK, RUN, SLEEP, WAKE, HAPPY, EAT, PLAY, JUMP, CARRY, FALL, LAND, DANCE, HUNT, DIZZY }

/** One beat of the dance: the picture, whether it turns around, and how high it hops. */
private class Step(val sheet: String, val index: Int, val turned: Boolean, val hop: Double)

private val DANCE = listOf(
    Step("happy", 1, false, 6.0), Step("happy", 2, false, 6.0), Step("happy", 1, true, 6.0), Step("happy", 2, true, 6.0),
    Step("follow", 1, false, 9.0), Step("follow", 2, true, 9.0), Step("follow", 1, false, 9.0), Step("jump", 1, false, 30.0),
)

/** The screen as the cat sees it, in pixels. [unit] = pixels per cat-unit (density x cat size). */
data class World(
    val left: Double,
    val top: Double,
    val right: Double,
    val floor: Double,
    val unit: Double,
    val wander: Boolean = true,
    val gravity: Boolean = true,
    val night: Boolean = false,
)

/**
 * What the cat does: a state machine without any Android code, so it can be unit tested.
 * A port of desktop_cat/behavior.py. (x, y) is where the cat's feet are.
 */
class CatBrain(var personality: Personality = Personality(), private val rng: Random = Random.Default) {
    var x = 0.0
        private set
    var y = 0.0
        private set
    var facing = 1
        private set
    var state = State.IDLE
        private set
    var showBowl = false
        private set
    val anim = Animator()

    /** Chance of a heart by itself (good friends). */
    var affection = 0.0
    /** You are working: it naps next to you. */
    var focusing = false
        private set

    /** Small moves on top of the pictures: up (in cat-units) and leaning over (in degrees, clockwise). */
    var lift = 0.0
        private set
    var tilt = 0.0
        private set
    /** Where the spot of light is that it hunts, or null. */
    var light: Double? = null
        private set
    /** Something plays on the phone: it dances now and then. */
    var music = false
    /** The phone's battery is low: it is tired as well. */
    var weak = false
        private set

    /** Sounds ("meow", "mew", ...) and effects ("heart", "zzz", ...) to show, oldest first. */
    val sounds = ArrayDeque<String>()
    val effects = ArrayDeque<String>()

    private var vx = 0.0
    private var vy = 0.0
    private var timer = 0.0
    private var duration = 3.0
    private var effectTimer = 0.0
    private var target = 0.0
    private var greetOnArrival = false
    private var afterWake: (() -> Unit)? = null
    private var jumpPhase = 0
    private var jumpBase = 0.0
    private var tiredness = 0.0
    private var spirits = 1.0             // 1 = just met you (lively) .. 0 = settled in
    private var petsInARow = 0
    private var beats = 0                 // how long it dances
    private var beat = -1
    private var lit = false               // the flashlight is on
    private var hunts = 0                 // how often it still runs after the light
    private var huntPhase = 0
    private var charging = false
    private var tossed = false
    private var afterLand: (() -> Unit)? = null
    private var world: World? = null

    init { enter(State.IDLE, "idle", 3.0) }

    val sleeping get() = state == State.SLEEP
    /** You put it to sleep, so it sleeps until you wake it. */
    val toldToSleep get() = sleeping && duration == FOREVER
    val moving get() = state in setOf(
        State.WALK, State.RUN, State.JUMP, State.FALL, State.CARRY, State.DANCE, State.HUNT, State.DIZZY,
    )
    val busy get() = state == State.CARRY || state == State.FALL

    fun place(x: Double, y: Double) {
        this.x = x
        this.y = y
    }

    private fun enter(next: State, animation: String?, seconds: Double = FOREVER) {
        state = next
        timer = 0.0
        effectTimer = 0.0
        duration = seconds
        greetOnArrival = false
        lift = 0.0
        tilt = 0.0
        light = null
        charging = false
        tossed = false
        if (next != State.FALL && next != State.LAND) afterLand = null
        if (animation != null) anim.play(animation)
    }

    private fun between(lo: Double, hi: Double) = lo + rng.nextDouble() * (hi - lo)

    // ------------------------------------------------------------------ commands
    /** Runs [action] now, or after waking up. */
    private fun whenAwake(action: () -> Unit) {
        when {
            busy -> return
            state == State.SLEEP || state == State.WAKE -> {
                afterWake = action
                wakeUp()
            }
            else -> action()
        }
    }

    fun pet() = whenAwake {
        petsInARow++
        if (petsInARow > personality.patience) {
            petsInARow = 0
            showBowl = false
            enter(State.LOOK, "look")
            effects += "hmph"
        } else {
            if (state == State.HAPPY) {
                duration += 1.5
            } else {
                showBowl = false
                enter(State.HAPPY, "happy", 3.5)
                sounds += "purr"
            }
            effects += "heart"
        }
    }

    /** The menu is open: sit still next to it. */
    fun waitForYou() {
        if (state == State.HUNT) y = jumpBase
        if (state in setOf(State.IDLE, State.LOOK, State.WALK, State.RUN, State.HUNT, State.DANCE)) enter(State.SIT, "sit", 20.0)
    }

    fun feed() = whenAwake {
        eat()
        sounds += "meow"
    }

    private fun eat() {
        makeRoom(105)                                      // for the bowl
        enter(State.EAT, "happy", 4.5)
        showBowl = true
    }

    /** At the edge of the screen it turns around for something that lies in front of it. */
    private fun makeRoom(ahead: Int) {
        world?.let { if (x + facing * ahead * it.unit !in it.left..it.right) facing = -facing }
    }

    fun play() = whenAwake {
        makeRoom(112)                                      // for the ball
        showBowl = false
        enter(State.PLAY, "play", between(4.0, 6.0))
        sounds += "chirp"
    }

    /** Stop here (Stay was chosen). */
    fun stay() {
        if (state == State.HUNT) y = jumpBase
        if (state in setOf(State.WALK, State.RUN, State.HUNT)) enter(State.SIT, "sit", between(5.0, 9.0))
    }

    /** Go for a walk now (Walk was chosen). */
    fun stroll() {
        val w = world ?: return
        if (state in setOf(State.IDLE, State.SIT, State.LOOK)) start("walk", w)
    }

    fun startFocus() {
        focusing = true
        afterWake = null
        sleep()                                            // if it is busy, it lies down afterwards
    }

    fun stopFocus(greet: Boolean = true) {
        focusing = false
        if (state == State.SLEEP) {
            afterWake = if (greet) ::greet else null
            wakeUp()
        } else if (greet) {
            welcomeBack()
        }
    }

    fun sleep() = goToSleep(FOREVER)

    private fun goToSleep(seconds: Double) {
        if (busy || state == State.SLEEP) return
        showBowl = false
        enter(State.SLEEP, "sleep", seconds)
    }

    fun wakeUp(quiet: Boolean = false) {
        if (state != State.SLEEP) return
        enter(State.WAKE, "wake")
        if (!quiet) sounds += "meow"
    }

    /** The phone was picked up again after a while. */
    fun welcomeBack() {
        if (focusing) return
        spirits = 1.0
        when (state) {
            State.SLEEP -> {
                afterWake = ::greet
                wakeUp(quiet = true)
            }
            State.CARRY, State.FALL, State.WAKE -> Unit
            else -> greet()
        }
    }

    private fun greet() {
        val w = world
        if (w != null && w.wander) {                       // come to where you will see it
            val middle = (w.left + w.right) / 2
            if (abs(middle - x) > 90 * w.unit) {
                walkTo(middle, running = true)
                greetOnArrival = true
                return
            }
        }
        sayHello()
    }

    private fun sayHello() {
        enter(State.HAPPY, "happy", 3.0)
        effects += "heart"
        effects += "mew"
        sounds += "mew"
    }

    // ----------------------------------------------------------------- the phone
    /** Something happened on the phone. It only reacts when it has nothing better to do. */
    private fun react(action: () -> Unit) {
        when (state) {
            State.SLEEP -> if (!toldToSleep && world?.night != true) {
                afterWake = action
                wakeUp(quiet = true)
            }
            State.IDLE, State.SIT, State.LOOK, State.WALK, State.RUN, State.HAPPY, State.LAND -> if (!focusing) action()
            else -> Unit
        }
    }

    fun dance(howLong: Int = 16) = react {
        beats = howLong
        beat = -1
        enter(State.DANCE, null)
        anim.show(DANCE[0].sheet, DANCE[0].index)
    }

    /** The phone was plugged in: something to eat for both of you. */
    fun charge() = react {
        eat()
        charging = true
        effects += "bolt"
    }

    /** The battery is low, or it is not low any more. */
    fun tire(low: Boolean) {
        val news = low && !weak
        weak = low
        if (news && !sleeping) react {
            goToSleep(between(60.0, 180.0))
            effects += "battery"
        }
    }

    /** The flashlight is on: that spot of light must be caught. */
    fun hunt() {
        lit = true
        react {
            if (!lit) return@react                         // it was off again before the cat was awake
            effects += "!"
            sounds += "chirp"
            if (world?.wander != true) {
                enter(State.LOOK, "look")                  // it stays where it is, but it can't look away
            } else {
                enter(State.HUNT, null)
                anim.show("jump", 0)
                hunts = 4
                huntPhase = 0
                jumpBase = y
            }
        }
    }

    fun lightOff() {
        lit = false
        if (state == State.HUNT) wonder()
    }

    private fun wonder() {
        y = jumpBase
        enter(State.LOOK, "look")
        effects += "?"
    }

    /** The phone was shaken: up it goes, and then everything turns. */
    fun shake() {
        if (focusing || busy || state == State.JUMP || state == State.HUNT || state == State.DIZZY) return
        val w = world ?: return
        afterWake = null
        sounds += "mew"
        if (!w.gravity) return spin()
        fall()
        tossed = true
        vx = between(-160.0, 160.0) * w.unit
        vy = -760 * w.unit
    }

    private fun spin() {
        showBowl = false
        enter(State.DIZZY, null)
        anim.show("look_around", 1)
    }

    /** A break comes soon: it stretches and tells you. */
    fun announceBreak() {
        effects += SAY + "Break in 1 minute"
        if (state in setOf(State.IDLE, State.SIT, State.LOOK, State.WALK, State.RUN, State.LAND)) enter(State.LOOK, "stretch")
    }

    /** Ready to grow. The big cat starts in this pose, so nobody sees them change places. */
    fun crouch() {
        enter(State.SIT, null)
        anim.show("jump", 0)
    }

    /**
     * It is small again, and it lands just like the big one did.
     * [rested]: you took the whole break. [more]: next time another cat comes, too. [asleep]: it was told to sleep.
     */
    fun backFromBreak(rested: Boolean, more: Boolean, asleep: Boolean) {
        showBowl = false
        afterWake = null
        land()
        afterLand = {
            if (rested) {
                enter(State.HAPPY, "happy", 4.0)
                effects += "heart"
                effects += SAY + if (more) "Good break! Next time I bring a friend" else "Good break!"
                sounds += "purr"
            } else {
                enter(State.SIT, "sit", between(5.0, 9.0))
                if (asleep) goToSleep(FOREVER)
            }
        }
    }

    private fun jump() {
        vx = facing * (if (state == State.WALK || state == State.RUN) 90.0 else 25.0)
        jumpBase = y
        jumpPhase = 0
        enter(State.JUMP, null)
        anim.show("jump", 0)
    }

    fun pickUp() {
        showBowl = false
        afterWake = null
        enter(State.CARRY, "carry")
        sounds += "mew"
    }

    fun carryTo(x: Double, y: Double) {
        if (state == State.CARRY) place(x, y)
    }

    /** Let go with this finger speed, in pixels per second. */
    fun letGo(speedX: Double, speedY: Double, w: World) {
        if (state != State.CARRY) return
        if (w.gravity && y < w.floor - 1) {
            fall()
            // Android sometimes measures a speed that is not a number
            vx = (if (speedX.isFinite()) speedX else 0.0).coerceIn(-900 * w.unit, 900 * w.unit) * 0.6
            vy = (if (speedY.isFinite()) speedY else 0.0).coerceIn(-900 * w.unit, 300 * w.unit) * 0.6
        } else {
            land()
        }
    }

    // -------------------------------------------------------------------- update
    fun update(seconds: Double, w: World) {
        val dt = seconds.coerceIn(0.0, MAX_DT)
        world = w
        if (!x.isFinite() || !y.isFinite()) {        // never lose the cat, whatever went wrong
            x = (w.left + w.right) / 2
            y = w.floor
            land()
        }
        anim.update(dt)
        timer += dt
        effectTimer += dt
        spirits = max(0.0, spirits - dt / 240)
        tiredness = if (state == State.SLEEP) {
            max(0.0, tiredness - dt / 200)
        } else {
            min(1.0, tiredness + dt * personality.sleepy * (if (w.night) 2.5 else 1.0) / 2700)
        }
        val inTheAir = busy || state == State.JUMP || state == State.HUNT && huntPhase == 2
        if (w.gravity && !inTheAir && y < w.floor - 1) {
            fall()                                          // the floor moved, e.g. the phone was turned
        }
        when (state) {
            State.IDLE, State.SIT -> if (timer >= duration) next(w)
            State.LAND -> if (timer >= duration) afterLand?.invoke() ?: next(w)
            State.LOOK -> if (anim.finished) next(w)
            State.WALK, State.RUN -> tickWalk(dt, w)
            State.SLEEP -> {
                if (every(1.8)) effects += if (weak && rng.nextInt(4) == 0) "battery" else "zzz"
                if (timer >= duration) wakeUp(quiet = true)
            }
            State.WAKE -> if (anim.finished) {
                val action = afterWake
                afterWake = null
                enter(State.IDLE, "idle", 2.0)
                action?.invoke()
            }
            State.HAPPY -> {
                if (every(0.6)) effects += "heart"
                if (timer >= duration) start("sit", w)
            }
            State.EAT -> {
                if (every(1.2)) {
                    sounds += "crunch"
                    if (charging) effects += "bolt"
                }
                if (timer >= duration) {
                    showBowl = false
                    enter(State.HAPPY, "happy", 2.0)
                    effects += "sparkle"
                    sounds += "purr"
                }
            }
            State.PLAY -> {
                if (every(1.4)) effects += "sparkle"
                if (timer >= duration) start("sit", w)
            }
            State.JUMP -> tickJump(dt, w)
            State.FALL -> tickFall(dt, w)
            State.CARRY -> Unit                             // follows the finger
            State.DANCE -> tickDance()
            State.HUNT -> tickHunt(dt, w)
            State.DIZZY -> tickDizzy()
        }
        if (state != State.CARRY) clamp(w)
    }

    private fun every(seconds: Double): Boolean {
        if (effectTimer < seconds) return false
        effectTimer = 0.0
        return true
    }

    private fun limits(w: World): Pair<Double, Double> {
        val half = HALF_WIDTH * w.unit
        val lo = w.left + half
        val hi = w.right - half
        return if (lo <= hi) lo to hi else (w.left + w.right).let { it / 2 to it / 2 }
    }

    private fun clamp(w: World) {
        val (lo, hi) = limits(w)
        if (x < lo || x > hi) {
            x = x.coerceIn(lo, hi)
            if (state == State.FALL) vx = -vx * 0.4         // bounce off the side of the screen
        }
        if (state == State.FALL || state == State.JUMP || state == State.HUNT) {
            y = min(y, w.floor)
        } else {
            y = if (w.gravity) w.floor else y.coerceIn(min(w.floor, w.top + HEADROOM * w.unit), w.floor)
        }
    }

    // ------------------------------------------------------------------ choosing
    private fun next(w: World) {
        petsInARow = 0
        if (focusing) return sleep()
        val names = when {
            !w.wander -> listOf("idle", "sit", "look")
            weak -> listOf("idle", "sit", "look", "walk")
            else -> WEIGHTS.keys.toList()
        }
        val options = names.map { it to WEIGHTS.getValue(it) * (personality.likes[it] ?: 1.0) }.toMutableList()
        if (weak || tiredness > TIRED) options += "sleep" to max(tiredness, if (weak) 1.0 else 0.0) * 6
        if (music) options += "dance" to 2.5
        if (!w.night && rng.nextDouble() < personality.chatty) {
            effects += "mew"
            sounds += "mew"
        } else if (rng.nextDouble() < affection) {
            effects += "heart"
        }
        var pick = rng.nextDouble() * options.sumOf { it.second }
        start(options.firstOrNull { pick -= it.second; pick <= 0 }?.first ?: "idle", w)
    }

    private fun start(choice: String, w: World) {
        val pace = personality.pace * (1 - 0.6 * spirits)    // lively at first, then it settles
        when (choice) {
            "idle" -> enter(State.IDLE, "idle", between(8.0, 20.0) * pace)
            "sit" -> enter(State.SIT, "sit", between(12.0, 35.0) * pace)
            "look" -> {
                enter(State.LOOK, "look")
                if (rng.nextDouble() < personality.curious) effects += "?"
            }
            "walk", "run" -> {
                val (lo, hi) = limits(w)
                val running = choice == "run"
                val far = if (running) between(150.0, 700.0) else between(30.0, 350.0)
                var side = if (rng.nextBoolean()) 1 else -1
                if (x + side * far * w.unit !in lo..hi) side = -side
                val goal = (x + side * far * w.unit).coerceIn(lo, hi)
                if (abs(goal - x) < 20 * w.unit) enter(State.LOOK, "look") else walkTo(goal, running)
            }
            "play" -> play()
            "jump" -> jump()
            "dance" -> dance(8)
            "sleep" -> {
                val nap = if (weak && !w.night) between(60.0, 180.0) else between(240.0, 600.0) * (if (w.night) 3 else 1)
                goToSleep(nap * personality.nap)
            }
        }
    }

    private fun walkTo(goal: Double, running: Boolean) {
        target = goal
        if (abs(goal - x) > 1) facing = if (goal > x) 1 else -1
        enter(if (running) State.RUN else State.WALK, if (running) "run" else "walk")
    }

    // -------------------------------------------------------------------- moving
    private fun tickWalk(dt: Double, w: World) {
        val step = (if (state == State.RUN) RUN_SPEED else if (weak) WALK_SPEED * 0.6 else WALK_SPEED) * w.unit * dt
        target = target.coerceIn(limits(w).first, limits(w).second)
        if (abs(target - x) > step) {
            facing = if (target > x) 1 else -1
            x += facing * step
            return
        }
        x = target
        when {
            greetOnArrival -> sayHello()
            rng.nextDouble() < 0.1 -> jump()
            else -> start(listOf("idle", "sit", "look").random(rng), w)
        }
    }

    private fun tickJump(dt: Double, w: World) {
        val s = w.unit
        when (jumpPhase) {
            0 -> if (timer >= 0.12) {                       // crouch
                jumpPhase = 1
                vy = -sqrt(2 * GRAVITY * s * JUMP_HEIGHT * s)
                anim.show("jump", 1)
                sounds += "hop"
            }
            1 -> {
                vy += GRAVITY * s * dt
                x += vx * s * dt
                y += vy * dt
                anim.show("jump", if (vy < 0) 1 else 2)
                if (y >= min(jumpBase, w.floor)) {          // the floor can move: the phone was turned
                    y = min(jumpBase, w.floor)
                    jumpPhase = 2
                    timer = 0.0
                    anim.show("jump", 3)
                }
            }
            else -> if (timer >= 0.22) next(w)
        }
    }

    private fun fall() {
        showBowl = false
        enter(State.FALL, null)
        anim.show("jump", 1)
        vx = 0.0
        vy = 0.0
    }

    private fun tickFall(dt: Double, w: World) {
        vy += GRAVITY * w.unit * dt
        x += vx * dt
        y += vy * dt
        vx *= max(0.0, 1 - 1.2 * dt)
        anim.show("jump", if (vy < 0) 1 else 2)
        if (y >= w.floor) {
            val hard = vy > 1400 * w.unit
            y = w.floor
            if (tossed) return spin()
            land()
            if (hard) effects += "!"
        }
    }

    private fun tickDance() {
        val now = (timer / BEAT).toInt()
        if (now >= beats) {
            enter(State.HAPPY, "happy", 1.6)
            effects += "sparkle"
            return
        }
        val step = DANCE[now % DANCE.size]
        if (now != beat) {
            if (beat >= 0 && step.turned != DANCE[beat % DANCE.size].turned) facing = -facing
            beat = now
            anim.show(step.sheet, step.index)
            if (now % 2 == 0) effects += "note"
            if (step.hop > 20) sounds += "hop"
        }
        val swing = sin((timer / BEAT - now) * PI)
        lift = step.hop * swing
        tilt = (if (now % 2 == 0) -5 else 5) * swing
    }

    /** Crouch and wiggle, run after the light, jump at it - and it is somewhere else again. */
    private fun tickHunt(dt: Double, w: World) {
        val s = w.unit
        fun shine() {
            light = (x + facing * LIGHT_AHEAD * s).coerceIn(w.left + 20 * s, max(w.left + 20 * s, w.right - 20 * s))
        }
        when (huntPhase) {
            0 -> {
                if (light == null) {
                    val (lo, hi) = limits(w)
                    val far = between(170.0, 420.0) * s
                    var side = if (rng.nextBoolean()) 1 else -1
                    if (x + side * far !in lo..hi) side = if (hi - x > x - lo) 1 else -1        // where it can run
                    target = (x + side * far).coerceIn(lo, hi)
                    facing = if (target >= x) 1 else -1
                    shine()
                }
                tilt = 2.5 * sin(timer * 24)
                if (timer >= 0.65) {
                    huntPhase = 1
                    tilt = 0.0
                    anim.play("run")
                }
            }
            1 -> {
                val (lo, hi) = limits(w)
                target = target.coerceIn(lo, hi)
                val step = RUN_SPEED * 1.15 * s * dt
                if (abs(target - x) > step) {
                    facing = if (target > x) 1 else -1
                    x += facing * step
                } else {
                    x = target
                    huntPhase = 2
                    vy = -sqrt(2 * GRAVITY * s * 45 * s)
                    vx = max(0.0, abs((light ?: x) - x) - 45 * s) / (-2 * vy / (GRAVITY * s)) * facing
                    anim.show("jump", 1)
                    sounds += "hop"
                }
                shine()
            }
            2 -> {
                vy += GRAVITY * s * dt
                x += vx * dt
                y += vy * dt
                anim.show("jump", if (vy < 0) 1 else 2)
                if (y >= min(jumpBase, w.floor)) {          // gone! it was so close
                    y = min(jumpBase, w.floor)
                    light = null
                    huntPhase = 3
                    timer = 0.0
                    anim.show("jump", 3)
                }
            }
            else -> if (timer >= 0.35) {
                hunts--
                if (hunts <= 0) return wonder()
                huntPhase = 0
                timer = 0.0
                anim.show("jump", 0)
            }
        }
    }

    private fun tickDizzy() {
        if (timer >= DIZZY_TIME) {
            enter(State.LOOK, "look")
            effects += "hmph"
            return
        }
        val turn = (timer / 0.32).toInt()
        anim.show("look_around", intArrayOf(1, 0, 2, 0)[turn % 4])
        tilt = 8 * sin(timer * 5.5) * (1 - timer / DIZZY_TIME)
    }

    private fun land() {
        vx = 0.0
        vy = 0.0
        enter(State.LAND, null, 0.25)
        anim.show("jump", 3)
    }
}
