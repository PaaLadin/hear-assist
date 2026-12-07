package com.paaladin.hearassist

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.ViewGroup
import android.graphics.Typeface
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import java.util.Locale

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var gainLabel: TextView
    private lateinit var gain: SeekBar

    private val requestCode = 501
    private val handler = Handler(Looper.getMainLooper())
    private val statusUpdater = object : Runnable {
        override fun run() {
            if (::status.isInitialized) status.text = AudioEngine.getStatus()
            handler.postDelayed(this, STATUS_REFRESH_MS)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
    }

    override fun onResume() {
        super.onResume()
        handler.removeCallbacks(statusUpdater)
        handler.post(statusUpdater)
    }

    override fun onPause() {
        handler.removeCallbacks(statusUpdater)
        super.onPause()
    }

    private fun buildUi() {
        val pad = (resources.displayMetrics.density * 22).toInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            gravity = Gravity.CENTER_HORIZONTAL
        }

        val title = TextView(this).apply {
            text = "Hear Assist 3.1"
            textSize = 26f
            typeface = Typeface.DEFAULT_BOLD
        }

        status = TextView(this).apply {
            text = "Stopped"
            textSize = 14f
            setPadding(0, pad, 0, pad)
        }

        val start = Button(this).apply {
            text = "START"
            setOnClickListener { requestMicAndStart() }
        }
        val stop = Button(this).apply {
            text = "STOP"
            setOnClickListener { stopEngine() }
        }

        gainLabel = TextView(this).apply {
            textSize = 16f
            text = "Gain: 1.0×"
        }
        gain = SeekBar(this).apply {
            max = 400 // 0.5× through 4.5×, in 0.01× increments.
            progress = 50 // 0.5 + 0.50 = 1.00×; start conservatively for hearing safety.
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(sb: SeekBar?, value: Int, fromUser: Boolean) {
                    val multiplier = 0.5f + value / 100f
                    AudioEngine.setGain(multiplier)
                    gainLabel.text = "Gain: ${String.format(Locale.US, "%.1f", multiplier)}×"
                }

                override fun onStartTrackingTouch(sb: SeekBar?) = Unit
                override fun onStopTrackingTouch(sb: SeekBar?) = Unit
            })
        }

        val note = TextView(this).apply {
            text = "Connect headphones before START. Begin at low volume. The app uses Android’s default microphone route. Bluetooth headphones can add codec and device buffering; a wired or USB audio path is usually faster."
            textSize = 13f
            setPadding(0, pad, 0, 0)
        }

        listOf(title, status, start, stop, gainLabel, gain, note).forEach { view ->
            layout.addView(
                view,
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }
        setContentView(layout)
    }

    private fun requestMicAndStart() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            val permissions = mutableListOf(Manifest.permission.RECORD_AUDIO)
            if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                // Notification permission is optional for audio itself, but allows
                // the foreground-service notification to appear in the drawer.
                permissions += Manifest.permission.POST_NOTIFICATIONS
            }
            requestPermissions(permissions.toTypedArray(), requestCode)
        } else {
            startEngineService()
        }
    }

    private fun startEngineService() {
        val intent = Intent(this, AudioForegroundService::class.java)
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
            status.text = "Starting…"
        } catch (security: SecurityException) {
            status.text = "Android blocked microphone service: ${security.message ?: "permission required"}"
        }
    }

    private fun stopEngine() {
        // The Service is the single owner of native stream lifecycle. Avoid racing
        // a direct JNI stop from the Activity against Service callbacks.
        stopService(Intent(this, AudioForegroundService::class.java))
        status.text = "Stopped"
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != this.requestCode) return

        val micIndex = permissions.indexOf(Manifest.permission.RECORD_AUDIO)
        val micGranted = micIndex >= 0 && grantResults.getOrNull(micIndex) == PackageManager.PERMISSION_GRANTED
        if (micGranted) {
            startEngineService()
        } else {
            status.text = "Microphone permission is required."
        }
    }

    override fun onDestroy() {
        handler.removeCallbacks(statusUpdater)
        // The foreground service owns the audio lifecycle and deliberately
        // survives Activity recreation/backgrounding. Do not stop it here.
        super.onDestroy()
    }

    companion object {
        private const val STATUS_REFRESH_MS = 750L
    }
}
