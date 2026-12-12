plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}
android {
    namespace = "org.d75gateway.preview"
    compileSdk = 35
    defaultConfig {
        applicationId = "org.d75gateway.preview"
        minSdk = 29
        targetSdk = 35
        versionCode = 807
        versionName = "0.8.7-preview"
        ndk { abiFilters += "arm64-v8a" }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}
// Stage only the shared package, not the repository, git data or user files.
val stagePython by tasks.registering(Sync::class) {
    from(rootProject.projectDir.parentFile.resolve("d75gateway")) {
        into("d75gateway")
        include("**/*.py", "web/assets/*.html", "web/assets/*.css", "web/assets/*.js",
                "resources/defaults/audio/*.ambe", "resources/defaults/audio/*.indx",
                "resources/defaults/hosts/*.txt", "resources/defaults/hosts/upstream/*.txt")
        exclude("**/__pycache__/**")
    }
    into(layout.buildDirectory.dir("shared-python"))
}
chaquopy {
    defaultConfig {
        version = "3.13"
        buildPython("python3.13")
        extractPackages("d75gateway")
    }
    sourceSets { getByName("main") { srcDir(layout.buildDirectory.dir("shared-python").get().asFile) } }
}
// The staged source directory must exist before Chaquopy inspects it.
tasks.configureEach {
    if (name.startsWith("generate") && name.contains("Python") ||
        name.startsWith("merge") && name.contains("Python")) dependsOn(stagePython)
}
tasks.named("preBuild") { dependsOn(stagePython) }
