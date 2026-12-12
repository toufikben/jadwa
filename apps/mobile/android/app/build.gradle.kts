plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// توقيع الإصدار من أسرار CI عند توفرها (JADWA_KEYSTORE_PATH + كلمات المرور)،
// وإلا التوقيع التجريبي كما كان (تطوير محلي وCI بلا أسرار يبقى أخضر).
// انظر docs/store/DATA-SAFETY-AND-UPLOAD.md لخطوات إنشاء المفتاح.
val jadwaKeystorePath = System.getenv("JADWA_KEYSTORE_PATH")
val jadwaHasSigning = !jadwaKeystorePath.isNullOrEmpty()

android {
    namespace = "dz.jadwa.jadwa"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "dz.jadwa.jadwa"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (jadwaHasSigning) {
            create("release") {
                storeFile = file(jadwaKeystorePath!!)
                storePassword = System.getenv("JADWA_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("JADWA_KEY_ALIAS")
                keyPassword = System.getenv("JADWA_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName(
                if (jadwaHasSigning) "release" else "debug")
            // بدون رموز تصحيح أصلية في الحزمة: كانت تستهلك ~29MB من أصل 56MB
            // (BUNDLE-METADATA/debugsymbols لكل المعماريات) فتجاوزت حد رفع
            // الأدوات (50MB). تتبع أعطال Dart لا يتأثر؛ الرموز الأصلية اختيارية
            // للتحليل لاحقاً ويمكن رفعها منفصلة عند الحاجة.
            ndk {
                debugSymbolLevel = "NONE"
            }
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
