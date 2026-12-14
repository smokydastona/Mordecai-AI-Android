plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

val androidVersionCode = providers.environmentVariable("MORDECAI_ANDROID_VERSION_CODE").orNull?.toIntOrNull() ?: 1
val androidVersionName = providers.environmentVariable("MORDECAI_ANDROID_VERSION_NAME").orNull ?: "0.1.0"
val githubReleaseRepository = providers.environmentVariable("MORDECAI_GITHUB_RELEASE_REPOSITORY").orNull ?: "smokydastona/Mordecai-AI-Android"
val releaseManifestAsset = providers.environmentVariable("MORDECAI_RELEASE_MANIFEST_ASSET").orNull ?: "mordecai-release-v1.json"
val releaseSignatureAsset = providers.environmentVariable("MORDECAI_RELEASE_SIGNATURE_ASSET").orNull ?: "mordecai-release-v1.sig"
val releasePublicKeyBase64 = providers.environmentVariable("MORDECAI_RELEASE_ED25519_PUBLIC_KEY_BASE64").orNull ?: ""

fun escapedBuildConfigString(value: String): String = value
    .replace("\\", "\\\\")
    .replace("\"", "\\\"")
    .replace("\n", "\\n")

android {
    namespace = "ai.mordecai.shell"
    compileSdk = 35

    defaultConfig {
        applicationId = "ai.mordecai.shell"
        minSdk = 29
        targetSdk = 35
        versionCode = androidVersionCode
        versionName = androidVersionName

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        buildConfigField("String", "GITHUB_RELEASE_REPOSITORY", "\"${escapedBuildConfigString(githubReleaseRepository)}\"")
        buildConfigField("String", "RELEASE_MANIFEST_ASSET", "\"${escapedBuildConfigString(releaseManifestAsset)}\"")
        buildConfigField("String", "RELEASE_SIGNATURE_ASSET", "\"${escapedBuildConfigString(releaseSignatureAsset)}\"")
        buildConfigField("String", "RELEASE_ED25519_PUBLIC_KEY_BASE64", "\"${escapedBuildConfigString(releasePublicKeyBase64)}\"")

        vectorDrawables {
            useSupportLibrary = true
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        viewBinding = true
        buildConfig = true
        compose = true
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-service:2.8.7")
    implementation("androidx.browser:browser:1.8.0")
    implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")

    implementation(platform("androidx.compose:compose-bom:2024.10.01"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.navigation:navigation-compose:2.8.3")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")
    androidTestImplementation(platform("androidx.compose:compose-bom:2024.10.01"))
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.6.1")
    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}