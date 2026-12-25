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
import android.text.InputFilter
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import java.time.LocalDate
import kotlin.math.roundToInt

/** Choose a cat, turn it on or off, and a few settings. */
class MainActivity : Activity() {
    private lateinit var prefs: Prefs
    private lateinit var power: TextView
    private lateinit var hint: TextView
    private val cards = LinkedHashMap<String, View>()
    private val names = LinkedHashMap<CatInfo, TextView>()
    private val sizes = LinkedHashMap<Float, TextView>()
    private val modes = LinkedHashMap<Boolean, TextView>()
    private val breaks = LinkedHashMap<Int, TextView>()
    private val lengths = LinkedHashMap<Int, TextView>()
    private lateinit var breaksToday: TextView
    private lateinit var breakLength: View
    private lateinit var friendship: TextView
    private lateinit var focusTitle: TextView
    private lateinit var focusButtons: View
    private lateinit var focusStop: TextView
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
        friendship = label("", 15f).apply {
            gravity = Gravity.CENTER
            minHeight = dp(48)
            setOnClickListener { askName() }
        }
        page.addView(friendship, below(6))

        power = label("", 18f, Color.WHITE, bold = true).apply {
            gravity = Gravity.CENTER
            minHeight = dp(58)
            setOnClickListener { if (CatService.running) turnOff() else turnOn() }
        }
        page.addView(power, below(6))
        hint = label("", 14f, MUTED).apply { gravity = Gravity.CENTER }
        page.addView(hint, below(10))

