package io.github.kevin19e.desktopcat

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.util.TypedValue
import android.view.View
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.random.Random

/** Draws the cat. The view is only as large as the cat, because it catches every touch on it. */
@SuppressLint("ViewConstructor")
class CatView(context: Context) : View(context) {
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private var image: Bitmap? = null
    private var flip = false
    private var tilt = 0f
    private var feetX = 0f
    private var feetY = 0f
    private val area = RectF()

    /** [where]: the whole frame image in view pixels, as if facing right; [axis], [ground]: the feet; [tilt] in degrees. */
    fun show(image: Bitmap, where: RectF, axis: Float, ground: Float, flip: Boolean, tilt: Float) {
        this.image = image
        this.flip = flip
        this.tilt = tilt
        feetX = axis
        feetY = ground
        area.set(where)
        if (flip) area.offset(2 * (axis - where.centerX()), 0f)
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val bitmap = image ?: return
        canvas.save()
        if (tilt != 0f) canvas.rotate(tilt, feetX, feetY)
        if (flip) canvas.scale(-1f, 1f, area.centerX(), 0f)
        canvas.drawBitmap(bitmap, null, area, paint)
        canvas.restore()
    }
}

/** Little drawings around (0, 0), in cat-units. */
private object Shapes {
    val bolt = Path().apply {
        moveTo(4f, -15f)
        for ((x, y) in listOf(-9f to 2f, -1f to 2f, -4f to 15f, 9f to -4f, 1f to -4f)) lineTo(x, y)
        close()
    }
    val note = Path().apply {
        headAndStem(-2f, 9f, -12f)
        moveTo(2.6f, -13f)                                 // its little flag
        quadTo(10f, -8f, 8f, 1f)
        quadTo(8f, -5f, 2.6f, -6f)
        close()
    }
    val notes = Path().apply {
        headAndStem(-10f, 10f, -9f)
        headAndStem(6f, 7f, -12f)
        moveTo(-8f, -10f)
        for ((x, y) in listOf(10.6f to -13.5f, 10.6f to -8f, -8f to -4.5f)) lineTo(x, y)
        close()
    }
    val star = Path().apply {
        for (i in 0 until 10) {
            val r = if (i % 2 == 0) 7f else 3f
            val x = r * sin(i * PI / 5).toFloat()
            val y = -r * cos(i * PI / 5).toFloat()
            if (i == 0) moveTo(x, y) else lineTo(x, y)
        }
        close()
    }
    val battery = Path().apply {
        addRoundRect(-15f, -8f, 12f, 8f, 3f, 3f, Path.Direction.CW)
        addRect(12f, -3.5f, 15.5f, 3.5f, Path.Direction.CW)
    }

    private fun Path.headAndStem(x: Float, y: Float, top: Float) {
        val head = Path().apply { addOval(-5.6f, -4.2f, 5.6f, 4.2f, Path.Direction.CW) }
        addPath(head, Matrix().apply { setRotate(-20f); postTranslate(x, y) })
        addRect(x + 2f, top, x + 4.6f, y - 1f, Path.Direction.CW)
    }
}

