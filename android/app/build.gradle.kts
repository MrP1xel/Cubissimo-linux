plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Même numéro de version que l'application Linux.
val version = Regex("""(?m)^VERSION = "(\d+)\.(\d+)\.(\d+)"$""")
    .find(rootDir.resolve("../src/cubissimo.py").readText())!!.destructured.toList()
val keystore: String? = System.getenv("CUBISSIMO_KEYSTORE")

android {
    namespace = "io.github.mrp1xel.cubissimo"
    compileSdk {
        version = release(37) { minorApiLevel = 1 }
    }

    defaultConfig {
        applicationId = "io.github.mrp1xel.cubissimo"
        minSdk = 26
        targetSdk = 36
        versionName = version.joinToString(".")
        versionCode = version.fold(0) { code, part -> code * 100 + part.toInt() }
    }

    signingConfigs {
        if (keystore != null) {
            create("release") {
                storeFile = file(keystore)
                storePassword = System.getenv("CUBISSIMO_KEYSTORE_PASSWORD")
                keyAlias = "cubissimo"
                keyPassword = System.getenv("CUBISSIMO_KEYSTORE_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions.unitTests.isIncludeAndroidResources = true
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.12.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.core:core-ktx:1.20.0")
    implementation("androidx.activity:activity-compose:1.13.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.11.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.18.1")
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