        page.addView(label("Break cat", 16f, bold = true), below(22))
        page.addView(
            label("After this long on your phone, your cat grows huge and sleeps on your screen. Time to look up!", 13f, MUTED),
            below(2),
        )
        page.addView(
            buttons(breaks, listOf("Off" to 0, "20 min" to 20, "30 min" to 30, "45 min" to 45, "60 min" to 60)) {
                prefs.breakEvery = it
                changed()
            },
            below(8),
        )
        breakLength = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(label("It sleeps for", 13f, MUTED), below(10))
            addView(
                buttons(lengths, listOf("1 min" to 60, "3 min" to 180, "5 min" to 300)) {
                    prefs.breakSeconds = it
                    changed()
                },
                below(6),
            )
        }
        page.addView(breakLength, below(0))
        page.addView(
            label("Show me", 15f).apply {
                gravity = Gravity.CENTER
                minHeight = dp(48)
                background = rounded(CARD, CARD)
                setOnClickListener { if (catIsOn()) CatService.showBreak(this@MainActivity) }
            },
            below(8),
        )
        breaksToday = label("", 13f, MUTED).apply { gravity = Gravity.CENTER }
        page.addView(breaksToday, below(8))

        page.addView(label("What should it do?", 16f, bold = true), below(22))
        page.addView(
            buttons(modes, listOf("Walk around" to true, "Stay here" to false)) {
                prefs.wander = it
                CatService.modeChanged(this)
                refresh()
            },
            below(8),
        )

        focusTitle = label("", 16f, bold = true)
        page.addView(focusTitle, below(22))
        page.addView(label("It naps while you work, then wakes you for a break", 13f, MUTED), below(2))
        focusButtons = buttons(LinkedHashMap(), listOf("15 min" to 15, "25 min" to 25, "50 min" to 50)) {
            if (catIsOn()) {
                CatService.focus(this, it)
                power.postDelayed(::refresh, 300)
            }
        }
        page.addView(focusButtons, below(8))
        focusStop = label("Stop", 15f).apply {
            gravity = Gravity.CENTER
            minHeight = dp(48)
            background = rounded(CARD, CARD)
            setOnClickListener {
                CatService.stopFocus(this@MainActivity)
                power.postDelayed(::refresh, 300)
            }
        }
        page.addView(focusStop, below(8))

        page.addView(label("Size", 16f, bold = true), below(22))
        page.addView(
            buttons(sizes, listOf("Small" to Prefs.SMALL, "Normal" to Prefs.NORMAL, "Large" to Prefs.LARGE)) {
                prefs.scale = it
                changed()
            },
            below(8),
        )
        page.addView(
            toggle(
                "Notices your phone", "Dances to music, eats while it charges, chases the flashlight, gets dizzy when you shake it",
                prefs.senses,
            ) { prefs.senses = it },
            below(14),
        )
        page.addView(toggle("Fall to the bottom", "Off: put it at any height", prefs.gravity) { prefs.gravity = it })
        page.addView(toggle("Hide when the phone is sideways", "Out of the way for films and games", prefs.hideSideways) { prefs.hideSideways = it })
        page.addView(toggle("Sounds", "Always quiet when your phone is on silent", prefs.sound) { prefs.sound = it })
        page.addView(
            label(
                "The cat can't see your screen or hear what you play. It only notices that you touch the screen (not where), " +
                    "that something plays, rings, charges, shines or shakes, and that the camera is in use. " +
                    "It keeps none of that, and it never uses the internet.",
                13f, MUTED,
            ),
            below(20),
        )

        val scroll = ScrollView(this).apply {
            isFillViewport = true                          // no clipToPadding = false: text would run under the clock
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
        power.postDelayed(everyFewSeconds, 5000)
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

    private fun catIsOn(): Boolean {
        if (!CatService.running) Toast.makeText(this, "Turn the cat on first", Toast.LENGTH_SHORT).show()
        return CatService.running
    }

    private fun <T> mark(views: Map<T, View>, chosen: T) = views.forEach { (value, view) ->
        view.background = if (value == chosen) rounded(SELECTED, ACCENT) else rounded(CARD, CARD)
        view.isSelected = value == chosen
    }

    private fun refresh() {
        val on = CatService.running
        power.text = if (on) "Turn off" else "Turn on"
        power.background = rounded(if (on) CARD else ACCENT, if (on) ACCENT else ACCENT)
        hint.text = if (on) "Tap to pet · drag to carry · hold for food, play and sleep" else ""
        mark(cards, prefs.skin)
        mark(sizes, prefs.scale)
        mark(modes, prefs.wander)
        mark(breaks, prefs.breakEvery)
        mark(lengths, prefs.breakSeconds)
        breakLength.visibility = if (prefs.breakEvery == 0) View.GONE else View.VISIBLE
        val rested = prefs.breaksOn(LocalDate.now().toString())
        val next = (rested + 1).coerceAtMost(MOST_CATS)
        breaksToday.text = if (rested == 0) {
            "Every break you finish brings one more cat next time"
        } else {
            "Today: $rested ${if (rested == 1) "break" else "breaks"} \u00b7 next time $next cats come"
        }
        names.forEach { (cat, view) -> view.text = prefs.nameOf(cat) }
        val friend = prefs.friend
        friendship.text = "\u2665  ${friend.title}  \u00b7  " + if (friend.name.isEmpty()) "Give it a name" else "Change name"
        val left = CatService.focusUntil - System.currentTimeMillis()
        val focusing = CatService.running && left > 0
        focusTitle.text = if (focusing) "Focus timer: ${(left + 59_999) / 60_000} min left" else "Focus timer"
        focusButtons.visibility = if (focusing) View.GONE else View.VISIBLE
        focusStop.visibility = if (focusing) View.VISIBLE else View.GONE
    }

    private val everyFewSeconds = object : Runnable {
        override fun run() {
            refresh()                                // minutes left, friendship
            power.postDelayed(this, 5000)
        }
    }

    override fun onPause() {
        power.removeCallbacks(everyFewSeconds)
        super.onPause()
    }

    private fun askName() {
        val input = EditText(this).apply {
            setText(prefs.friend.name)
            setSelectAllOnFocus(true)
            hint = "Name"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS
            filters = arrayOf(InputFilter.LengthFilter(Friend.MAX_NAME))
        }
        val frame = LinearLayout(this).apply {
            setPadding(dp(20), dp(8), dp(20), 0)
            addView(input, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        AlertDialog.Builder(this)
            .setTitle("What is your cat's name?")
            .setView(frame)
            .setPositiveButton("Save") { _, _ ->
                prefs.friend = prefs.friend.copy(name = Friend.cleanName(input.text.toString()))
                changed()
            }
            .setNegativeButton("Cancel", null)
            .show()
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
            val name = label(cat.name, 15f, bold = true).apply { maxLines = 1 }
            names[cat] = name
            card.addView(name, below(8, WRAP_CONTENT))
            card.addView(label(PERSONALITIES.getValue(cat.id).motto, 12f, MUTED), below(2, WRAP_CONTENT))
            row.addView(card, LinearLayout.LayoutParams(dp(138), WRAP_CONTENT).apply { marginEnd = dp(10) })
            cards[cat.id] = card
        }
        return HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            addView(row)
        }
    }

    /** A row of equal buttons, one for each choice. */
    private fun <T> buttons(views: MutableMap<T, TextView>, choices: List<Pair<String, T>>, choose: (T) -> Unit) =
        LinearLayout(this).apply {
            isBaselineAligned = false                      // with huge letters, all are as tall as the tallest one
            for ((name, value) in choices) {
                val button = label(name, 15f).apply {
                    gravity = Gravity.CENTER
                    minHeight = dp(48)
                    background = rounded(CARD, CARD)
                    setOnClickListener { choose(value) }
                }
                addView(button, LinearLayout.LayoutParams(0, MATCH_PARENT, 1f).apply { marginEnd = dp(8) })
                views[value] = button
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
