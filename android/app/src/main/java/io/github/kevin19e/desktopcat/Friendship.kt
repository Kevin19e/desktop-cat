package io.github.kevin19e.desktopcat

/** A cat's name and how good friends you are. Mirrors desktop_cat/friendship.py. */
data class Friend(var name: String = "", var points: Int = 0, var day: String = "", var today: Int = 0) {
    val level get() = LEVELS.indexOfLast { points >= it.first }
    val title get() = LEVELS[level].second

    /** Points to the next level (0 = there is none). */
    val missing get() = LEVELS.getOrNull(level + 1)?.let { it.first - points } ?: 0

    /** Chance that the cat shows you a heart by itself. */
    val affection get() = 0.06 * level

    /** You did something nice. True = you just became better friends. */
    fun add(what: String, onDay: String): Boolean {
        if (onDay != day) {
            day = onDay
            today = 0
        }
        val before = level
        val gained = POINTS.getValue(what).coerceAtMost(PER_DAY - today)
        today += gained
        points += gained
        return level > before
    }

    companion object {
        val LEVELS = listOf(
            0 to "New friends", 30 to "Good friends", 100 to "Close friends", 250 to "Best friends", 600 to "Inseparable",
        )
        val POINTS = mapOf("pet" to 1, "feed" to 3, "play" to 2, "focus" to 10, "break" to 5)
        const val PER_DAY = 40              // friendship takes time, not a hundred taps
        const val MAX_NAME = 20

        fun cleanName(text: String) = text.trim().replace(Regex("\\s+"), " ").take(MAX_NAME).trim()
    }
}
