package com.portalbr

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Firebase hanya dipakai untuk mengirim pemberitahuan; data resmi tetap berasal dari Appwrite. */
object PushMessaging {
    private const val CHANNEL_ID = "belgindo_updates"
    private const val WORK_NAME = "fcm_token_register"
    private val CHANNELS = listOf(
        "belgindo_updates" to "Informasi perusahaan",
        "belgindo_hr" to "Persetujuan dan pengajuan HR",
        "belgindo_security" to "Keamanan akun dan perangkat"
    )

    fun initialize(context: Context): Boolean {
        if (FirebaseApp.getApps(context).isNotEmpty()) return true
        val apiKey = BuildConfig.FCM_API_KEY
        val appId = BuildConfig.FCM_APP_ID
        val projectId = BuildConfig.FCM_PROJECT_ID
        val senderId = BuildConfig.FCM_SENDER_ID
        if (apiKey.isBlank() || appId.isBlank() || projectId.isBlank() || senderId.isBlank()) return false
        return runCatching {
            val options = FirebaseOptions.Builder().setApiKey(apiKey).setApplicationId(appId)
                .setProjectId(projectId).setGcmSenderId(senderId).build()
            FirebaseApp.initializeApp(context.applicationContext, options)
            true
        }.getOrDefault(false)
    }

    fun sync(context: Context) {
        if (!initialize(context)) return // konfigurasi Firebase lokal belum disediakan
        runCatching {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { token ->
                if (token.isNullOrBlank()) return@addOnSuccessListener
                val prefs = context.getSharedPreferences("belgindo_push", Context.MODE_PRIVATE)
                if (prefs.getString("registered_token", null) == token) return@addOnSuccessListener
                registerToken(context.applicationContext, token)
            }
        }
    }

    /** RD-12: pendaftaran token FCM TIDAK lagi fire-and-forget. Pekerjaan dijalankan
     * WorkManager dengan antrean ulang (backoff eksponensial) sehingga kegagalan
     * jaringan saat pendaftaran tidak membuat perangkat kehilangan push. */
    fun registerToken(context: Context, token: String) {
        val request = OneTimeWorkRequestBuilder<TokenRegisterWorker>()
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .setInputData(workDataOf(TokenRegisterWorker.KEY_TOKEN to token))
            .build()
        WorkManager.getInstance(context.applicationContext).enqueueUniqueWork(
            WORK_NAME, ExistingWorkPolicy.REPLACE, request)
    }

    suspend fun unregister(context: Context) {
        val prefs = context.getSharedPreferences("belgindo_push", Context.MODE_PRIVATE)
        if (prefs.getString("registered_token", null).isNullOrBlank()) return
        Repo.unregisterFcmToken(context.applicationContext)
    }

    fun show(context: Context, title: String, body: String, category: String = "umum") {
        if (title.isBlank() && body.isBlank()) return
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val normalized = category.lowercase()
        val channelId = when {
            normalized.contains("keamanan") || normalized.contains("security") || normalized.contains("perangkat") -> "belgindo_security"
            normalized.contains("izin") || normalized.contains("cuti") || normalized.contains("pengajuan") || normalized.contains("persetujuan") || normalized.contains("hr") -> "belgindo_hr"
            else -> CHANNEL_ID
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            CHANNELS.forEach { (id, name) -> manager.createNotificationChannel(NotificationChannel(id, name, NotificationManager.IMPORTANCE_DEFAULT)) }
        }
        val intent = Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        val pending = PendingIntent.getActivity(context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val notification = NotificationCompat.Builder(context, channelId)
            .setSmallIcon(R.drawable.ic_stat_bell).setContentTitle(title.ifBlank { "Portal BR" })
            .setContentText(body).setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(pending).setAutoCancel(true).setPriority(NotificationCompat.PRIORITY_DEFAULT).build()
        runCatching { NotificationManagerCompat.from(context).notify((System.currentTimeMillis() % Int.MAX_VALUE).toInt(), notification) }
    }
}

/** Pekerjaan pendaftaran token: mencoba mendaftar ke server; bila gagal, WorkManager
 * mengulang otomatis sampai berhasil (maksimal sesuai kebijakan backoff). */
class TokenRegisterWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val token = inputData.getString(KEY_TOKEN)
        if (token.isNullOrBlank()) return@withContext Result.failure()
        Api.init(applicationContext)
        try {
            Repo.loadUser()
            Repo.registerFcmToken(applicationContext, token)
            Result.success()
        } catch (e: Exception) {
            if (runAttemptCount >= 5) Result.failure() else Result.retry()
        }
    }

    companion object { const val KEY_TOKEN = "token" }
}

class PushMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        super.onNewToken(token)
        PushMessaging.initialize(applicationContext)
        PushMessaging.registerToken(applicationContext, token)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val title = message.notification?.title ?: message.data["title"].orEmpty()
        val body = message.notification?.body ?: message.data["body"].orEmpty()
        val category = message.data["kategori"] ?: message.data["category"] ?: "umum"
        PushMessaging.show(applicationContext, title, body, category)
    }
}
