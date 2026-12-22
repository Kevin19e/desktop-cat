package io.github.kevin19e.desktopcat

import android.content.Context

/** The user's choices. */
class Prefs(context: Context) {
    private val store = context.getSharedPreferences("cat", Context.MODE_PRIVATE)

    var skin: String
        get() = store.getString("skin", "tabby")!!.takeIf { it in PERSONALITIES } ?: "tabby"
        set(value) = store.edit().putString("skin", value).apply()

    /** Size compared to the desktop cat. */
    var scale: Float
        get() = store.getFloat("scale", NORMAL).coerceIn(0.3f, 1.5f)
        set(value) = store.edit().putFloat("scale", value).apply()

    var sound by flag("sound", true)
    var wander by flag("wander", true)
    var gravity by flag("gravity", true)
    var hideSideways by flag("hideSideways", true)

    private fun flag(key: String, default: Boolean) = object : kotlin.properties.ReadWriteProperty<Prefs, Boolean> {
        override fun getValue(thisRef: Prefs, property: kotlin.reflect.KProperty<*>) = store.getBoolean(key, default)
        override fun setValue(thisRef: Prefs, property: kotlin.reflect.KProperty<*>, value: Boolean) =
            store.edit().putBoolean(key, value).apply()
    }

    var friend: Friend
        get() = skin.let {
            Friend(
                store.getString("name-$it", "")!!, store.getInt("points-$it", 0),
                store.getString("day-$it", "")!!, store.getInt("today-$it", 0),
            )
        }
        set(value) = skin.let {
            store.edit().putString("name-$it", value.name).putInt("points-$it", value.points)
                .putString("day-$it", value.day).putInt("today-$it", value.today).apply()
        }

    fun nameOf(cat: CatInfo) = store.getString("name-${cat.id}", "")!!.ifEmpty { cat.name }

    companion object {
        const val SMALL = 0.5f
        const val NORMAL = 0.7f
        const val LARGE = 1.0f
    }
}
