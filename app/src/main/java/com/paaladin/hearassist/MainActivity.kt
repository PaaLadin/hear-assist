package com.paaladin.hearassist

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import android.view.Gravity
import android.view.ViewGroup
import android.graphics.Typeface

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var gainLabel: TextView
    private var running = false
    private val requestCode = 501

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
        refreshStatus()
    }

    private fun buildUi() {
        val pad = (resources.displayMetrics.density * 22).toInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            gravity = Gravity.CENTER_HORIZONTAL
        }
        val title = TextView(this).apply {
            text = "Hear Assist 3.0"
            textSize = 26f
            typeface = Typeface.DEFAULT_BOLD
        }
        status = TextView(this).apply {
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
        gainLabel = TextView(this).apply { textSize = 16f; text = "Gain: 1.5×" }
        val gain = SeekBar(this).apply {
            max = 400
            progress = 50
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(sb: SeekBar?, value: Int, fromUser: Boolean) {
                    val g = 0.5f + value / 100f
                    AudioEngine.setGain(g)
                    gainLabel.text = "Gain: %.1f×".format(g)
                }
                override fun onStartTrackingTouch(sb: SeekBar?) {}
                override fun onStopTrackingTouch(sb: SeekBar?) {}
            })
        }
        val note = TextView(this).apply {
            text = "Connect headphones before START. Begin at low volume. Bluetooth may add substantial latency; wired/USB audio is recommended for latency testing."
            textSize = 13f
            setPadding(0, pad, 0, 0)
        }
        listOf(title, status, start, stop, gainLabel, gain, note).forEach {
            layout.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        }
        setContentView(layout)
    }

    private fun requestMicAndStart() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), requestCode)
        } else startEngine()
    }

    private fun startEngine() {
        val result = AudioEngine.start()
        running = result == 0
        refreshStatus(if (running) "Audio engine running" else "Could not start audio (code $result)")
    }

    private fun stopEngine() {
        AudioEngine.stop()
        running = false
        refreshStatus("Stopped")
    }

    private fun refreshStatus(prefix: String? = null) {
        status.text = prefix ?: AudioEngine.getStatus()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == this.requestCode && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) startEngine()
        else refreshStatus("Microphone permission is required.")
    }

    override fun onDestroy() {
        AudioEngine.stop()
        super.onDestroy()
    }
}
