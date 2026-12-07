#include <jni.h>
#include <oboe/Oboe.h>
#include <oboe/LatencyTuner.h>
#include <android/log.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>

#define TAG "HearAssist"
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, TAG, __VA_ARGS__)

namespace {

// A bounded single-producer/single-consumer queue.
// Input callback owns write_; output callback owns read_.
// The output side may skip old queued frames to keep freshness ahead of completeness.
class AudioRing final {
public:
    static constexpr uint32_t kCapacity = 4096;
    static constexpr uint32_t kMask = kCapacity - 1;
    static_assert((kCapacity & kMask) == 0, "AudioRing capacity must be a power of two");

    void reset() noexcept {
        write_.store(0, std::memory_order_relaxed);
        read_.store(0, std::memory_order_relaxed);
    }

    void pushInterleavedI16(const int16_t* source,
                            int32_t frameCount,
                            int32_t channels,
                            float hpAlpha,
                            float& previousInput,
                            float& previousOutput) noexcept {
        if (source == nullptr || frameCount <= 0 || channels <= 0) return;

        const uint32_t write = write_.load(std::memory_order_relaxed);
        const uint32_t read = read_.load(std::memory_order_acquire);
        const uint32_t queued = write - read;
        const uint32_t freeFrames = queued >= kCapacity ? 0 : kCapacity - queued;
        const uint32_t framesToStore = std::min(
            static_cast<uint32_t>(frameCount), freeFrames);

        // This remains a conventional SPSC ring: the producer never overwrites a
        // slot that the consumer may still be reading. If the queue is full, new
        // frames are dropped; the consumer detects the oversized backlog and
        // discards it in one operation before resuming with newly captured audio.
        for (int32_t i = 0; i < frameCount; ++i) {
            int32_t mixed = 0;
            const int32_t base = i * channels;
            for (int32_t channel = 0; channel < channels; ++channel) {
                mixed += static_cast<int32_t>(source[base + channel]);
            }
            const float input = static_cast<float>(mixed)
                * (1.0f / (32768.0f * static_cast<float>(channels)));
            const float filtered = hpAlpha * (previousOutput + input - previousInput);
            previousInput = input;
            previousOutput = filtered;

            if (static_cast<uint32_t>(i) < framesToStore) {
                data_[(write + static_cast<uint32_t>(i)) & kMask] = filtered;
            }
        }

        if (framesToStore > 0) {
            write_.store(write + framesToStore, std::memory_order_release);
        }
    }

    uint32_t readIndex() const noexcept {
        return read_.load(std::memory_order_relaxed);
    }

    uint32_t writeSnapshot() const noexcept {
        return write_.load(std::memory_order_acquire);
    }

    float sampleAt(uint32_t absoluteIndex) const noexcept {
        return data_[absoluteIndex & kMask];
    }

