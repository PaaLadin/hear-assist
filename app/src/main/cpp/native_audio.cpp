#include <jni.h>
#include <oboe/Oboe.h>
#include <android/log.h>
#include <atomic>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#define TAG "HearAssist"
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, TAG, __VA_ARGS__)

namespace {

// Single-producer (input callback), single-consumer (output callback) ring buffer.
// Capacity is a power of two. It is intentionally bounded; no unbounded latency queue.
class AudioRing {
public:
    static constexpr uint32_t kCapacity = 1024;
    AudioRing() : data_(kCapacity, 0.0f) {}

    void reset() {
        write_.store(0, std::memory_order_relaxed);
        read_.store(0, std::memory_order_relaxed);
    }

    void push(float value) {
        const uint32_t w = write_.load(std::memory_order_relaxed);
        const uint32_t r = read_.load(std::memory_order_acquire);
        if (w - r >= kCapacity) {
            // Drop the newest sample. Only the consumer advances read_, preserving SPSC ownership.
            return;
        }
        data_[w & (kCapacity - 1)] = value;
        write_.store(w + 1, std::memory_order_release);
    }

    float pop() {
        const uint32_t r = read_.load(std::memory_order_relaxed);
        const uint32_t w = write_.load(std::memory_order_acquire);
        if (r == w) return 0.0f;
        const float value = data_[r & (kCapacity - 1)];
        read_.store(r + 1, std::memory_order_release);
        return value;
    }

private:
    std::vector<float> data_;
    alignas(64) std::atomic<uint32_t> write_{0};
    alignas(64) std::atomic<uint32_t> read_{0};
};

class Engine final : public oboe::AudioStreamDataCallback,
                     public oboe::AudioStreamErrorCallback {
public:
    oboe::Result start() {
        stop();
        ring_.reset();
        inputHpX_ = inputHpY_ = 0.0f;

        oboe::AudioStreamBuilder inBuilder;
        inBuilder.setDirection(oboe::Direction::Input)
            ->setPerformanceMode(oboe::PerformanceMode::LowLatency)
            ->setSharingMode(oboe::SharingMode::Shared)
            ->setFormat(oboe::AudioFormat::I16)
            ->setChannelCount(oboe::ChannelCount::Mono)
            ->setDataCallback(this)
            ->setErrorCallback(this);

        auto result = inBuilder.openStream(input_);
        if (result != oboe::Result::OK) {
            LOGE("Input open failed: %s", oboe::convertToText(result));
            return result;
        }

        const int32_t rate = input_->getSampleRate();
        oboe::AudioStreamBuilder outBuilder;
        outBuilder.setDirection(oboe::Direction::Output)
            ->setPerformanceMode(oboe::PerformanceMode::LowLatency)
            ->setSharingMode(oboe::SharingMode::Shared)
            ->setFormat(oboe::AudioFormat::I16)
            ->setChannelCount(oboe::ChannelCount::Stereo)
            ->setSampleRate(rate)
            ->setDataCallback(this)
            ->setErrorCallback(this);

        result = outBuilder.openStream(output_);
        if (result != oboe::Result::OK) {
            LOGE("Output open failed: %s", oboe::convertToText(result));
            input_->close();
            input_.reset();
            return result;
        }

        // Start output first; it emits silence until input arrives.
        result = output_->requestStart();
        if (result != oboe::Result::OK) { closeStreams(); return result; }
        result = input_->requestStart();
        if (result != oboe::Result::OK) { closeStreams(); return result; }
        running_.store(true, std::memory_order_release);
        return oboe::Result::OK;
    }

    void stop() {
        running_.store(false, std::memory_order_release);
        closeStreams();
        ring_.reset();
    }

    void setGain(float gain) {
        gain_.store(std::clamp(gain, 0.1f, 4.0f), std::memory_order_relaxed);
    }

    oboe::DataCallbackResult onAudioReady(oboe::AudioStream* stream,
                                           void* audioData,
                                           int32_t numFrames) override {
        if (stream->getDirection() == oboe::Direction::Input) {
            const auto* in = static_cast<const int16_t*>(audioData);
            // 1-pole DC/high-pass blocker, cutoff approx. 70 Hz.
            const float rate = static_cast<float>(stream->getSampleRate());
            const float rc = 1.0f / (2.0f * 3.14159265f * 70.0f);
            const float dt = 1.0f / rate;
            const float alpha = rc / (rc + dt);
            for (int32_t i = 0; i < numFrames; ++i) {
                const float x = static_cast<float>(in[i]) / 32768.0f;
                const float y = alpha * (inputHpY_ + x - inputHpX_);
                inputHpX_ = x;
                inputHpY_ = y;
                ring_.push(y);
            }
        } else {
            auto* out = static_cast<int16_t*>(audioData);
            const int32_t channels = stream->getChannelCount();
            const float gain = gain_.load(std::memory_order_relaxed);
            for (int32_t i = 0; i < numFrames; ++i) {
                float s = ring_.pop() * gain;
                // Soft safety limiter; conservative ceiling to reduce clipping.
                s = std::tanh(s * 0.9f) / std::tanh(0.9f);
                const int16_t sample = static_cast<int16_t>(
                    std::lrint(std::clamp(s, -1.0f, 1.0f) * 32767.0f));
                for (int32_t ch = 0; ch < channels; ++ch) out[i * channels + ch] = sample;
            }
        }
        return oboe::DataCallbackResult::Continue;
    }

    void onErrorAfterClose(oboe::AudioStream*, oboe::Result error) override {
        running_.store(false, std::memory_order_release);
        LOGE("Audio stream error after close: %s", oboe::convertToText(error));
    }

private:
    void closeStreams() {
        if (input_) {
            input_->requestStop();
            input_->close();
            input_.reset();
        }
        if (output_) {
            output_->requestStop();
            output_->close();
            output_.reset();
        }
    }

    std::shared_ptr<oboe::AudioStream> input_;
    std::shared_ptr<oboe::AudioStream> output_;
    AudioRing ring_;
    std::atomic<float> gain_{1.5f};
    std::atomic<bool> running_{false};
    float inputHpX_ = 0.0f;
    float inputHpY_ = 0.0f;
};

Engine gEngine;

} // namespace

extern "C" JNIEXPORT jint JNICALL
Java_com_paaladin_hearassist_AudioEngine_start(JNIEnv*, jobject) {
    const auto result = gEngine.start();
    return result == oboe::Result::OK ? 0 : static_cast<jint>(result);
}

extern "C" JNIEXPORT void JNICALL
Java_com_paaladin_hearassist_AudioEngine_stop(JNIEnv*, jobject) {
    gEngine.stop();
}

extern "C" JNIEXPORT void JNICALL
Java_com_paaladin_hearassist_AudioEngine_setGain(JNIEnv*, jobject, jfloat gain) {
    gEngine.setGain(gain);
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_paaladin_hearassist_AudioEngine_getStatus(JNIEnv* env, jobject) {
    return env->NewStringUTF("Hear Assist 3.0 — native Oboe engine. Press START to begin.");
}
