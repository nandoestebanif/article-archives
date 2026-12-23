import org.jetbrains.kotlin.compose.compiler.gradle.ComposeFeatureFlag

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "pe.socis.estabilizador"
    compileSdk = 35

    defaultConfig {
        applicationId = "pe.socis.estabilizador"
        minSdk = 26
        targetSdk = 35
    }

    // dos apps con el mismo código de cámara y nivel (src/main):
    //   captura    → la ingeniera toma fotos para validar medidas con wincha (src/captura)
    //   evaluacion → la app final: datos, fotos guiadas, análisis, revisión y ficha (src/evaluacion)
    flavorDimensions += "app"
    productFlavors {
        create("captura") {
            dimension = "app"
            applicationId = "pe.socis.estabilizador"     // el mismo de v0.2/v0.3: se actualiza encima
            versionCode = 4
            versionName = "0.4-captura"
        }
        create("evaluacion") {
            dimension = "app"
            applicationId = "pe.socis.evaluacion"
            versionCode = 66
            versionName = "2.7"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true; buildConfig = true }
}

// La vivienda abierta es un objeto mutable que se guarda al momento: con "strong skipping" Compose no redibuja
// las pantallas que la reciben (mismo objeto = se salta). Se apaga para que cada cambio se vea.
composeCompiler {
    featureFlags = setOf(ComposeFeatureFlag.StrongSkipping.disabled())
}

dependencies {
    val camerax = "1.4.2"
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended-android:1.7.6")   // íconos (Casa, Cámara, Terreno, Techo…); ya está en la caché, compila sin internet
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.0")
    implementation("androidx.camera:camera-core:$camerax")
    implementation("androidx.camera:camera-camera2:$camerax")
    implementation("androidx.camera:camera-lifecycle:$camerax")
    implementation("androidx.camera:camera-view:$camerax")
    implementation("androidx.exifinterface:exifinterface:1.3.7")
    testImplementation("junit:junit:4.13.2")
}
