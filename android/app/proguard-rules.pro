# RD-10: Aturan R8 untuk rilis Portal BR v1.4.31.
# Tujuan: APK menyusut & obfuscated tanpa mematahkan SDK yang memakai
# refleksi/internal (Appwrite, TFLite, ML Kit, OkHttp, Firebase, WorkManager).

# --- TensorFlow Lite: keluaran model & native binding ---
-keep class org.tensorflow.lite.** { *; }
-keep class tflite_runtime.** { *; }
-dontwarn org.tensorflow.lite.**

# --- ML Kit / Play Services: pemindaian fitur dibungkus proto ---
-keep class com.google.mlkit.** { *; }
-keep class com.google.android.gms.internal.mlkit_** { *; }
-dontwarn com.google.mlkit.**

# --- Appwrite Android SDK: refleksi field 'http' + serializer ---
-keep class io.appwrite.** { *; }
-dontwarn io.appwrite.**

# --- OkHttp / Okio ---
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn javax.annotation.**

# --- Firebase Messaging ---
-keep class com.google.firebase.** { *; }
-dontwarn com.google.firebase.**

# --- WorkManager: pekerja reflektif (nama class diserialisasi) ---
-keep class com.portalbr.TokenRegisterWorker { *; }

# --- Kotlin coroutines ---
-dontwarn kotlinx.coroutines.**

# --- ZXing ---
-dontwarn com.google.zxing.**

# --- Coil ---
-dontwarn coil.**

# --- Google credentials / googleid ---
-dontwarn com.google.android.libraries.identity.googleid.**
-dontwarn androidx.credentials.**

# Jaga atribut exception & inner class agar stacktrace tetap terbaca saat crash.
-keepattributes Exceptions,InnerClasses,Signature,LineNumberTable,SourceFile,EnclosingMethod

# Kotlin metadata (dibutuhkan library yang membaca refleksi Kotlin)
-keep class kotlin.Metadata { *; }
