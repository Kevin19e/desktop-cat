package io.github.kevin19e.desktopcat

import android.annotation.SuppressLint
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.ComponentCallbacks
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.RectF
import android.graphics.drawable.GradientDrawable
import android.hardware.display.DisplayManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import android.util.Log
import android.view.Display
import android.view.Gravity
import android.view.MotionEvent
import android.view.VelocityTracker
import android.view.View
import android.view.ViewConfiguration
import android.view.WindowInsets
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import java.time.LocalDate
import java.util.Calendar
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.roundToInt

/** Keeps the cat on the screen, above other apps, until it is turned off. */
class CatService : Service() {
    private lateinit var ui: Context                 // a context that may add windows
    private lateinit var windows: WindowManager
    private lateinit var prefs: Prefs
    private lateinit var sprites: Sprites
    private lateinit var catView: CatView
    private lateinit var effects: EffectsView
    private lateinit var sounds: Sounds
    private lateinit var world: World
    private var skin = ""
    private val brain = CatBrain()
    private val handler = Handler(Looper.getMainLooper())
    private val catParams = overlay(touchable = true)
    private val effectParams = overlay(touchable = false)
    private var catShown = false
    private var effectsShown = false
    private var menu: View? = null
    private var lastTick = 0L
    private var screenOffAt = 0L
    private val tick = Runnable { tick() }
    private val turned = Runnable {
        measureScreen()
        resume()
    }

    // The service hears that the phone was turned before its windows know their new size,
    // so listen to the windows too (and look once more a moment later, for Android 11).
    private val windowEvents = object : ComponentCallbacks {
        override fun onConfigurationChanged(newConfig: Configuration) = screenTurned()

        @Deprecated("Deprecated in Java")
        override fun onLowMemory() = Unit
    }

