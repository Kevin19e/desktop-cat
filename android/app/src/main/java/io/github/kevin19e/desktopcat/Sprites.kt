package io.github.kevin19e.desktopcat

import android.content.res.AssetManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.RectF
import org.json.JSONArray
import org.json.JSONObject

class CatInfo(val id: String, val name: String)

fun loadCats(assets: AssetManager): List<CatInfo> {
    val list = JSONArray(assets.text("cats/skins.json"))
    return (0 until list.length()).map { list.getJSONObject(it) }
        .map { CatInfo(it.getString("id"), it.getString("name")) }
}

private fun AssetManager.text(path: String) = open(path).bufferedReader().use { it.readText() }

fun AssetManager.bitmap(path: String): Bitmap =
    open(path).use { BitmapFactory.decodeStream(it) } ?: error("Unreadable image: $path")

/** One cat's frames ([only] some sheets). All measurements are in cat-units (the desktop's pixels at scale 1). */
class Sprites(assets: AssetManager, skin: String, only: Set<String>? = null) {
    private val folder = "cats/$skin"
    private val info = JSONObject(assets.text("$folder/manifest.json"))
    private val size = info.optDouble("size", 1.0).toFloat()
    private val pixelWidth = info.getJSONArray("frame_size").getInt(0)
    private val ground = info.getInt("ground_y")
    val width = pixelWidth * size
    val height = info.getJSONArray("frame_size").getInt(1) * size

    private val frames = HashMap<String, List<Bitmap>>()
    private val boxes = HashMap<String, List<RectF>>()

    init {
        val animations = info.getJSONObject("animations")
        for (sheet in animations.keys()) {
            if (only != null && sheet !in only) continue
            val files = animations.getJSONObject(sheet).getJSONArray("frames")
            val images = (0 until files.length()).map { assets.bitmap("$folder/${files.getString(it)}") }
            frames[sheet] = images
            boxes[sheet] = images.map(::measure)
        }
    }

    /** From the cat's feet to the fingers holding it. */
    val gripHeight: Float = animations().let { (ground - it.getJSONArray("grab_point").getInt(1)) * size }

    private fun animations() = info.getJSONObject("animations").getJSONObject("carry")

    fun frame(sheet: String, index: Int): Bitmap = frames.getValue(sheet)[index]

    /** Where the drawn cat is, relative to its feet (x to the right, y down; facing right). */
    fun box(sheet: String, index: Int): RectF = boxes.getValue(sheet)[index]

    /** The space all frames of an animation need together, so the window rarely changes size. */
    fun space(sheet: String) = RectF().apply {
        for (other in if (sheet in CALM) CALM else setOf(sheet)) boxes.getValue(other).forEach(::union)
    }

    /** Offset of a full frame image's corner from the feet. */
    val originX = -width / 2
    val originY = -ground * size

    private fun measure(image: Bitmap): RectF {
        val w = image.width
        val h = image.height
        val pixels = IntArray(w * h)
        image.getPixels(pixels, 0, w, 0, 0, w, h)
        var left = w
        var top = h
        var right = 0
        var bottom = 0
        for (y in 0 until h) for (x in 0 until w) {
            if (pixels[y * w + x] ushr 24 > 20) {
                if (x < left) left = x
                if (x >= right) right = x + 1
                if (y < top) top = y
                bottom = y + 1
            }
        }
        return RectF(
            (left - w / 2f) * size, (top - ground) * size,
            (right - w / 2f) * size, (bottom - ground) * size,
        )
    }

    private companion object {
        /** Poses that follow each other all the time. A window that changes its size makes the cat twitch. */
        val CALM = setOf("idle", "sit", "look_around", "happy")
    }
}
