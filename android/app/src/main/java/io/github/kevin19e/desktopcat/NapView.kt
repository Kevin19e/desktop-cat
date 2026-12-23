package io.github.kevin19e.desktopcat

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.Gravity
import android.view.HapticFeedbackConstants
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.window.OnBackInvokedDispatcher
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/** The break: your own cat, huge and asleep on top of everything, and how long it will stay there. */
@SuppressLint("ViewConstructor", "ClickableViewAccessibility")
class NapView(context: Context, cat: Sprites, private val count: Int, private val effects: EffectsView, why: String, hint: String) :
    FrameLayout(context) {
    /** The first picture is on the screen: your small cat can go. */
    var onShown = {}
    var onThud = {}
    var onPet = {}
    /** You do not want a break now: ask again later, or not. */
    var onAnswer: (later: Boolean) -> Unit = {}

    private val nap = Nap(count)
    private val cats = arrayOfNulls<Sprites>(count).also { it[0] = cat }
    private val density = resources.displayMetrics.density
    private val paint = Paint()
    private val area = RectF()
    private val scene = object : View(context) {
        override fun onDraw(canvas: Canvas) = drawScene(canvas)
    }
    private val clock = words("", 46f, Color.rgb(208, 92, 36), bold = true)
    private val panel = LinearLayout(context)
    private var shown = false
    private var thud = -9.0
    private var snore = 0.0

    val leaving get() = nap.leaving
    val gone get() = nap.gone
    val still get() = nap.still

    init {
        val card = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(20), dp(20), dp(20), dp(18))
            background = GradientDrawable().apply {
                cornerRadius = dp(26).toFloat()
                setColor(Color.WHITE)
            }
            addView(words("Break time!", 25f, Color.rgb(38, 33, 30), bold = true))
            addView(words(why, 15f, GREY).apply { setPadding(0, dp(6), 0, dp(6)) })
            addView(clock)
            addView(words("then I will move over", 13f, GREY))
        }
        val answers = LinearLayout(context).apply {
            isBaselineAligned = false                      // with huge letters, both are as tall as the taller one
            addView(button("5 more minutes", later = true), LinearLayout.LayoutParams(0, MATCH_PARENT, 3f))
            addView(button("Not now", later = false), LinearLayout.LayoutParams(0, MATCH_PARENT, 2f).apply { marginStart = dp(10) })
        }
        panel.orientation = LinearLayout.VERTICAL
        panel.alpha = 0f
        panel.addView(card, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        panel.addView(answers, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(14) })
        if (hint.isNotEmpty()) panel.addView(words(hint, 13f, Color.WHITE).apply { setPadding(0, dp(12), 0, 0) })
        effects.unit = 1.7f * density
        scene.setOnTouchListener { _, event ->
            if (event.actionMasked == MotionEvent.ACTION_DOWN && nap.still && nap.beds.any { event.y > it.y - SLEEPING_HEIGHT * it.unit }) {
                effects.spawn("heart", event.x, event.y - dp(20), 1)
                onPet()
            }
            true                                           // nothing gets through to the app below
        }
        addView(scene, LayoutParams(MATCH_PARENT, MATCH_PARENT))
        addView(effects, LayoutParams(MATCH_PARENT, MATCH_PARENT))
        addView(panel)
    }

    private fun dp(value: Int) = (value * density).roundToInt()

    private fun words(text: String, size: Float, color: Int, bold: Boolean = false) = TextView(context).apply {
        this.text = text
        textSize = size
        gravity = Gravity.CENTER
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun button(text: String, later: Boolean) = Button(context).apply {
        this.text = text
        textSize = 15f
        isAllCaps = false
        minHeight = dp(48)
        stateListAnimator = null
        typeface = Typeface.DEFAULT_BOLD
        setTextColor(Color.WHITE)
        setPadding(dp(10), 0, dp(10), 0)
        background = GradientDrawable().apply {
            cornerRadius = dp(24).toFloat()
            setColor(Color.argb(200, 40, 33, 37))
            setStroke((1.5f * density).roundToInt(), Color.WHITE)
        }
        setOnClickListener { answer(later) }
    }

    /** Not while the cat is still on its way: a finger that was scrolling must not end the break. */
    private fun answer(later: Boolean) {
        if (nap.words == 1.0 && !nap.leaving) onAnswer(later)
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (event.keyCode != KeyEvent.KEYCODE_BACK) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP) answer(later = false)
        return true
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (Build.VERSION.SDK_INT >= 33) {                 // since Android 16, going back is not a key any more
            findOnBackInvokedDispatcher()?.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT) { answer(later = false) }
        }
    }

    /** The other cats, as soon as their pictures are loaded. */
    fun join(friends: List<Sprites>) = friends.forEachIndexed { i, friend -> cats[i + 1] = friend }

    fun leave(hurry: Boolean) = nap.leave(hurry)

    /** Finds a place for the cats and the words on this screen. [small]: your cat as it was. */
    fun arrange(width: Int, height: Int, world: World, small: Pose) {
        val sideways = width > height
        val wide = min(dp(320), (width * (if (sideways) 0.38 else 0.86)).toInt())
        panel.measure(MeasureSpec.makeMeasureSpec(wide, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED))
        val free = world.floor - world.top
        val fit = min(1.0, (free - dp(24)) / panel.measuredHeight)         // the buttons must be there, also with huge letters
        val tall = panel.measuredHeight * fit
        panel.pivotX = wide / 2f
        panel.pivotY = 0f
        panel.scaleX = fit.toFloat()
        panel.scaleY = fit.toFloat()
        val left = if (sideways) width * 0.42 else 0.0
        val room = if (sideways) free * 0.8 else max(free * 0.3, free - tall - dp(40))
        nap.home = small
        nap.width = width.toDouble()
        nap.height = height.toDouble()
        nap.beds = pile(count, left, width.toDouble(), world.floor, room, small.facing)
        val above = nap.beds.minOf { it.y - SLEEPING_HEIGHT * it.unit } - world.top - tall
        panel.layoutParams = LayoutParams(wide, panel.measuredHeight, Gravity.TOP or Gravity.LEFT).apply {     // not squeezed
            leftMargin = if (sideways) (width * 0.21 - wide / 2).toInt() else (width - wide) / 2
            topMargin = (world.top + if (sideways) (free - tall) / 2 else (above / 2).coerceIn(dp(12).toDouble(), dp(84).toDouble()))
                .toInt().coerceAtLeast(0)
        }
    }

    /** [left]: seconds until the break is over. */
    fun update(seconds: Double, left: Double) {
        nap.update(seconds)
        if (nap.landed) {
            thud = nap.time
            performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
            onThud()
        }
        val rest = max(0, ceil(left).toInt())
        val time = "%d:%02d".format(rest / 60, rest % 60)
        if (clock.text.toString() != time) clock.text = time
        panel.alpha = nap.words.toFloat()
        snore += seconds
        if (nap.asleep && snore > 1.3) {
            snore = 0.0
            for (bed in nap.beds.filter { it.y == nap.beds.last().y }) {
                effects.spawn("zzz", (bed.x + bed.facing * 34 * bed.unit).toFloat(), (bed.y - 60 * bed.unit).toFloat(), bed.facing)
            }
        }
        effects.update(seconds.toFloat())
        scene.invalidate()
    }

    private fun drawScene(canvas: Canvas) {
        canvas.drawColor(Color.argb((DARK * nap.dim).toInt(), 22, 17, 20))
        val since = nap.time - thud
        if (since < 0.5) canvas.translate(0f, (sin(since * 40) * exp(-9 * since) * 7 * density).toFloat())
        for (i in cats.indices.reversed()) {               // the lower cats lie in front
            val sprites = cats[i] ?: continue
            val pose = nap.pose(i) ?: continue
            val unit = pose.unit.toFloat()
            canvas.save()
            canvas.translate(pose.x.toFloat(), pose.y.toFloat())
            canvas.scale(unit * pose.facing, unit * pose.squash.toFloat())
            area.set(0f, 0f, sprites.width, sprites.height)
            area.offset(sprites.originX, sprites.originY)
            paint.isFilterBitmap = unit < 2 * density      // huge pixels should be crisp
            canvas.drawBitmap(sprites.frame(pose.sheet, pose.index), null, area, paint)
            canvas.restore()
        }
        if (!shown) {
            shown = true
            post { onShown() }
        }
    }

    companion object {
        /** The pictures a friend needs here. */
        val SHEETS = setOf("sleep", "wake", "jump")
        private const val DARK = 152
        private val GREY = Color.rgb(110, 100, 95)
    }
}
