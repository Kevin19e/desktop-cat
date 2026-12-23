package io.github.kevin19e.desktopcat

import android.app.UiModeManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.res.Configuration
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.AudioPlaybackConfiguration
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.SystemClock
import android.telephony.TelephonyManager

/**
 * What the cat notices about the phone. None of it needs a permission: Android tells every app that something
 * plays, but not what, and that the camera is in use, but not what it sees. Nothing is stored.
 */
class Senses(private val context: Context, private val handler: Handler, private val notice: (News) -> Unit) {
    enum class News { MUSIC, CHARGER, BATTERY_LOW, BATTERY_OKAY, LIGHT_ON, LIGHT_OFF, SHAKEN }

    private val audio = context.getSystemService(AudioManager::class.java)
    private val cameras: CameraManager? = context.getSystemService(CameraManager::class.java)
    private val sensors: SensorManager? = context.getSystemService(SensorManager::class.java)
    private val phone: TelephonyManager? = context.getSystemService(TelephonyManager::class.java)
    private val seen = HashSet<String>()                   // cameras that work
    private val inUse = HashSet<String>()                  // ... and that some app uses now
    private val lights = HashMap<String, Boolean>()
    private val shaking = ShakeDetector()
    private var musicSince = 0L
    private var quietSince = -QUIET_MS

    var music = false
        private set

    /** A call or an alarm: whatever is on top of the screen has to go at once. */
    val calling: Boolean
        get() = audio.mode != AudioManager.MODE_NORMAL || ringsSilently() ||
            audio.activePlaybackConfigurations.any { it.audioAttributes.usage in URGENT }

    /**
     * A silent phone plays nothing when somebody calls. Newer versions of Android want a permission for this
     * question; there the cat goes when the call is answered, and until then the call is shown above it.
     */
    @Suppress("DEPRECATION")
    private fun ringsSilently() =
        Build.VERSION.SDK_INT < 31 && phone != null && phone.callState != TelephonyManager.CALL_STATE_IDLE

    /** Not the moment for a break, also because of a photo or because the phone shows the way in a car. */
    val busy: Boolean
        get() = calling || inUse.isNotEmpty() ||
            context.getSystemService(UiModeManager::class.java)?.currentModeType == Configuration.UI_MODE_TYPE_CAR

    // ----------------------------------------------------------------------- what
    private val playback = object : AudioManager.AudioPlaybackCallback() {
        override fun onPlaybackConfigChanged(configs: List<AudioPlaybackConfiguration>) = listen(configs)
    }

    // A click or a short clip is not music yet.
    private val stillPlaying = Runnable {
        if (audio.getStreamVolume(AudioManager.STREAM_MUSIC) > 0) notice(News.MUSIC)
    }

    private fun listen(configs: List<AudioPlaybackConfiguration>) {
        val playing = configs.any { it.audioAttributes.usage in MUSIC }
        if (playing == music) return
        music = playing
        handler.removeCallbacks(stillPlaying)
        val now = SystemClock.elapsedRealtime()
        if (!playing) {
            if (now - musicSince > LISTEN_MS) quietSince = now
            return
        }
        musicSince = now
        if (now - quietSince >= QUIET_MS) handler.postDelayed(stillPlaying, LISTEN_MS)
    }

