package io.github.kevin19e.desktopcat.stage

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.hardware.camera2.CameraAccessException
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.View
import android.view.WindowInsetsController
import android.widget.ScrollView
import kotlin.math.PI
import kotlin.math.sin

/**
 * adb shell am start -n io.github.kevin19e.desktopcat.stage/.StageActivity --es do music
 * (music, alarm, photo, quiet, light, dark)
 */
class StageActivity : Activity() {
    private var player: AudioTrack? = null
    private var camera: CameraDevice? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(ScrollView(this).apply {
            setBackgroundColor(Color.rgb(236, 238, 243))
            isVerticalScrollBarEnabled = false
            addView(Feed(context))
        })
        if (Build.VERSION.SDK_INT >= 30) {                 // dark icons on the light page
            val bars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
            window.insetsController?.setSystemBarsAppearance(bars, bars)
        }
        act(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        act(intent)
    }

    private fun act(intent: Intent) {
        when (intent.getStringExtra("do")) {
            "music" -> play(AudioAttributes.USAGE_MEDIA)
            "alarm" -> play(AudioAttributes.USAGE_ALARM)
            "photo" -> photo()
            "quiet" -> stop()
            "light" -> light(true)
            "dark" -> light(false)
        }
    }

    private fun stop() {
        player?.release()
        player = null
        closeCamera()
    }

    private fun closeCamera() {
        camera?.close()
        camera = null
    }

    /** Opens the camera like a camera app does. */
    @SuppressLint("MissingPermission")
    private fun photo() {
        val cameras = getSystemService(CameraManager::class.java)
        val first = cameras.cameraIdList.firstOrNull()
        if (first == null) {
            Log.i("Stage", "This phone has no camera")
            return
        }
        val opened = object : CameraDevice.StateCallback() {
            override fun onOpened(device: CameraDevice) {
                camera = device
                Log.i("Stage", "The camera is open")
            }

            override fun onDisconnected(device: CameraDevice) = device.close()

            override fun onError(device: CameraDevice, error: Int) {
                Log.i("Stage", "The camera has error $error")
                device.close()
            }
        }
        cameras.openCamera(first, opened, Handler(Looper.getMainLooper()))
    }

    private fun play(usage: Int) {
        stop()
        val rate = 22050
        val tune = intArrayOf(262, 330, 392, 523, 392, 330, 294, 349, 440, 587, 440, 349)
        val sound = ShortArray(rate / 4 * tune.size) { (6000 * sin(2 * PI * tune[it / (rate / 4)] * it / rate)).toInt().toShort() }
        player = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(usage).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
            .setAudioFormat(
                AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(rate)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build(),
            )
            .setTransferMode(AudioTrack.MODE_STATIC)
            .setBufferSizeInBytes(sound.size * 2)
            .build().apply {
                write(sound, 0, sound.size)
                setLoopPoints(0, sound.size, -1)
                play()
            }
    }

    private fun light(on: Boolean) {
        closeCamera()                                      // it would keep the light for itself
        val cameras = getSystemService(CameraManager::class.java)
        val camera = cameras.cameraIdList.firstOrNull { cameras.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true }
        if (camera == null) {
            Log.i("Stage", "This phone has no flashlight")
            return
        }
        try {
            cameras.setTorchMode(camera, on)
        } catch (e: CameraAccessException) {
            Log.i("Stage", "The light can't be used now: ${e.message}")
        }
    }

    override fun onDestroy() {
        stop()
        super.onDestroy()
    }
}

/** Posts without any words, names or brands. */
private class Feed(context: Context) : View(context) {
    private val dp = resources.displayMetrics.density
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val pictures = intArrayOf(Color.rgb(186, 204, 226), Color.rgb(222, 203, 190), Color.rgb(197, 214, 194), Color.rgb(213, 200, 226))

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) =
        setMeasuredDimension(MeasureSpec.getSize(widthMeasureSpec), ((64 + POSTS * 288) * dp).toInt())

    private fun box(canvas: Canvas, left: Float, top: Float, right: Float, bottom: Float, round: Float, color: Int) {
        paint.color = color
        canvas.drawRoundRect(left * dp, top * dp, right * dp, bottom * dp, round * dp, round * dp, paint)
    }

    override fun onDraw(canvas: Canvas) {
        val right = width / dp - 14
        for (i in 0 until POSTS) {
            val y = 64f + i * 288
            box(canvas, 14f, y, right, y + 274, 18f, Color.WHITE)
            box(canvas, 28f, y + 14, 64f, y + 50, 18f, SOFT)
            box(canvas, 74f, y + 18, 74f + 110 + i * 37 % 60, y + 28, 5f, SOFT)
            box(canvas, 74f, y + 36, 74f + 60 + i * 23 % 50, y + 44, 4f, PALE)
            box(canvas, 28f, y + 62, right - 14, y + 214, 10f, pictures[i % pictures.size])
            box(canvas, 28f, y + 226, right - 40 - i * 41 % 90, y + 236, 5f, SOFT)
            box(canvas, 28f, y + 246, right - 120 - i * 29 % 80, y + 254, 4f, PALE)
        }
    }

    private companion object {
        const val POSTS = 60
        val SOFT = Color.rgb(214, 216, 226)
        val PALE = Color.rgb(228, 229, 237)
    }
}
