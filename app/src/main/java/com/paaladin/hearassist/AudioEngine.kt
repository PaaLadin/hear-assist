package com.paaladin.hearassist

internal object AudioEngine {
    init { System.loadLibrary("hearassist") }

    external fun start(): Int
    external fun stop()
    external fun setGain(gain: Float)
    external fun getStatus(): String
}
