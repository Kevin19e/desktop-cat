package io.github.kevin19e.desktopcat

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import kotlin.math.roundToInt

/** Choose a cat, turn it on or off, and a few settings. */
class MainActivity : Activity() {
    private lateinit var prefs: Prefs
    private lateinit var power: TextView
    private lateinit var hint: TextView
    private val cards = LinkedHashMap<String, View>()
    private val sizes = LinkedHashMap<Float, TextView>()
    private var startAfterPermission = false

    private fun dp(value: Int) = (value * resources.displayMetrics.density).roundToInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(16), dp(20), dp(24))
        }
        page.addView(label("Choose your cat", 26f, bold = true))
        page.addView(label("It walks around on top of your other apps.", 15f, MUTED), below(4))
        page.addView(catCards(), below(18))

        power = label("", 18f, Color.WHITE, bold = true).apply {
            gravity = Gravity.CENTER
            minHeight = dp(58)
            setOnClickListener { if (CatService.running) turnOff() else turnOn() }
        }
        page.addView(power, below(20))
        hint = label("", 14f, MUTED).apply { gravity = Gravity.CENTER }
        page.addView(hint, below(10))

        page.addView(label("Size", 16f, bold = true), below(26))
        page.addView(sizeButtons(), below(8))
        page.addView(toggle("Walk around", "Off: it stays where you put it", prefs.wander) { prefs.wander = it }, below(14))
        page.addView(toggle("Fall to the bottom", "Off: put it at any height", prefs.gravity) { prefs.gravity = it })
        page.addView(toggle("Hide when the phone is sideways", "Out of the way for films and games", prefs.hideSideways) { prefs.hideSideways = it })
        page.addView(toggle("Sounds", "Always quiet when your phone is on silent", prefs.sound) { prefs.sound = it })
        page.addView(
            label("The cat only draws itself. It can't see what's on your screen, and it never uses the internet.", 13f, MUTED),
            below(20),
        )

        val scroll = ScrollView(this).apply {
            isFillViewport = true
            clipToPadding = false
            addView(page)
        }
        scroll.setOnApplyWindowInsetsListener { view, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            }
            insets
        }
        setContentView(scroll)
    }

    override fun onResume() {
        super.onResume()
        if (startAfterPermission && Settings.canDrawOverlays(this)) turnOn()
        startAfterPermission = false
        refresh()
        power.postDelayed(::refresh, 400)            // the service needs a moment to start or stop
    }

    // -------------------------------------------------------------------- on/off
    private fun turnOn() {
        if (!Settings.canDrawOverlays(this)) {
            AlertDialog.Builder(this)
                .setTitle("One permission needed")
                .setMessage(
                    "To walk on top of other apps, the cat needs \"Display over other apps\".\n\n" +
                        "On the next screen, find Desktop Cat and switch it on. Then come back here.",
                )
                .setPositiveButton("Continue") { _, _ ->
                    startAfterPermission = true
                    startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
                }
                .setNegativeButton("Not now", null)
                .show()
            return
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)   // works without it, too
        }
        CatService.start(this)
        power.postDelayed(::refresh, 400)
    }

    private fun turnOff() {
        CatService.stop(this)
        power.postDelayed(::refresh, 200)
    }

    private fun refresh() {
        val on = CatService.running
        power.text = if (on) "Turn off" else "Turn on"
        power.background = rounded(if (on) CARD else ACCENT, if (on) ACCENT else ACCENT)
        hint.text = if (on) "Tap to pet · drag to carry · hold for food, play and sleep" else ""
        cards.forEach { (id, card) -> card.background = if (id == prefs.skin) rounded(SELECTED, ACCENT) else rounded(CARD, CARD) }
        sizes.forEach { (size, view) -> view.background = if (size == prefs.scale) rounded(SELECTED, ACCENT) else rounded(CARD, CARD) }
    }

    private fun changed() {
        CatService.settingsChanged(this)
        refresh()
    }

    // --------------------------------------------------------------------- parts
    private fun catCards(): View {
        val row = LinearLayout(this)
        for (cat in loadCats(assets)) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER_HORIZONTAL
                setPadding(dp(10), dp(12), dp(10), dp(12))
                contentDescription = cat.name
                setOnClickListener {
                    prefs.skin = cat.id
                    changed()
                }
            }
            val picture = ImageView(this).apply { setImageBitmap(assets.bitmap("cats/${cat.id}/idle_0.png")) }
            card.addView(picture, LinearLayout.LayoutParams(dp(112), dp(80)))
            card.addView(label(cat.name, 15f, bold = true), below(8, WRAP_CONTENT))
            card.addView(label(PERSONALITIES.getValue(cat.id).motto, 12f, MUTED), below(2, WRAP_CONTENT))
            row.addView(card, LinearLayout.LayoutParams(dp(138), WRAP_CONTENT).apply { marginEnd = dp(10) })
            cards[cat.id] = card
        }
        return HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            addView(row)
        }
    }

    private fun sizeButtons() = LinearLayout(this).apply {
        for ((name, size) in listOf("Small" to Prefs.SMALL, "Normal" to Prefs.NORMAL, "Large" to Prefs.LARGE)) {
            val button = label(name, 15f).apply {
                gravity = Gravity.CENTER
                minHeight = dp(48)
                setOnClickListener {
                    prefs.scale = size
                    changed()
                }
            }
            addView(button, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginEnd = dp(8) })
            sizes[size] = button
        }
    }

    private fun toggle(title: String, detail: String, on: Boolean, change: (Boolean) -> Unit): View {
        @Suppress("UseSwitchCompatOrMaterialCode")
        val switch = Switch(this).apply {
            isChecked = on
            contentDescription = title
            setOnCheckedChangeListener { _, value ->
                change(value)
                changed()
            }
        }
        val words = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(label(title, 16f))
            addView(label(detail, 13f, MUTED))
        }
        return LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(64)
            addView(words, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            addView(switch)
            setOnClickListener { switch.toggle() }
        }
    }

    private fun label(text: String, size: Float, color: Int = TEXT, bold: Boolean = false) = TextView(this).apply {
        this.text = text
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun below(margin: Int, width: Int = MATCH_PARENT) =
        LinearLayout.LayoutParams(width, WRAP_CONTENT).apply { topMargin = dp(margin) }

    private fun rounded(fill: Int, edge: Int) = GradientDrawable().apply {
        cornerRadius = dp(16).toFloat()
        setColor(fill)
        setStroke(dp(2), edge)
    }

    private companion object {
        val TEXT = Color.rgb(242, 238, 255)
        val MUTED = Color.rgb(185, 176, 214)
        val CARD = Color.rgb(42, 37, 64)
        val SELECTED = Color.rgb(53, 45, 85)
        val ACCENT = Color.rgb(140, 100, 255)
    }
}
