import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("kotlin-parcelize")
}

android {
    namespace = "com.example.faceapp"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.faceapp"
        // SharedMemory 需要 API 27+（第 7 周零拷贝优化）
        minSdk = 27
        targetSdk = 36
        versionCode = 1
        versionName = "1.0.0"

        // 只打包 arm64-v8a，APK 体积和构建时间都减半（真机基本都是 arm64）
        ndk { abiFilters += listOf("arm64-v8a") }
    }

    // 课程实验用的演示签名（密钥随仓库提供，切勿用于正式发布）
    signingConfigs {
        create("release") {
            storeFile = rootProject.file("keystore/demo-release.jks")
            storePassword = "facelab123"
            keyAlias = "facelab"
            keyPassword = "facelab123"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("release")
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        viewBinding = true
        buildConfig = true
        aidl = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.17.0")
    implementation("androidx.appcompat:appcompat:1.8.0")
    implementation("com.google.android.material:material:1.14.0")
    implementation("androidx.constraintlayout:constraintlayout:2.2.2")
    implementation("androidx.activity:activity-ktx:1.13.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.11.1")

    // 协程
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")

    // CameraX：前置摄像头采集与实时帧分析
    val camerax = "1.7.0"
    implementation("androidx.camera:camera-core:$camerax")
    implementation("androidx.camera:camera-camera2:$camerax")
    implementation("androidx.camera:camera-lifecycle:$camerax")
    implementation("androidx.camera:camera-view:$camerax")

    // 端侧推理：ONNX Runtime Mobile
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.32.0")
}
