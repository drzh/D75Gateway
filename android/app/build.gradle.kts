plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}
val localDecoderDir = providers.gradleProperty("d75LocalDecoderDir").orNull
android {
    namespace = "org.d75gateway.preview"
    compileSdk = 35
    defaultConfig {
        applicationId = "org.d75gateway.preview"
        minSdk = 29
        targetSdk = 35
        versionCode = 901
        versionName = "0.9.1"
        ndk { abiFilters += "arm64-v8a" }
    }
    // Default builds never include locally staged vocoder libraries.
    sourceSets.getByName("main").jniLibs.setSrcDirs(
        if (localDecoderDir == null) emptyList<File>() else listOf(file(localDecoderDir)))
    if (localDecoderDir != null) {
        require(file(localDecoderDir).isAbsolute && file(localDecoderDir).isDirectory)
        for (name in listOf("libd75rx.so", "libmbe-neo.so")) {
            require(file(localDecoderDir).resolve("arm64-v8a/$name").isFile) { "Missing local decoder $name" }
        }
    }
    val keystore = System.getenv("D75_KEYSTORE")
    if (!keystore.isNullOrBlank()) {
        val stable = signingConfigs.create("stable") {
            storeFile = file(keystore)
            storePassword = requireNotNull(System.getenv("D75_STORE_PASSWORD"))
            keyAlias = requireNotNull(System.getenv("D75_KEY_ALIAS"))
            keyPassword = requireNotNull(System.getenv("D75_KEY_PASSWORD"))
        }
        buildTypes.getByName("release") { signingConfig = stable }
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
        buildPython(providers.gradleProperty("d75BuildPython").orElse("python3.13").get())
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
