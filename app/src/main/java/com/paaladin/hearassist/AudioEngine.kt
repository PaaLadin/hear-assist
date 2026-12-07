package com.paaladin.hearassist

/** Thin JNI boundary. The engine itself lives in the foreground service. */
internal object AudioEngine {
    init {
        System.loadLibrary("hearassist")
    }

    external fun start(outputSampleRate: Int, outputFramesPerBuffer: Int): Int
    external fun stop()
    external fun setGain(gain: Float)
    external fun isRunning(): Boolean
    external fun getStatus(): String
}
