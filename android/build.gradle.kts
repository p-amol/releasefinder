// Root build file. It only declares the plugins the modules use, with their
// versions (from gradle/libs.versions.toml), without applying them here.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.compose) apply false
    alias(libs.plugins.kotlin.jvm) apply false
}
