plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// A pretend app for the virtual phones: something to scroll, a tune, an alarm and the flashlight.
// Only for the tests and pictures; it is never part of Desktop Cat.
android {
    namespace = "io.github.kevin19e.desktopcat.stage"
    compileSdk = 36
    defaultConfig {
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