    void commitRead(uint32_t newReadIndex) noexcept {
        read_.store(newReadIndex, std::memory_order_release);
    }

private:
    // Fixed storage: no allocation can occur on either real-time callback.
    std::array<float, kCapacity> data_{};
    alignas(64) std::atomic<uint32_t> write_{0};
    alignas(64) std::atomic<uint32_t> read_{0};
};

float fastSoftLimit(float value) noexcept {
    const float magnitude = std::fabs(value);
    if (magnitude <= 0.85f) return value;

    // Low-cost smooth knee. Unlike tanh(), this avoids an expensive transcendental
    // operation for every sample while protecting the output from hard clipping.
    const float t = std::min((magnitude - 0.85f) * (1.0f / 0.65f), 1.0f);
    const float smooth = t * t * (3.0f - 2.0f * t);
    const float limited = 0.85f + 0.15f * smooth;
    return std::copysign(limited, value);
}

oboe::Result openWithSharingFallback(
    oboe::AudioStreamBuilder& builder,
    std::shared_ptr<oboe::AudioStream>& stream) {
    builder.setSharingMode(oboe::SharingMode::Exclusive);
    oboe::Result result = builder.openStream(stream);
    if (result == oboe::Result::OK) return result;

    stream.reset();
    builder.setSharingMode(oboe::SharingMode::Shared);
    return builder.openStream(stream);
}

class Engine final : public oboe::AudioStreamDataCallback,
                     public oboe::AudioStreamErrorCallback {
public:
    oboe::Result start(int32_t outputSampleRateHint, int32_t framesPerBufferHint) {
        if (running_.load(std::memory_order_acquire)) return oboe::Result::OK;

        stop();
        lastError_.store(static_cast<int32_t>(oboe::Result::OK), std::memory_order_release);
        ring_.reset();
        haveCurrent_ = false;
        haveNext_ = false;
        resamplePhase_ = 0.0f;
        adaptiveSampleRateRatio_ = 1.0f;
        previousInput_ = 0.0f;
        previousOutput_ = 0.0f;

        const int32_t requestedRate = outputSampleRateHint > 0
            ? outputSampleRateHint
            : 48000;

        // Open the output first at Android's native output rate. The input is then
        // requested at the actual output rate, avoiding unnecessary conversion on
        // the latency-sensitive playback side.
        oboe::AudioStreamBuilder outputBuilder;
        outputBuilder.setDirection(oboe::Direction::Output)
            ->setPerformanceMode(oboe::PerformanceMode::LowLatency)
            ->setFormat(oboe::AudioFormat::I16)
            ->setChannelCount(oboe::ChannelCount::Stereo)
            // Permit Oboe to choose a native channel configuration if that is
            // required to obtain the device's low-latency path.
            ->setChannelConversionAllowed(true)
            ->setSampleRate(requestedRate)
            ->setUsage(oboe::Usage::Game)
            ->setContentType(oboe::ContentType::Speech)
            ->setSampleRateConversionQuality(oboe::SampleRateConversionQuality::Fastest)
            ->setPackageName("com.paaladin.hearassist")
            ->setDataCallback(this)
            ->setErrorCallback(this);

        oboe::Result result = openWithSharingFallback(outputBuilder, output_);
        if (result != oboe::Result::OK) {
            return failStart(result, "output stream open failed");
        }
        outputExclusive_.store(
            output_->getSharingMode() == oboe::SharingMode::Exclusive,
            std::memory_order_release);

        const int32_t actualOutputRate = output_->getSampleRate();
        const int32_t inputRateRequest = actualOutputRate > 0
            ? actualOutputRate
            : requestedRate;

        oboe::AudioStreamBuilder inputBuilder;
        inputBuilder.setDirection(oboe::Direction::Input)
            ->setPerformanceMode(oboe::PerformanceMode::LowLatency)
            ->setFormat(oboe::AudioFormat::I16)
            ->setChannelCount(oboe::ChannelCount::Mono)
            // Some HALs expose their fastest capture path with a different
            // native channel count; Oboe can convert to the requested mono data.
            ->setChannelConversionAllowed(true)
            ->setSampleRate(inputRateRequest)
            ->setSampleRateConversionQuality(oboe::SampleRateConversionQuality::Fastest)
            ->setPackageName("com.paaladin.hearassist")
            ->setDataCallback(this)
            ->setErrorCallback(this);

        // VoicePerformance is specifically intended for real-time capture that is
        // processed and played back. Fall back for older/quirky Android audio HALs.
        inputBuilder.setInputPreset(oboe::InputPreset::VoicePerformance);
        result = openWithSharingFallback(inputBuilder, input_);

        // VoiceRecognition is the low-latency default preset on many Android
        // devices; use it before falling back to a generic/unprocessed source.
        if (result != oboe::Result::OK) {
            inputBuilder.setInputPreset(oboe::InputPreset::VoiceRecognition);
            result = openWithSharingFallback(inputBuilder, input_);
        }
        if (result != oboe::Result::OK) {
            inputBuilder.setInputPreset(oboe::InputPreset::Unprocessed);
            result = openWithSharingFallback(inputBuilder, input_);
        }
        if (result != oboe::Result::OK) {
            inputBuilder.setInputPreset(oboe::InputPreset::Generic);
            result = openWithSharingFallback(inputBuilder, input_);
        }
        if (result != oboe::Result::OK) {
            return failStart(result, "input stream open failed");
        }

        inputExclusive_.store(
            input_->getSharingMode() == oboe::SharingMode::Exclusive,
            std::memory_order_release);

        const int32_t inputRate = input_->getSampleRate();
        const int32_t outputRate = output_->getSampleRate();
        if (inputRate <= 0 || outputRate <= 0) {
            return failStart(oboe::Result::ErrorInvalidRate, "invalid stream sample rate");
        }

        inputRate_.store(inputRate, std::memory_order_release);
        outputRate_.store(outputRate, std::memory_order_release);
        sampleRateRatio_ = static_cast<float>(inputRate) / static_cast<float>(outputRate);

        const int32_t inputBurst = input_->getFramesPerBurst() > 0
            ? input_->getFramesPerBurst()
            : std::max(framesPerBufferHint, 192);
        const int32_t outputBurst = output_->getFramesPerBurst() > 0
            ? output_->getFramesPerBurst()
            : std::max(framesPerBufferHint, 192);

        // Oboe recommends approximately two bursts for the output buffer.
        // Input capture is kept as lightly buffered as the platform permits.
        const int32_t outputBufferFrames = std::max(outputBurst * 2, outputBurst);
        (void) output_->setBufferSizeInFrames(outputBufferFrames);

        // On AAudio, let Oboe find the smallest stable app-side output buffer.
        // It starts at one burst and may grow by one burst after an underrun,
        // capped at the two-burst baseline. OpenSL ES has no LatencyTuner support.
        if (output_->getAudioApi() == oboe::AudioApi::AAudio) {
            const int32_t capacity = output_->getBufferCapacityInFrames();
            const int32_t maximumTunedBuffer = capacity > 0
                ? std::min(outputBufferFrames, capacity)
                : outputBufferFrames;
            const int32_t minimumTunedBuffer = std::min(outputBurst, maximumTunedBuffer);
            latencyTuner_ = std::make_unique<oboe::LatencyTuner>(
                *output_, maximumTunedBuffer);
            latencyTuner_->setMinimumBufferSize(minimumTunedBuffer);
            latencyTuner_->setBufferSizeIncrement(outputBurst);
            latencyTuner_->requestReset();
        }

        const int32_t outputBurstInInputFrames = static_cast<int32_t>(
            std::ceil(static_cast<float>(outputBurst) * sampleRateRatio_));
        const int32_t suggestedTarget = std::max(inputBurst, outputBurstInInputFrames);
        targetQueueFrames_ = static_cast<uint32_t>(std::clamp(
            suggestedTarget, 32, static_cast<int32_t>(AudioRing::kCapacity / 4)));
        highWaterFrames_ = std::min<uint32_t>(
            targetQueueFrames_ * 2, AudioRing::kCapacity - 1);

        adaptiveSampleRateRatio_ = sampleRateRatio_;

        const float cutoffHz = 70.0f;
        const float rc = 1.0f / (2.0f * 3.14159265358979323846f * cutoffHz);
        const float dt = 1.0f / static_cast<float>(inputRate);
        highPassAlpha_ = rc / (rc + dt);

        // Mark the engine active before starting callbacks so an immediate stream
        // error cannot be overwritten by a late `running = true` store.
        running_.store(true, std::memory_order_release);

        // Output first keeps the playback path ready; the first callback emits
        // silence until microphone samples are available.
        result = output_->requestStart();
        if (result != oboe::Result::OK) {
            return failStart(result, "output stream start failed");
        }

        result = input_->requestStart();
        if (result != oboe::Result::OK) {
            return failStart(result, "input stream start failed");
        }

        return oboe::Result::OK;
    }

    void stop() {
        running_.store(false, std::memory_order_release);
        closeStreams();
        ring_.reset();
        haveCurrent_ = false;
        haveNext_ = false;
        resamplePhase_ = 0.0f;
    }

    void setGain(float gain) noexcept {
        gain_.store(std::clamp(gain, 0.5f, 4.5f), std::memory_order_relaxed);
    }

    bool isRunning() const noexcept {
        return running_.load(std::memory_order_acquire);
    }

    std::string getStatus() const {
        if (running_.load(std::memory_order_acquire)) {
            const int32_t inputRate = inputRate_.load(std::memory_order_acquire);
            const int32_t outputRate = outputRate_.load(std::memory_order_acquire);
            const bool inExclusive = inputExclusive_.load(std::memory_order_acquire);
            const bool outExclusive = outputExclusive_.load(std::memory_order_acquire);
            return "Running — " + std::to_string(outputRate) + " Hz output; input "
                + std::to_string(inputRate) + " Hz; output "
                + (outExclusive ? "EXCLUSIVE" : "SHARED") + "; input "
                + (inExclusive ? "EXCLUSIVE" : "SHARED");
        }

        const int32_t error = lastError_.load(std::memory_order_acquire);
        if (error != static_cast<int32_t>(oboe::Result::OK)) {
            return std::string("Stopped — ") + oboe::convertToText(
                static_cast<oboe::Result>(error));
        }
        return "Stopped";
    }

    oboe::DataCallbackResult onAudioReady(oboe::AudioStream* stream,
                                           void* audioData,
                                           int32_t numFrames) override {
        if (stream == nullptr || audioData == nullptr || numFrames <= 0) {
            return oboe::DataCallbackResult::Continue;
        }

        if (stream->getDirection() == oboe::Direction::Input) {
            const auto* input = static_cast<const int16_t*>(audioData);
            ring_.pushInterleavedI16(input, numFrames, stream->getChannelCount(),
                                     highPassAlpha_, previousInput_, previousOutput_);
        } else {
            auto* output = static_cast<int16_t*>(audioData);
            renderOutput(output, numFrames, stream->getChannelCount());
            if (latencyTuner_) {
                (void) latencyTuner_->tune();
            }
        }

        return oboe::DataCallbackResult::Continue;
    }

    void onErrorAfterClose(oboe::AudioStream*, oboe::Result error) override {
        lastError_.store(static_cast<int32_t>(error), std::memory_order_release);
        running_.store(false, std::memory_order_release);
        LOGE("Audio stream closed after error: %s", oboe::convertToText(error));
    }

private:
    oboe::Result failStart(oboe::Result error, const char* message) {
        LOGE("%s: %s", message, oboe::convertToText(error));
        lastError_.store(static_cast<int32_t>(error), std::memory_order_release);
        running_.store(false, std::memory_order_release);
        closeStreams();
        return error;
    }

    void closeStreams() {
        if (output_) {
            (void) output_->requestStop();
            (void) output_->close();
        }
        // Closing the stream drains callbacks before the tuner is destroyed.
        latencyTuner_.reset();
        output_.reset();
        if (input_) {
            (void) input_->requestStop();
            (void) input_->close();
            input_.reset();
        }
    }

    void renderOutput(int16_t* output, int32_t frames, int32_t channels) noexcept {
        if (channels <= 0) return;

        uint32_t read = ring_.readIndex();
        const uint32_t write = ring_.writeSnapshot();
        uint32_t queued = write - read;

        // Never replay a backlog after a route stall. Drop the entire stale queue;
        // samples arriving after this snapshot remain queued for the next callback.
        // The one callback of silence is preferable to audibly delayed speech.
        if (queued > highWaterFrames_) {
            read = write;
            queued = 0;
            haveCurrent_ = false;
            haveNext_ = false;
            resamplePhase_ = 0.0f;
        }

        // The capture and playback clocks are separate. A tiny occupancy-based
        // correction prevents their ppm-level drift from slowly filling or
        // emptying the bridge queue. The correction is bounded to +/-0.3%.
        const float queueError = static_cast<float>(queued)
            - static_cast<float>(targetQueueFrames_);
        const float correction = std::clamp(queueError * 0.00001f, -0.003f, 0.003f);
        const float wantedRatio = sampleRateRatio_ * (1.0f + correction);
        adaptiveSampleRateRatio_ += (wantedRatio - adaptiveSampleRateRatio_) * 0.02f;
        const float ratio = std::clamp(
            adaptiveSampleRateRatio_,
            sampleRateRatio_ * 0.995f,
            sampleRateRatio_ * 1.005f);

        const float gain = gain_.load(std::memory_order_relaxed);
        for (int32_t frame = 0; frame < frames; ++frame) {
            // Advance the input cursor only when the next sample exists. During
            // a brief underrun, emit silence instead of replaying stale audio.
            while (resamplePhase_ >= 1.0f) {
                if (!haveNext_ && read < write) {
                    nextSample_ = ring_.sampleAt(read++);
                    haveNext_ = true;
                }
                if (!haveNext_) break;

                currentSample_ = nextSample_;
                haveCurrent_ = true;
                haveNext_ = false;
                resamplePhase_ -= 1.0f;
            }

            if (!haveCurrent_ && read < write) {
                currentSample_ = ring_.sampleAt(read++);
                haveCurrent_ = true;
            }
            if (!haveNext_ && read < write) {
                nextSample_ = ring_.sampleAt(read++);
                haveNext_ = true;
            }

            float sample = 0.0f;
            if (haveCurrent_ && haveNext_ && resamplePhase_ < 1.0f) {
                sample = currentSample_
                    + (nextSample_ - currentSample_) * resamplePhase_;
                resamplePhase_ += ratio;
            } else if (haveCurrent_ && !haveNext_ && resamplePhase_ <= 0.000001f) {
                // At the exact end of a snapshot, the final real sample needs no
                // look-ahead. Emit it once; do not repeat it during an underrun.
                sample = currentSample_;
                haveCurrent_ = false;
            }

            const float limited = fastSoftLimit(sample * gain);
            const float clipped = std::clamp(limited, -1.0f, 1.0f);
            const int16_t pcm = static_cast<int16_t>(clipped * 32767.0f);
            const int32_t base = frame * channels;
            for (int32_t channel = 0; channel < channels; ++channel) {
                output[base + channel] = pcm;
            }
        }

        // One atomic store per output callback rather than one atomic operation
        // for each sample. The producer remains the sole owner of write_.
        ring_.commitRead(read);
    }

    AudioRing ring_;
    std::shared_ptr<oboe::AudioStream> input_;
    std::shared_ptr<oboe::AudioStream> output_;
    std::unique_ptr<oboe::LatencyTuner> latencyTuner_;

    std::atomic<float> gain_{1.0f};
    std::atomic<bool> running_{false};
    std::atomic<int32_t> lastError_{static_cast<int32_t>(oboe::Result::OK)};
    std::atomic<int32_t> inputRate_{0};
    std::atomic<int32_t> outputRate_{0};
    std::atomic<bool> inputExclusive_{false};
    std::atomic<bool> outputExclusive_{false};

    // Input callback-owned filter state.
    float previousInput_ = 0.0f;
    float previousOutput_ = 0.0f;
    float highPassAlpha_ = 0.0f;

    // Output callback-owned asynchronous sample-rate-conversion state.
    float sampleRateRatio_ = 1.0f;
    float adaptiveSampleRateRatio_ = 1.0f;
    float resamplePhase_ = 0.0f;
    float currentSample_ = 0.0f;
    float nextSample_ = 0.0f;
    bool haveCurrent_ = false;
    bool haveNext_ = false;
    uint32_t targetQueueFrames_ = 192;
    uint32_t highWaterFrames_ = 384;
};

Engine gEngine;

} // namespace

extern "C" JNIEXPORT jint JNICALL
Java_com_paaladin_hearassist_AudioEngine_start(JNIEnv*, jobject,
                                                jint outputSampleRate,
                                                jint outputFramesPerBuffer) {
    return static_cast<jint>(gEngine.start(outputSampleRate, outputFramesPerBuffer));
}

extern "C" JNIEXPORT void JNICALL
Java_com_paaladin_hearassist_AudioEngine_stop(JNIEnv*, jobject) {
    gEngine.stop();
}

extern "C" JNIEXPORT void JNICALL
Java_com_paaladin_hearassist_AudioEngine_setGain(JNIEnv*, jobject, jfloat gain) {
    gEngine.setGain(gain);
}

extern "C" JNIEXPORT jboolean JNICALL
Java_com_paaladin_hearassist_AudioEngine_isRunning(JNIEnv*, jobject) {
    return gEngine.isRunning() ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT jstring JNICALL
Java_com_paaladin_hearassist_AudioEngine_getStatus(JNIEnv* env, jobject) {
    const std::string status = gEngine.getStatus();
    return env->NewStringUTF(status.c_str());
}