    private val power = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (intent.action) {
                Intent.ACTION_POWER_CONNECTED -> {
                    notice(News.BATTERY_OKAY)
                    notice(News.CHARGER)
                }
                Intent.ACTION_POWER_DISCONNECTED -> if (nearlyEmpty()) notice(News.BATTERY_LOW)
                Intent.ACTION_BATTERY_LOW -> notice(News.BATTERY_LOW)
                Intent.ACTION_BATTERY_OKAY -> notice(News.BATTERY_OKAY)
            }
        }
    }

    private fun nearlyEmpty(): Boolean {
        val battery = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return false
        val level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, 100) * 100 / battery.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        return level <= 15 && battery.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) == 0
    }

    private val torch = object : CameraManager.TorchCallback() {
        override fun onTorchModeChanged(camera: String, on: Boolean) {
            val before = lights.put(camera, on)
            if (on && before == false) notice(News.LIGHT_ON)      // the first report only tells how it is
            if (!on && before == true) notice(News.LIGHT_OFF)
        }
    }

    private val camera = object : CameraManager.AvailabilityCallback() {
        override fun onCameraAvailable(camera: String) {
            seen += camera
            inUse -= camera
        }

        /** Some phones list a camera that is never available. Nobody takes a photo with that one. */
        override fun onCameraUnavailable(camera: String) {
            if (camera in seen) inUse += camera
        }
    }

    private val movement = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            val (x, y, z) = event.values
            if (shaking.feel(event.timestamp / 1_000_000, x, y, z)) notice(News.SHAKEN)
        }

        override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) = Unit
    }

    // --------------------------------------------------------------------- on/off
    private var on = false
    private var feeling = false

    /** Always watched, because a break must not come in the middle of a photo. */
    init {
        cameras?.registerAvailabilityCallback(camera, handler)
    }

    /** [reactions]: the user wants the cat to notice things. Shaking is only felt while the screen is on. */
    fun set(reactions: Boolean, screenOn: Boolean) {
        if (reactions != on) {
            on = reactions
            if (on) start() else stop()
        }
        if ((on && screenOn) != feeling) {
            feeling = on && screenOn
            if (feeling) {
                sensors?.registerListener(
                    movement, sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), 60_000, 120_000, handler,
                )
            } else {
                sensors?.unregisterListener(movement)
            }
        }
    }

    private fun start() {
        music = audio.activePlaybackConfigurations.any { it.audioAttributes.usage in MUSIC }
        audio.registerAudioPlaybackCallback(playback, handler)
        context.registerReceiver(
            power,
            IntentFilter().apply {
                addAction(Intent.ACTION_POWER_CONNECTED)
                addAction(Intent.ACTION_POWER_DISCONNECTED)
                addAction(Intent.ACTION_BATTERY_LOW)
                addAction(Intent.ACTION_BATTERY_OKAY)
            },
        )
        lights.clear()
        cameras?.registerTorchCallback(torch, handler)
        if (nearlyEmpty()) notice(News.BATTERY_LOW)
    }

    private fun stop() {
        handler.removeCallbacks(stillPlaying)
        audio.unregisterAudioPlaybackCallback(playback)
        context.unregisterReceiver(power)
        cameras?.unregisterTorchCallback(torch)
        music = false
        notice(News.LIGHT_OFF)
        notice(News.BATTERY_OKAY)
    }

    fun release() {
        set(reactions = false, screenOn = false)
        cameras?.unregisterAvailabilityCallback(camera)
    }

    private companion object {
        const val QUIET_MS = 20_000L                       // music after this much silence is news
        const val LISTEN_MS = 1200L
        val MUSIC = setOf(AudioAttributes.USAGE_MEDIA, AudioAttributes.USAGE_GAME)
        val URGENT = setOf(
            AudioAttributes.USAGE_ALARM, AudioAttributes.USAGE_NOTIFICATION_RINGTONE,
            AudioAttributes.USAGE_VOICE_COMMUNICATION, AudioAttributes.USAGE_VOICE_COMMUNICATION_SIGNALLING,
        )
    }
}

/** Shaking: for half a second, nearly everything the phone feels is much stronger than gravity. */
class ShakeDetector {
    private val felt = ArrayDeque<Pair<Long, Boolean>>()
    private var quietUntil = Long.MIN_VALUE

    /** A measurement of the phone's movement in m/s², at this time. True = it was just shaken. */
    fun feel(atMs: Long, x: Float, y: Float, z: Float): Boolean {
        if (atMs < quietUntil) return false
        felt.addLast(atMs to (x * x + y * y + z * z > STRONG * STRONG))
        while (atMs - felt.first().first > 500) felt.removeFirst()
        if (felt.size < 4 || atMs - felt.first().first < 300) return false
        if (felt.count { it.second } < 0.75 * felt.size) return false
        felt.clear()
        quietUntil = atMs + 6000
        return true
    }

    private companion object {
        const val STRONG = 13f
    }
}
