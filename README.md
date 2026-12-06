# Hear Assist v2.0 (Android)

**Free, open-source software speech amplifier and frequency-lowering assistant for people with hearing loss.**  
Designed and made in Belarus by **PaaLadin**.

## What It Does
Many types of hearing loss reduce sensitivity to high frequencies first — the exact range where consonants (`s, sh, f, t, k`) live and define speech clarity. Meanwhile, the inner ear often retains the ability to perceive vibrations via skull bones.

**Hear Assist** captures audio from your phone or Bluetooth headset microphone, filters out low-frequency rumble, shifts elusive high speech frequencies down into an audible range, and routes the processed stereo audio to your headphones (including **bone conduction headphones**).

## Key Features
* **Microphone Source Switch:** Choose between the smartphone microphone (higher quality, lower latency) or a Bluetooth headset microphone (hands-free convenience).
* **Bone Conduction EQ:** Cuts low rumble below `220 Hz` (wind, handling noise) and boosts the `~1250 Hz` resonance peak where skull bones conduct sound most efficiently.
* **Pitch Shift Down (`55% – 100%`):** Granular overlap-add pitch shifting that lowers voice pitch without slowing down speech speed.
* **Two Shifting Modes:**
  * *Full Voice Shift:* Lowers the entire speech spectrum.
  * *Consonant Transposition:* Keeps natural voice pitch while shifting high-frequency consonants (`>1800 Hz`) down and mixing them back for clarity.
* **Independent L/R Channel Gain (`0.0x – 5.0x`) & Master Gain (`1.0x – 6.0x`)** with peak limiting.
* **Adjustable Noise Gate (`-60 dB to -15 dB`)** to mute background hiss during pauses.
* **Multilingual UI:** Built-in instant switcher for **Belarusian (BY)**, **Russian (RU)**, and **English (EN)**.

## Installation
1. Go to the **[Releases](https://github.com)** section on the right and download the latest `.apk` file.
2. Install it on your Android device (Android 7.0+).
3. **Safety first:** Connect your headphones and set volume sliders to minimum *before* pressing **Start**.

## Legal Notice & Disclaimer
* **Not a Medical Device:** This software is an experimental assistive tool and does not replace professional medical diagnosis or treatment. If you experience hearing loss, **consult a doctor immediately** — many hearing issues are treatable at an early stage.
* **No Warranty:** Developed and tested personally by the author on himself. The author assumes no responsibility for any consequences of use. Always start at the lowest volume.
* **Non-Commercial & Open:** Free forever. Forks, pull requests, and improvements are warmly welcome. Commercial or paid distribution of this project or its core idea is strictly against the author's wishes.

## Project Status & Contact
The project is in active development (currently, true zero-latency real-time audio processing is still a work in progress due to Android audio pipeline constraints).  
* **Author:** PaaLadin  
* **Email:** `hearassist@paaladin.ru`
