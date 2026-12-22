package io.github.kevin19e.desktopcat

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool

/** The desktop cat's synthesized sounds. Stays quiet when the phone is on silent. */
class Sounds(context: Context) {
    private val audio = context.getSystemService(android.media.AudioManager::class.java)
    private val pool = SoundPool.Builder().setMaxStreams(2).setAudioAttributes(
        AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build(),
    ).build()
    private val ids = mapOf(
        "meow" to R.raw.meow, "mew" to R.raw.mew, "purr" to R.raw.purr,
        "crunch" to R.raw.crunch, "chirp" to R.raw.chirp, "hop" to R.raw.hop,
    ).mapValues { pool.load(context, it.value, 1) }

    fun play(name: String) {
        if (audio.ringerMode != android.media.AudioManager.RINGER_MODE_NORMAL) return
        ids[name]?.let { pool.play(it, 0.5f, 0.5f, 1, 0, 1f) }
    }

    fun release() = pool.release()
}
