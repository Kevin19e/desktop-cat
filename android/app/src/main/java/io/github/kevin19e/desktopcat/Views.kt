package io.github.kevin19e.desktopcat

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.view.View
import kotlin.math.min
import kotlin.math.sin
import kotlin.random.Random

/** Draws the cat. The view is only as large as the cat, because it catches every touch on it. */
@SuppressLint("ViewConstructor")
class CatView(context: Context) : View(context) {
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private var image: Bitmap? = null
    private var flip = false
    private val area = RectF()

    /** [where]: the whole frame image in view pixels, as if facing right; [axis]: x of the feet. */
    fun show(image: Bitmap, where: RectF, axis: Float, flip: Boolean) {
        this.image = image
        this.flip = flip
        area.set(where)
        if (flip) area.offset(2 * (axis - where.centerX()), 0f)
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val bitmap = image ?: return
        canvas.save()
        if (flip) canvas.scale(-1f, 1f, area.centerX(), 0f)
        canvas.drawBitmap(bitmap, null, area, paint)
        canvas.restore()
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
    private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.DEFAULT_BOLD
        textAlign = Paint.Align.CENTER
        strokeJoin = Paint.Join.ROUND
    }
    private val area = RectF()
    var unit = 1f
    /** Where the food bowl stands, or null. */
    var bowlAt: Pair<Float, Float>? = null

    val active get() = items.isNotEmpty() || bowlAt != null

    fun clear() {
        items.clear()
        bowlAt = null
    }

    fun spawn(kind: String, x: Float, y: Float, facing: Int) {
        if (items.size >= 20) return
        items += when (kind) {
            "heart" -> Particle(kind, x + spread(14f), y, spread(6f), -32 * unit, 1.6f)
            "sparkle" -> Particle(kind, x + spread(24f), y + spread(10f), 0f, -12 * unit, 1.1f)
            "zzz" -> Particle("z", x, y, facing * 9 * unit, -16 * unit, 2.6f)
            "mew" -> Particle("mew!", x, y - 10 * unit, 0f, -5 * unit, 1.8f)
            "hmph" -> Particle("hmph!", x, y - 10 * unit, 0f, -5 * unit, 1.8f)
            else -> Particle(kind, x, y - 6 * unit, 0f, -12 * unit, 1.4f)      // "?" and "!"
        }
    }

    private fun spread(by: Float) = (Random.nextFloat() * 2 - 1) * by * unit

    fun update(dt: Float) {
        val iterator = items.iterator()
        while (iterator.hasNext()) {
            val p = iterator.next()
            p.age += dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            if (p.age >= p.life) iterator.remove()
        }
        invalidate()
    }

    /** The window moved: keep floating things where they are on the screen. */
    fun shift(dx: Float, dy: Float) = items.forEach { it.x -= dx; it.y -= dy }

    override fun onDraw(canvas: Canvas) {
        bowlAt?.let { (x, y) -> image(canvas, bowl, x, y - bowl.height * 0.3f * unit, 0.6f, 255) }
        for (p in items) {
            val t = p.age / p.life
            val alpha = (255 * min(1f, (1 - t) / 0.4f)).toInt().coerceIn(0, 255)
            when (p.kind) {
                "heart" -> image(canvas, heart, p.x + sin(p.age * 4 + p.phase) * 4 * unit, p.y, 0.5f, alpha)
                "sparkle" -> image(canvas, sparkle, p.x, p.y, 0.5f + 0.12f * sin(p.age * 9 + p.phase), alpha)
                "z" -> word(canvas, p, (15 + 10 * t) * unit, alpha)
                "?", "!" -> word(canvas, p, 26 * unit, alpha)
                else -> word(canvas, p, 19 * unit * min(1f, 0.5f + p.age * 4), alpha)
            }
        }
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
        text.color = if (p.kind == "!") Color.rgb(255, 214, 64) else Color.rgb(250, 246, 255)
        text.alpha = alpha
        canvas.drawText(p.kind, p.x, p.y, text)
    }
}
