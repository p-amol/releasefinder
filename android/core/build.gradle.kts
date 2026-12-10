// The core module: the maths, in plain Kotlin with no Android in it. Its
// tests run on the computer's JVM in seconds, without a phone or emulator.
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlin.jvm)
}

// Produce Java 17 bytecode, the same as the app module, which uses this one.
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions {
        jvmTarget = JvmTarget.JVM_17
    }
}

dependencies {
    // No main dependencies: the solver ports line by line, with no libraries.
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    // Reads the shared test cases in testdata/*.json.
    testImplementation(libs.kotlinx.serialization.json)
    testRuntimeOnly(libs.junit.platform.launcher)
}

// The shared test cases, also used by the Python tests (repository root).
val testdata = rootProject.layout.projectDirectory.dir("../testdata")

tasks.test {
    useJUnitPlatform()
    // Tell the tests where testdata/ is, and rerun them when it changes.
    systemProperty("testdata.dir", testdata.asFile.absolutePath)
    inputs.dir(testdata).withPropertyName("testdata")
}
