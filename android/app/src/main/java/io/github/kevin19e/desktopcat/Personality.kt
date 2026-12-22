package io.github.kevin19e.desktopcat

/** What makes each cat different. Mirrors desktop_cat/personality.py. */
class Personality(
    val motto: String = "",
    val likes: Map<String, Double> = emptyMap(),  // multipliers for WEIGHTS (missing = 1)
    val pace: Double = 1.0,       // how long it stays with one thing (below 1 = restless)
    val sleepy: Double = 1.0,     // how fast it gets tired
    val nap: Double = 1.0,        // how long naps last
    val chatty: Double = 0.03,    // chance of a little meow when it picks something to do
    val curious: Double = 0.0,    // chance of a "?" while looking around
    val patience: Int = 99,       // pets in a row before it has had enough
)

val PERSONALITIES: Map<String, Personality> = mapOf(
    "tabby" to Personality("Curious explorer", mapOf("look" to 2.5, "walk" to 1.3), curious = 0.5),
    "orange" to Personality(
        "Pure chaos", mapOf("run" to 5.0, "play" to 3.0, "jump" to 4.0, "sit" to 0.5),
        pace = 0.6, sleepy = 0.7, nap = 0.7,
    ),
    "tuxedo" to Personality(
        "Very dignified", mapOf("sit" to 2.5, "run" to 0.15, "jump" to 0.3, "play" to 0.4),
        pace = 1.4, patience = 4,
    ),
    "siamese" to Personality("Never stops talking", mapOf("look" to 1.5, "walk" to 1.2), chatty = 0.4),
    "fluffy" to Personality(
        "Professional napper", mapOf("walk" to 0.6, "run" to 0.3, "jump" to 0.4),
        pace = 1.5, sleepy = 2.5, nap = 1.6,
    ),
)