/** Hearts, Zzz and little words. This window lets every touch through. */
@SuppressLint("ViewConstructor")
class EffectsView(context: Context, private val heart: Bitmap, private val sparkle: Bitmap, private val bowl: Bitmap) :
    View(context) {

    private class Particle(val kind: String, var x: Float, var y: Float, val vx: Float, val vy: Float, val life: Float) {
        var age = 0f
        val phase = Random.nextFloat() * 6.28f
    }

    private val items = ArrayList<Particle>()
    private val images = Paint(Paint.FILTER_BITMAP_FLAG)
    private val brush = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeWidth = 5f
        strokeJoin = Paint.Join.ROUND
    }
    private val tail = Path()
    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.DEFAULT_BOLD
        textAlign = Paint.Align.CENTER
        strokeJoin = Paint.Join.ROUND
    }
    private val area = RectF()
    private val shine = Paint().apply {
        val colors = intArrayOf(Color.argb(245, 255, 244, 170), Color.argb(235, 255, 208, 70), Color.argb(0, 255, 180, 40))
        shader = RadialGradient(0f, 0f, 24f, colors, floatArrayOf(0.3f, 0.72f, 1f), Shader.TileMode.CLAMP)
    }
    private var turning = 0f
    private var drawn = false
    private var waited = 0f
    var unit = 1f
    /** Where the food bowl stands, the spot of light is and the stars go round, or null. */
    var bowlAt: Pair<Float, Float>? = null
    var lightAt: Pair<Float, Float>? = null
    var starsAt: Pair<Float, Float>? = null

    val active get() = items.isNotEmpty() || bowlAt != null || lightAt != null || starsAt != null

    /** The window goes. */
    fun clear() {
        drawn = false
        waited = 0f
        items.clear()
        bowlAt = null
        lightAt = null
        starsAt = null
    }

    fun spawn(kind: String, x: Float, y: Float, facing: Int) {
        if (items.size >= 20) return
        val new = when (kind) {
            "heart" -> Particle(kind, x + spread(14f), y, spread(6f), -32 * unit, 1.6f)
            "sparkle" -> Particle(kind, x + spread(24f), y + spread(10f), 0f, -12 * unit, 1.1f)
            "zzz" -> Particle("z", x, y, facing * 9 * unit, -16 * unit, 2.6f)
            "mew" -> Particle("mew!", x, y - 10 * unit, 0f, -5 * unit, 1.8f)
            "hmph" -> Particle("hmph!", x, y - 10 * unit, 0f, -5 * unit, 1.8f)
            "note" -> Particle(if (Random.nextBoolean()) kind else "notes", x + spread(34f), y + spread(8f), spread(7f), -24 * unit, 1.7f)
            "bolt", "battery" -> Particle(kind, x, y - 12 * unit, 0f, -9 * unit, 1.9f)
            else -> if (kind.startsWith(SAY)) {
                Particle(kind, x, y - 12 * unit, 0f, 0f, 5.5f)
            } else {
                Particle(kind, x, y - 6 * unit, 0f, -12 * unit, 1.4f)          // "?" and "!"
            }
        }
        if (kind.startsWith(SAY)) items += new else items.add(0, new)          // hearts must not cover what it says
    }

    private fun spread(by: Float) = (Random.nextFloat() * 2 - 1) * by * unit

    fun update(dt: Float) {
        invalidate()
        if (!drawn && waited < 1) {                        // a slow phone needs a moment to open the window
            waited += dt
            return
        }
        turning += dt
        val iterator = items.iterator()
        while (iterator.hasNext()) {
            val p = iterator.next()
            p.age += dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            if (p.age >= p.life) iterator.remove()
        }
    }

    /** The window moved: keep floating things where they are on the screen. What the cat says stays with the cat. */
    fun shift(dx: Float, dy: Float) = items.filter { !it.kind.startsWith(SAY) }.forEach { it.x -= dx; it.y -= dy }

    override fun onDraw(canvas: Canvas) {
        drawn = true
        bowlAt?.let { (x, y) -> image(canvas, bowl, x, y - bowl.height * 0.3f * unit, 0.6f, 255) }
        lightAt?.let { (x, y) -> at(canvas, x, y, 1f) { canvas.drawCircle(0f, 0f, 24f, shine) } }
        starsAt?.let { (x, y) ->
            for (i in 0..3) {
                val angle = turning * 4.5f + i * PI.toFloat() / 2
                val near = 0.85f + 0.25f * sin(angle)
                shape(canvas, Shapes.star, x + 30 * cos(angle) * unit, y + 8 * sin(angle) * unit, near, YELLOW, 255)
            }
        }
        for (p in items) {
            val t = p.age / p.life
            val alpha = (255 * min(1f, (1 - t) / 0.4f)).toInt().coerceIn(0, 255)
            when (p.kind) {
                "heart" -> image(canvas, heart, p.x + sin(p.age * 4 + p.phase) * 4 * unit, p.y, 0.5f, alpha)
                "sparkle" -> image(canvas, sparkle, p.x, p.y, 0.5f + 0.12f * sin(p.age * 9 + p.phase), alpha)
                "z" -> word(canvas, p, (15 + 10 * t) * unit, alpha)
                "?", "!" -> word(canvas, p, 26 * unit, alpha)
                "note" -> shape(canvas, Shapes.note, p.x + sin(p.age * 5 + p.phase) * 4 * unit, p.y, 0.95f, ORANGE, alpha)
                "notes" -> shape(canvas, Shapes.notes, p.x + sin(p.age * 5 + p.phase) * 4 * unit, p.y, 0.95f, ORANGE, alpha)
                "bolt" -> shape(canvas, Shapes.bolt, p.x, p.y, min(1f, 0.4f + p.age * 5), YELLOW, alpha)
                "battery" -> {
                    shape(canvas, Shapes.battery, p.x, p.y, 1f, WHITE, alpha)
                    brush.color = Color.argb(alpha, 225, 60, 50)
                    at(canvas, p.x, p.y, 1f) { canvas.drawRect(-12f, -5f, -7f, 5f, brush) }
                }
                else -> if (p.kind.startsWith(SAY)) {
                    bubble(canvas, p.kind.removePrefix(SAY), p.x, p.y, min(alpha, (p.age * 1500).toInt()))
                } else {
                    word(canvas, p, 19 * unit * min(1f, 0.5f + p.age * 4), alpha)
                }
            }
        }
    }

    private inline fun at(canvas: Canvas, x: Float, y: Float, scale: Float, draw: () -> Unit) {
        canvas.save()
        canvas.translate(x, y)
        canvas.scale(scale * unit, scale * unit)
        draw()
        canvas.restore()
    }

    /** A bright shape with a dark edge, so it shows on every background. */
    private fun shape(canvas: Canvas, path: Path, x: Float, y: Float, scale: Float, color: Int, alpha: Int) = at(canvas, x, y, scale) {
        brush.style = Paint.Style.STROKE
        brush.color = Color.argb(alpha, 50, 40, 60)
        canvas.drawPath(path, brush)
        brush.style = Paint.Style.FILL
        brush.color = color
        brush.alpha = alpha
        canvas.drawPath(path, brush)
    }

    /** What the cat says. It always fits into this view, also when the cat sits at the edge of the screen. */
    private fun bubble(canvas: Canvas, words: String, x: Float, y: Float, alpha: Int) {
        val dp = resources.displayMetrics.density
        text.style = Paint.Style.FILL
        text.textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 14f, resources.displayMetrics)
        text.textSize *= min(1f, (width - 36 * dp) / text.measureText(words))
        val half = text.measureText(words) / 2 + 12 * dp
        val middle = x.coerceIn(half + 6 * dp, max(half + 6 * dp, width - half - 6 * dp))
        brush.style = Paint.Style.FILL
        brush.color = Color.rgb(42, 37, 64)
        brush.alpha = alpha
        area.set(middle - half, y - 32 * dp, middle + half, y)
        canvas.drawRoundRect(area, 14 * dp, 14 * dp, brush)
        val tip = x.coerceIn(middle - half + 18 * dp, middle + half - 18 * dp)
        tail.rewind()
        tail.moveTo(tip - 7 * dp, y - 1)
        tail.lineTo(tip, y + 8 * dp)
        tail.lineTo(tip + 7 * dp, y - 1)
        tail.close()
        canvas.drawPath(tail, brush)
        text.color = WHITE
        text.alpha = alpha
        canvas.drawText(words, middle, y - 16 * dp - (text.ascent() + text.descent()) / 2, text)
    }

    private fun image(canvas: Canvas, bitmap: Bitmap, x: Float, y: Float, scale: Float, alpha: Int) {
        val w = bitmap.width * scale * unit / 2
        val h = bitmap.height * scale * unit / 2
        area.set(x - w, y - h, x + w, y + h)
        images.alpha = alpha
        canvas.drawBitmap(bitmap, null, area, images)
    }

    private fun word(canvas: Canvas, p: Particle, size: Float, alpha: Int) {
        text.textSize = size
        text.style = Paint.Style.STROKE
        text.strokeWidth = size / 4
        text.color = Color.rgb(50, 40, 60)
        text.alpha = alpha
        canvas.drawText(p.kind, p.x, p.y, text)
        text.style = Paint.Style.FILL
        text.color = if (p.kind == "!") YELLOW else WHITE
        text.alpha = alpha
        canvas.drawText(p.kind, p.x, p.y, text)
    }

    private companion object {
        val YELLOW = Color.rgb(255, 214, 64)
        val ORANGE = Color.rgb(255, 150, 66)
        val WHITE = Color.rgb(250, 246, 255)
    }
}
