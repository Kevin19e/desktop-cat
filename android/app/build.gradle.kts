plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "io.github.kevin19e.desktopcat"
    compileSdk = 36
    defaultConfig {
        applicationId = "io.github.kevin19e.desktopcat"
        minSdk = 26
        targetSdk = 36
        versionCode = 3
        versionName = "1.1.0"
    }
    // The key is not in this repo. GitHub signs releases with a hidden copy of it.
    System.getenv("KEYSTORE")?.let { key ->
        signingConfigs.create("release") {
            storeFile = file(key)
            storePassword = System.getenv("KEYSTORE_PASSWORD")
            keyAlias = "desktopcat"
            keyPassword = System.getenv("KEYSTORE_PASSWORD")
        }
        buildTypes.getByName("release").signingConfig = signingConfigs.getByName("release")
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    // The same cats as on the desktop: assets/cats and assets/props of this repo.
    sourceSets["main"].assets.srcDir("../../assets")
    androidResources { ignoreAssetsPattern = "!icons:!.*" }
    buildFeatures { buildConfig = true }
}

dependencies {
    testImplementation("junit:junit:4.13.2")   // the app itself uses no libraries
}
