buildscript {
    repositories {
        google()
        mavenCentral()
    }
    dependencies {
        // Kotlin est intégré au plugin Android : on fixe sa version pour qu'elle suive celle du plugin Compose.
        classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.5.0")
    }
}

plugins {
    id("com.android.application") version "9.5.3" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.5.0" apply false
}
