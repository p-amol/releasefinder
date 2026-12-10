// Read first by Gradle: where to find plugins and libraries, and which
// modules make up the project.

pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    // Every library comes from the repositories listed here; a module may
    // not add its own.
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "releasefinder"
include(":app")
include(":core")