    private val screenEvents = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (intent.action) {
                Intent.ACTION_SCREEN_OFF -> {        // nobody is looking: use no power at all
                    screenOffAt = SystemClock.elapsedRealtime()
                    closeMenu()
                    handler.removeCallbacks(tick)
                }
                Intent.ACTION_SCREEN_ON -> resume()
                Intent.ACTION_USER_PRESENT -> {
                    resume()
                    if (screenOffAt != 0L && SystemClock.elapsedRealtime() - screenOffAt > AWAY_MS) brain.welcomeBack()
                    screenOffAt = 0L
                }
            }
        }
    }

    // ----------------------------------------------------------------- lifecycle
    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        startInForeground()
        if (!Settings.canDrawOverlays(this)) {       // the permission was taken away
            stopSelf()
            return
        }
        ui = if (Build.VERSION.SDK_INT >= 30) {
            val display = getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY)
            createDisplayContext(display).createWindowContext(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY, null)
        } else {
            this
        }
        windows = ui.getSystemService(WindowManager::class.java)
        sounds = Sounds(this)
        catView = CatView(ui).apply { setOnTouchListener(Fingers()) }
        catView.contentDescription = "Desktop cat"
        effects = EffectsView(
            ui, assets.bitmap("props/heart.png"), assets.bitmap("props/sparkle.png"), assets.bitmap("props/food_bowl.png"),
        )
        applySettings()
        brain.place(world.right - 90 * world.unit, world.floor)
        registerReceiver(
            screenEvents,
            IntentFilter().apply {
                addAction(Intent.ACTION_SCREEN_OFF)
                addAction(Intent.ACTION_SCREEN_ON)
                addAction(Intent.ACTION_USER_PRESENT)
            },
        )
        ui.registerComponentCallbacks(windowEvents)
        running = true
        resume()
        brain.welcomeBack()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!running) return START_NOT_STICKY
        when (intent?.action) {
            ACTION_OFF -> stopSelf()
            ACTION_FEED -> feed()
            ACTION_SLEEP -> toggleSleep()
            ACTION_SETTINGS -> applySettings()
            ACTION_MODE -> {
                applySettings()
                if (prefs.wander) brain.stroll() else brain.stay()
            }
            ACTION_FOCUS -> startFocus(intent.getIntExtra(EXTRA_MINUTES, 25))
            ACTION_FOCUS_STOP -> stopFocus()
            ACTION_FOCUS_DONE -> if (focusUntil != 0L) finishFocus()
        }
        val screenOn = getSystemService(PowerManager::class.java).isInteractive
        if (intent?.action != ACTION_OFF && screenOn) resume()
        return START_STICKY
    }

    override fun onDestroy() {
        handler.removeCallbacks(tick)
        handler.removeCallbacks(turned)
        if (running) {
            running = false
            ui.unregisterComponentCallbacks(windowEvents)
            unregisterReceiver(screenEvents)
            closeMenu()
            hideEffects()
            if (catShown) windows.removeView(catView)
            catShown = false
            if (focusUntil != 0L) getSystemService(AlarmManager::class.java).cancel(focusAlarm())
            focusUntil = 0
            sounds.release()
        }
        super.onDestroy()
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        screenTurned()
    }

    private fun screenTurned() {
        if (!running) return
        closeMenu()
        turned.run()
        handler.removeCallbacks(turned)
        handler.postDelayed(turned, 700)
    }

    private fun applySettings() {
        if (skin != prefs.skin) {
            skin = prefs.skin
            sprites = Sprites(assets, skin)
            brain.personality = PERSONALITIES.getValue(skin)
        }
        brain.affection = prefs.friend.affection
        if (running) showNotification()
        measureScreen()
    }

    private fun measureScreen() {
        val unit = (resources.displayMetrics.density * prefs.scale).toDouble()
        val width: Int
        val height: Int
        var top = 0
        var bottom = 0
        if (Build.VERSION.SDK_INT >= 30) {
            val metrics = windows.maximumWindowMetrics
            width = metrics.bounds.width()
            height = metrics.bounds.height()
            val bars = metrics.windowInsets.getInsetsIgnoringVisibility(
                WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout(),
            )
            top = bars.top
            bottom = bars.bottom
        } else {
            val size = android.graphics.Point()
            @Suppress("DEPRECATION")
            windows.defaultDisplay.getSize(size)     // without the navigation bar
            width = size.x
            height = size.y
        }
        world = World(0.0, top.toDouble(), width.toDouble(), (height - bottom).toDouble(), unit, prefs.wander, prefs.gravity)
        effects.unit = unit.toFloat()
    }

    private val sideways get() = world.right > world.floor
    private val hidden get() = prefs.hideSideways && sideways

    // ---------------------------------------------------------------- friendship
    private fun pet() {
        brain.pet()
        befriend("pet", State.HAPPY)
    }

    private fun feed() {
        brain.feed()
        befriend("feed", State.EAT)
    }

    private fun play() {
        brain.play()
        befriend("play", State.PLAY)
    }

    private val catName get() = prefs.nameOf(loadCats(assets).first { it.id == prefs.skin })

    /** Counts unless the cat did not want to (a sleeping cat wakes up first). */
    private fun befriend(what: String, wanted: State) {
        if (brain.state != wanted && brain.state != State.WAKE) return
        val friend = prefs.friend
        val better = friend.add(what, LocalDate.now().toString())
        prefs.friend = friend
        if (!better) return
        brain.affection = friend.affection
        brain.effects += listOf("heart", "sparkle", "heart")
        Toast.makeText(this, "You and $catName are now ${friend.title.lowercase()}!", Toast.LENGTH_LONG).show()
    }

    // --------------------------------------------------------------- focus timer
    /** The cat naps while you work and wakes you for a break. */
    private fun startFocus(minutes: Int) {
        focusMinutes = minutes
        focusUntil = System.currentTimeMillis() + minutes * 60_000L
        // the alarm also works while the screen is off
        getSystemService(AlarmManager::class.java)
            .setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, focusUntil, focusAlarm())
        brain.startFocus()
        showNotification()
    }

    private fun stopFocus() {
        getSystemService(AlarmManager::class.java).cancel(focusAlarm())
        focusUntil = 0
        brain.stopFocus(greet = false)
        showNotification()
    }

    private fun finishFocus() {
        getSystemService(AlarmManager::class.java).cancel(focusAlarm())
        focusUntil = 0
        brain.stopFocus()
        befriend("focus", brain.state)
        showNotification()
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(BREAKS, "Break time", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "When the focus timer is over"
            },
        )
        manager.notify(
            2,
            Notification.Builder(this, BREAKS)
                .setSmallIcon(R.drawable.ic_cat)
                .setContentTitle("Break time!")
                .setContentText("$catName napped next to you for $focusMinutes minutes. Stretch like a cat and drink some water.")
                .setStyle(Notification.BigTextStyle())
                .setAutoCancel(true)
                .build(),
        )
    }

    private fun focusAlarm(): PendingIntent = PendingIntent.getService(
        this, 7, Intent(this, CatService::class.java).setAction(ACTION_FOCUS_DONE), PendingIntent.FLAG_IMMUTABLE,
    )

    // ---------------------------------------------------------------------- loop
    private fun resume() {
        handler.removeCallbacks(tick)
        lastTick = SystemClock.uptimeMillis()
        handler.post(tick)
    }

    private fun tick() {
        if (hidden) {                                // e.g. a film in landscape; turning back wakes us
            hideEffects()
            if (catShown) windows.removeView(catView)
            catShown = false
            return
        }
        val now = SystemClock.uptimeMillis()
        val dt = (now - lastTick) / 1000.0
        lastTick = now
        val hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
        if (focusUntil != 0L && System.currentTimeMillis() >= focusUntil) finishFocus()
        brain.update(dt, world.copy(night = hour >= 23 || hour < 6))
        while (brain.sounds.isNotEmpty()) brain.sounds.removeFirst().let { if (prefs.sound) sounds.play(it) }
        draw()
        drawEffects(dt.toFloat())
        val wait = when {
            brain.sleeping -> 80L
            brain.moving || effects.active -> 33L
            else -> 100L
        }
        handler.postDelayed(tick, wait)
    }

    private fun draw() {
        val u = world.unit.toFloat()
        val sheet = brain.anim.sheet
        val flip = brain.facing < 0
        // The window hugs the space this animation needs: whatever it covers cannot be tapped.
        val space = sprites.space(sheet)
        val left = (if (flip) -space.right else space.left) * u
        val right = (if (flip) -space.left else space.right) * u
        val x = floor(brain.x + left).toInt()
        val y = floor(brain.y + space.top * u).toInt()
        val width = ceil(right - left).toInt() + 1
        val height = ceil((space.bottom - space.top) * u).toInt() + 1
        val feetX = (brain.x - x).toFloat()
        val feetY = (brain.y - y).toFloat()
        val frame = RectF(
            feetX + sprites.originX * u, feetY + sprites.originY * u,
            feetX + (sprites.originX + sprites.width) * u, feetY + (sprites.originY + sprites.height) * u,
        )
        catView.show(sprites.frame(sheet, brain.anim.index), frame, feetX, flip)
        val p = catParams
        if (catShown && p.x == x && p.y == y && p.width == width && p.height == height) return
        p.x = x
        p.y = y
        p.width = width
        p.height = height
        if (catShown) {
            windows.updateViewLayout(catView, p)
        } else {
            windows.addView(catView, p)
            catShown = true
            Log.i(TAG, "Cat on screen: $skin at $x,$y size ${width}x$height in $world")
        }
    }

    /** A second window above the cat, there only while something floats. */
    private fun drawEffects(dt: Float) {
        val u = world.unit.toFloat()
        if (brain.effects.isEmpty() && !effects.active && !brain.showBowl) {
            hideEffects()
            return
        }
        val width = (300 * u).roundToInt()
        val height = (210 * u).roundToInt()
        val x = (brain.x - width / 2).roundToInt()
        val y = (brain.y - height + 6 * u).roundToInt()
        if (effectsShown) effects.shift((x - effectParams.x).toFloat(), (y - effectParams.y).toFloat())
        val feetX = (brain.x - x).toFloat()
        val feetY = (brain.y - y).toFloat()
        val ears = feetY + sprites.box(brain.anim.sheet, brain.anim.index).top * u
        val side = brain.facing
        while (brain.effects.isNotEmpty()) {
            when (val kind = brain.effects.removeFirst()) {
                "zzz" -> effects.spawn(kind, feetX + side * 38 * u, ears + 4 * u, side)
                else -> effects.spawn(kind, feetX + side * 20 * u, ears - 6 * u, side)
            }
        }
        effects.bowlAt = if (brain.showBowl) feetX + side * 78 * u to feetY else null
        effects.update(dt)
        effectParams.x = x
        effectParams.y = y
        effectParams.width = width
        effectParams.height = height
        if (effectsShown) windows.updateViewLayout(effects, effectParams) else windows.addView(effects, effectParams)
        effectsShown = true
    }

    private fun hideEffects() {
        if (effectsShown) windows.removeView(effects)
        effectsShown = false
        effects.clear()
    }

    private fun overlay(touchable: Boolean) = WindowManager.LayoutParams().apply {
        type = WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        format = PixelFormat.TRANSLUCENT
        gravity = Gravity.TOP or Gravity.START
        flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
            WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        if (!touchable) {
            flags = flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
            alpha = 0.8f       // Android only lets touches through see-through windows up to this
        }
        if (Build.VERSION.SDK_INT >= 30) {
            fitInsetsTypes = 0
            layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
        }
    }

    // --------------------------------------------------------------------- touch
    /** Tap = pet, drag = pick up, long press = menu. */
    private inner class Fingers : View.OnTouchListener {
        private val slop = ViewConfiguration.get(this@CatService).scaledTouchSlop
        private var startX = 0f
        private var startY = 0f
        private var dragging = false
        private var longPressed = false
        private var speed: VelocityTracker? = null
        private val longPress = Runnable {
            longPressed = true
            openMenu()
        }

        @SuppressLint("ClickableViewAccessibility")
        override fun onTouch(view: View, event: MotionEvent): Boolean {
            // The window moves along with the finger, so use positions on the screen.
            val onScreen = MotionEvent.obtain(event).apply { offsetLocation(event.rawX - event.x, event.rawY - event.y) }
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    closeMenu()
                    startX = event.rawX
                    startY = event.rawY
                    dragging = false
                    longPressed = false
                    speed = VelocityTracker.obtain()
                    handler.postDelayed(longPress, ViewConfiguration.getLongPressTimeout().toLong())
                }
                MotionEvent.ACTION_MOVE -> {
                    val moved = abs(event.rawX - startX) > slop || abs(event.rawY - startY) > slop
                    if (moved && !dragging && !longPressed) {
                        handler.removeCallbacks(longPress)
                        dragging = true
                        brain.pickUp()
                    }
                    if (dragging) {
                        brain.carryTo(event.rawX.toDouble(), event.rawY + sprites.gripHeight * world.unit)
                        draw()
                    }
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    handler.removeCallbacks(longPress)
                    if (dragging) {
                        speed?.computeCurrentVelocity(1000)
                        brain.letGo((speed?.xVelocity ?: 0f).toDouble(), (speed?.yVelocity ?: 0f).toDouble(), world)
                    } else if (!longPressed && event.actionMasked == MotionEvent.ACTION_UP) {
                        pet()
                    }
                    dragging = false
                }
            }
            speed?.addMovement(onScreen)
            onScreen.recycle()
            if (event.actionMasked == MotionEvent.ACTION_UP || event.actionMasked == MotionEvent.ACTION_CANCEL) {
                speed?.recycle()
                speed = null
            }
            resume()
            return true
        }
    }

    // ---------------------------------------------------------------------- menu
    @SuppressLint("ClickableViewAccessibility")
    private fun openMenu() {
        closeMenu()
        val density = resources.displayMetrics.density
        val box = LinearLayout(ui).apply {
            orientation = LinearLayout.VERTICAL
            background = GradientDrawable().apply {
                cornerRadius = 22 * density
                setColor(Color.rgb(42, 37, 64))
                setStroke((1.5f * density).roundToInt(), Color.rgb(109, 92, 168))
            }
            setPadding((6 * density).roundToInt(), 0, (6 * density).roundToInt(), 0)
        }
        var row = LinearLayout(ui)
        fun nextRow() {
            row = LinearLayout(ui)
            box.addView(row)
        }
        fun button(label: String, action: () -> Unit) = row.addView(
            TextView(ui).apply {
                text = label
                textSize = 15f
                setTextColor(Color.rgb(242, 238, 255))
                gravity = Gravity.CENTER
                minHeight = (48 * density).roundToInt()
                setPadding((14 * density).roundToInt(), 0, (14 * density).roundToInt(), 0)
                setOnClickListener {
                    closeMenu()
                    action()
                    if (running) resume()
                }
            },
            LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f),
        )
        nextRow()
        button("Feed") { feed() }
        button("Play") { play() }
        button(if (brain.sleeping) "Wake up" else "Sleep") { toggleSleep() }
        nextRow()
        button(if (prefs.wander) "Stay here" else "Walk around") {
            prefs.wander = !prefs.wander
            measureScreen()
            if (prefs.wander) brain.stroll() else brain.stay()
        }
        if (focusUntil == 0L) button("Focus") { startFocus(25) } else button("Stop focus") { stopFocus() }
        button("Turn off") { stopSelf() }
        box.setOnTouchListener { _, event ->
            if (event.actionMasked == MotionEvent.ACTION_OUTSIDE) closeMenu()
            false
        }
        val wide = (330 * density).roundToInt().coerceAtMost((world.right - 16 * density).roundToInt())
        box.measure(View.MeasureSpec.makeMeasureSpec(wide, View.MeasureSpec.EXACTLY), View.MeasureSpec.UNSPECIFIED)
        val margin = 8 * density
        val params = overlay(touchable = true).apply {
            flags = flags or WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH
            title = "Cat menu"
            width = box.measuredWidth
            height = box.measuredHeight
            x = (brain.x - width / 2).coerceIn(margin.toDouble(), maxOf(margin.toDouble(), world.right - width - margin)).roundToInt()
            y = (brain.y - 150 * world.unit - height).coerceAtLeast(world.top + margin).roundToInt()
        }
        windows.addView(box, params)
        menu = box
        brain.waitForYou()
    }

    private fun closeMenu() {
        menu?.let(windows::removeView)
        menu = null
    }

    private fun toggleSleep() = if (brain.sleeping) brain.wakeUp() else brain.sleep()

    // -------------------------------------------------------------- notification
    private fun notification(): Notification {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, "Cat is on", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Shown while the cat is on your screen, with buttons to feed it or turn it off"
                setShowBadge(false)
            },
        )
        fun action(label: String, name: String): Notification.Action {
            val intent = Intent(this, CatService::class.java).setAction(name)
            val pending = PendingIntent.getService(this, name.hashCode(), intent, PendingIntent.FLAG_IMMUTABLE)
            return Notification.Action.Builder(null, label, pending).build()
        }
        val home = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
        )
        val focusing = focusUntil != 0L
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_cat)
            .setContentTitle(if (focusing) "$catName naps while you focus" else "$catName is on")
            .setContentText(if (focusing) "It wakes you for a break" else "Tap to pet, drag to carry, hold for more")
            .setShowWhen(focusing)
            .setUsesChronometer(focusing)
            .setChronometerCountDown(focusing)
            .setWhen(if (focusing) focusUntil else System.currentTimeMillis())
            .setOnlyAlertOnce(true)
            .setContentIntent(home)
            .setOngoing(true)
            .addAction(action("Feed", ACTION_FEED))
            .addAction(action("Sleep / wake", ACTION_SLEEP))
            .addAction(action("Turn off", ACTION_OFF))
            .build()
    }

    private fun showNotification() = getSystemService(NotificationManager::class.java).notify(1, notification())

    private fun startInForeground() {
        val notification = notification()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(1, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(1, notification)
        }
    }

    companion object {
        private const val TAG = "DesktopCat"
        private const val CHANNEL = "cat"
        private const val AWAY_MS = 5 * 60 * 1000L
        private const val ACTION_OFF = "off"
        private const val ACTION_FEED = "feed"
        private const val ACTION_SLEEP = "sleep"
        private const val ACTION_SETTINGS = "settings"
        private const val ACTION_MODE = "mode"
        private const val ACTION_FOCUS = "focus"
        private const val ACTION_FOCUS_STOP = "focus-stop"
        private const val ACTION_FOCUS_DONE = "focus-done"
        private const val EXTRA_MINUTES = "minutes"
        private const val BREAKS = "breaks"

        /** When the focus timer ends (clock time), or 0. */
        var focusUntil = 0L
            private set
        private var focusMinutes = 0

        /** Whether the cat is on (the activity and this service share one process). */
        var running = false
            private set

        fun start(context: Context) {
            context.startForegroundService(Intent(context, CatService::class.java))
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, CatService::class.java))
        }

        fun settingsChanged(context: Context) = tell(context, ACTION_SETTINGS)
        fun modeChanged(context: Context) = tell(context, ACTION_MODE)
        fun stopFocus(context: Context) = tell(context, ACTION_FOCUS_STOP)
        fun focus(context: Context, minutes: Int) = tell(context, ACTION_FOCUS) { putExtra(EXTRA_MINUTES, minutes) }

        private fun tell(context: Context, action: String, extra: Intent.() -> Unit = {}) {
            if (running) context.startService(Intent(context, CatService::class.java).setAction(action).apply(extra))
        }
    }
}
