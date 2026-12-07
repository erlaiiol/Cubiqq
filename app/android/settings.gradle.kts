pluginManagement {
    val flutterSdkPath =
        run {
            val properties = java.util.Properties()
            file("local.properties").inputStream().use { properties.load(it) }
            val flutterSdkPath = properties.getProperty("flutter.sdk")
            require(flutterSdkPath != null) { "flutter.sdk not set in local.properties" }
            flutterSdkPath
        }

    includeBuild("$flutterSdkPath/packages/flutter_tools/gradle")

    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

plugins {
    id("dev.flutter.flutter-plugin-loader") version "1.0.0"
    id("com.android.application") version "9.1.0" apply false
    id("org.jetbrains.kotlin.android") version "2.4.0" apply false
    // Requis par ar_flutter_plugin_plus (voir docs/phase/phase-8-ar-camera.md), qui exige un
    // JDK 17 précis pour son propre toolchain Gradle — sans ce résolveur, Gradle refuse de
    // télécharger automatiquement un JDK 17 même si un JDK 21/25 est déjà installé sur la
    // machine, et le build échoue avec "Toolchain download repositories have not been
    // configured".
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

include(":app")
