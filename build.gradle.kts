plugins {
    // AGP 9.5.3 provides built-in Kotlin support; do not add the legacy Kotlin Android plugin.
    alias(libs.plugins.android.application) apply false
}
