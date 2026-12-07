package com.paaladin.hearassist

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper

/** Owns the native audio lifecycle and retries after transient route/stream failures. */
class AudioForegroundService : Service() {

    private val handler = Handler(Looper.getMainLooper())
    private var foregroundStarted = false
    private var audioRequested = false
    private var retryDelayMs = INITIAL_RETRY_MS

    private val reconnectTask = object : Runnable {
        override fun run() {
            if (!audioRequested) return

            if (AudioEngine.isRunning()) {
                retryDelayMs = INITIAL_RETRY_MS
            } else {
                updateNotification("Audio route interrupted — reconnecting…")
                val result = startNativeEngine()
                if (result == 0) {
                    retryDelayMs = INITIAL_RETRY_MS
                    updateNotification("Microphone amplification is active")
                } else {
                    updateNotification("Audio unavailable — retrying")
                    retryDelayMs = (retryDelayMs * 2).coerceAtMost(MAX_RETRY_MS)
                }
            }

            val nextDelay = if (AudioEngine.isRunning()) ACTIVE_CHECK_MS else retryDelayMs
            handler.postDelayed(this, nextDelay)
        }
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            audioRequested = false
            handler.removeCallbacks(reconnectTask)
            AudioEngine.stop()
            leaveForeground()
            stopSelf(startId)
            return START_NOT_STICKY
        }

        audioRequested = true
        if (!foregroundStarted) {
            startForegroundCompat(buildNotification("Starting audio engine…"))
            foregroundStarted = true
        }

        if (!AudioEngine.isRunning()) {
            val result = startNativeEngine()
            if (result == 0) {
                retryDelayMs = INITIAL_RETRY_MS
                updateNotification("Microphone amplification is active")
            } else {
                updateNotification("Audio unavailable — retrying")
                retryDelayMs = INITIAL_RETRY_MS
            }
        }

        handler.removeCallbacks(reconnectTask)
        handler.postDelayed(reconnectTask, if (AudioEngine.isRunning()) ACTIVE_CHECK_MS else retryDelayMs)
        return START_NOT_STICKY
    }

    private fun startNativeEngine(): Int {
        val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        val sampleRate = audioManager
            .getProperty(AudioManager.PROPERTY_OUTPUT_SAMPLE_RATE)
            ?.toIntOrNull()
            ?.takeIf { it > 0 }
            ?: FALLBACK_SAMPLE_RATE
        val framesPerBuffer = audioManager
            .getProperty(AudioManager.PROPERTY_OUTPUT_FRAMES_PER_BUFFER)
            ?.toIntOrNull()
            ?.takeIf { it > 0 }
            ?: FALLBACK_FRAMES_PER_BUFFER
        return AudioEngine.start(sampleRate, framesPerBuffer)
    }

    override fun onDestroy() {
        audioRequested = false
        handler.removeCallbacks(reconnectTask)
        AudioEngine.stop()
        leaveForeground()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Hear Assist audio",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Ongoing microphone amplification"
                setShowBadge(false)
            }
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(message: String): Notification {
        val openAppPendingIntent = PendingIntent.getActivity(
            this,
            REQUEST_OPEN_APP,
            Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val stopIntent = Intent(this, AudioForegroundService::class.java).apply {
            action = ACTION_STOP
        }
        val stopPendingIntent = PendingIntent.getService(
            this,
            REQUEST_STOP,
            stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }

        return builder
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("Hear Assist 3.1")
            .setContentText(message)
            .setContentIntent(openAppPendingIntent)
            .setCategory(Notification.CATEGORY_SERVICE)
            .setVisibility(Notification.VISIBILITY_PRIVATE)
            .setOngoing(true)
            .addAction(
                Notification.Action.Builder(
                    android.R.drawable.ic_media_pause,
                    "Stop",
                    stopPendingIntent
                ).build()
            )
            .build()
    }

    private fun startForegroundCompat(notification: Notification) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun updateNotification(message: String) {
        getSystemService(NotificationManager::class.java)
            .notify(NOTIFICATION_ID, buildNotification(message))
    }

    private fun leaveForeground() {
        if (!foregroundStarted) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } else {
            @Suppress("DEPRECATION")
            stopForeground(true)
        }
        foregroundStarted = false
    }

    companion object {
        const val ACTION_STOP = "com.paaladin.hearassist.action.STOP_AUDIO"

        private const val CHANNEL_ID = "hear_assist_audio"
        private const val NOTIFICATION_ID = 3101
        private const val REQUEST_OPEN_APP = 3102
        private const val REQUEST_STOP = 3103
        private const val FALLBACK_SAMPLE_RATE = 48000
        private const val FALLBACK_FRAMES_PER_BUFFER = 192
        private const val ACTIVE_CHECK_MS = 1500L
        private const val INITIAL_RETRY_MS = 1000L
        private const val MAX_RETRY_MS = 15000L
    }
}
