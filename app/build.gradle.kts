plugins {
    alias(libs.plugins.android.application)
}

val releaseStorePath = providers.environmentVariable("ANDROID_KEYSTORE_PATH").orNull
val releaseStorePassword = providers.environmentVariable("ANDROID_KEYSTORE_PASSWORD").orNull
val releaseKeyAlias = providers.environmentVariable("ANDROID_KEY_ALIAS").orNull
val releaseKeyPassword = providers.environmentVariable("ANDROID_KEY_PASSWORD").orNull
val releaseSigningConfigured = listOf(
    releaseStorePath,
    releaseStorePassword,
    releaseKeyAlias,
    releaseKeyPassword
).all { !it.isNullOrBlank() }

val compileSdkPinned = providers.gradleProperty("hearAssist.compileSdk").get().toInt()
val buildToolsPinned = providers.gradleProperty("hearAssist.buildToolsVersion").get()
val ndkPinned = providers.gradleProperty("hearAssist.ndkVersion").get()
val cmakePinned = providers.gradleProperty("hearAssist.cmakeVersion").get()
val minSdkPinned = providers.gradleProperty("hearAssist.minSdk").get().toInt()
val targetSdkPinned = providers.gradleProperty("hearAssist.targetSdk").get().toInt()
val versionCodePinned = providers.gradleProperty("hearAssist.versionCode").get().toInt()
val versionNamePinned = providers.gradleProperty("hearAssist.versionName").get()

android {
    namespace = "com.paaladin.hearassist"
    compileSdk = compileSdkPinned
    buildToolsVersion = buildToolsPinned
    ndkVersion = ndkPinned

    defaultConfig {
        applicationId = "com.paaladin.hearassist"
        minSdk = minSdkPinned
        // Conservative runtime target for this sideload/test build; compileSdk remains current.
        targetSdk = targetSdkPinned
        versionCode = versionCodePinned
        versionName = versionNamePinned

        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64")
        }

        externalNativeBuild {
            cmake {
                cppFlags += listOf(
                    "-std=c++17",
                    "-O3",
                    "-fno-exceptions",
                    "-fno-rtti"
                )
                arguments += listOf("-DANDROID_STL=c++_shared")
            }
        }
    }

    buildFeatures {
        prefab = true
    }

    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = cmakePinned
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    if (releaseSigningConfigured) {
        signingConfigs {
            create("release") {
                storeFile = file(releaseStorePath!!)
                storePassword = releaseStorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
            }
        }
    }

    buildTypes {
        getByName("debug") {
            // Same application ID as v3.0.0. Signature rules still apply when updating.
        }
        getByName("release") {
            isMinifyEnabled = false
            if (releaseSigningConfigured) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    packaging {
        jniLibs {
            useLegacyPackaging = false
        }
    }
}

dependencies {
    implementation(libs.oboe)
}
