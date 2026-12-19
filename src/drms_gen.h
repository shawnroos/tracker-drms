// Two generators Plaits does not have: a multi-burst noise clap and a
// two-square cowbell. Both are self-enveloped and render 12-sample blocks.
//
// Each generator owns its noise state (a small LCG seeded at the strike), so a
// render depends only on its own inputs and never on the global stmlib::Random.
//
// No SDK headers in this file.

#ifndef DRMS_GEN_H_
#define DRMS_GEN_H_

#include <cmath>
#include <cstddef>
#include <cstdint>

#include "plaits/dsp/dsp.h"
#include "plaits/dsp/oscillator/oscillator.h"
#include "stmlib/dsp/filter.h"

namespace drms {

// White noise in -1..1 from a private 32-bit LCG.
class Noise {
 public:
  void Seed(uint32_t seed) { state_ = seed; }
  float Next() {
    state_ = state_ * 1664525u + 1013904223u;
    return static_cast<float>(static_cast<int32_t>(state_)) * (1.0f / 2147483648.0f);
  }

 private:
  uint32_t state_ = 1;
};

// Per-sample multiplier that falls 60 dB in `ms` milliseconds.
inline float DecayPerSample(float ms) {
  const float samples = ms * 0.001f * plaits::kSampleRate;
  return samples < 1.0f ? 0.0f : std::pow(0.001f, 1.0f / samples);
}

// Up to seven noise bursts one spacing apart, then a tail that starts with
// the last burst, all through a band-pass.
class ClapGenerator {
 public:
  void Strike(float freq_hz, float q, float spacing_ms, float tail_ms, int bursts,
              float burst_ms, float tail_level, bool flam=false) {
    noise_.Seed(0x2545F491u);
    filter_.Init();
    Update(freq_hz, q, spacing_ms);
    bursts_ = bursts < 1 ? 1 : (bursts > 7 ? 7 : bursts);
    burst_decay_ = DecayPerSample(burst_ms);
    tail_decay_ = DecayPerSample(tail_ms);
    tail_level_ = tail_level;
    // The grace stroke shares the filter. Delay only the main cluster,
    // independent of the live spacing between its individual bursts.
    burst_env_ = flam ? .55f : 0.f;
    tail_env_ = 0.0f;
    count_ = flam ? -static_cast<int>(.028f * plaits::kSampleRate) : 0;
    next_burst_ = 0;
  }

  bool HasPendingBurst() const { return next_burst_ < bursts_; }

  void Update(float freq_hz, float q, float spacing_ms) {
    spacing_ = static_cast<int>(spacing_ms * 0.001f * plaits::kSampleRate);
    if (spacing_ < 1) spacing_ = 1;
    filter_.set_f_q<stmlib::FREQUENCY_ACCURATE>(ClampHz(freq_hz) / plaits::kSampleRate, q);
    resonance_gain_ = 1.0f / q;
  }

  void Render(float* out, size_t size) {
    for (size_t i = 0; i < size; ++i) {
      if (HasPendingBurst() && count_ >= (next_burst_ == 0 ? 0 : spacing_)) {
        count_ = 0;
        burst_env_ = 1.0f;
        ++next_burst_;
        if (next_burst_ == bursts_) tail_env_ = tail_level_;
      }
      ++count_;
      out[i] = noise_.Next() * (burst_env_ + tail_env_);
      burst_env_ *= burst_decay_;
      tail_env_ *= tail_decay_;
    }
    filter_.Process<stmlib::FILTER_MODE_BAND_PASS>(out, out, size);
    for (size_t i = 0; i < size; ++i) out[i] *= resonance_gain_ * kMakeup;
  }

 private:
  // Narrow-band noise is quiet; this brings the burst peaks to about full scale.
  static constexpr float kMakeup = 4.0f;

  static float ClampHz(float hz) {
    const float top = 0.45f * plaits::kSampleRate;
    return hz < 20.0f ? 20.0f : (hz > top ? top : hz);
  }

  Noise noise_;
  stmlib::Svf filter_;
  float resonance_gain_ = 1.0f;
  int spacing_ = 441;
  int bursts_ = 3;
  int count_ = 0;
  int next_burst_ = 0;
  float burst_env_ = 0.0f;
  float tail_env_ = 0.0f;
  float burst_decay_ = 0.0f;
  float tail_decay_ = 0.0f;
  float tail_level_ = 0.0f;
};

// Two band-limited squares through a band-pass. The envelope falls fast until
// it reaches the knee, then slowly.
class CowbellGenerator {
 public:
  void Strike(float freq_a_hz, float freq_b_hz, float filter_hz, float q, float fast_ms,
              float slow_ms, float knee) {
    square_[0].Init();
    square_[1].Init();
    filter_.Init();
    Update(freq_a_hz, freq_b_hz, filter_hz, q);
    fast_decay_ = DecayPerSample(fast_ms);
    slow_decay_ = DecayPerSample(slow_ms);
    knee_ = knee;
    env_ = 1.0f;
  }

  // Changes the squares and the band-pass while the cowbell plays.
  void Update(float freq_a_hz, float freq_b_hz, float filter_hz, float q) {
    filter_.set_f_q<stmlib::FREQUENCY_ACCURATE>(ClampHz(filter_hz) / plaits::kSampleRate, q);
    resonance_gain_ = 1.0f / q;
    freq_[0] = ClampHz(freq_a_hz) / plaits::kSampleRate;
    freq_[1] = ClampHz(freq_b_hz) / plaits::kSampleRate;
  }

  void Render(float* out, size_t size) {
    float a[plaits::kMaxBlockSize];
    float b[plaits::kMaxBlockSize];
    square_[0].Render<plaits::OSCILLATOR_SHAPE_SQUARE>(freq_[0], 0.5f, a, size);
    square_[1].Render<plaits::OSCILLATOR_SHAPE_SQUARE>(freq_[1], 0.5f, b, size);
    for (size_t i = 0; i < size; ++i) {
      out[i] = (a[i] + b[i]) * env_;
      env_ *= env_ > knee_ ? fast_decay_ : slow_decay_;
    }
    filter_.Process<stmlib::FILTER_MODE_BAND_PASS>(out, out, size);
    for (size_t i = 0; i < size; ++i) out[i] *= resonance_gain_ * kMakeup;
  }

 private:
  static constexpr float kMakeup = 0.6f;

  static float ClampHz(float hz) {
    const float top = 0.45f * plaits::kSampleRate;
    return hz < 20.0f ? 20.0f : (hz > top ? top : hz);
  }

  plaits::Oscillator square_[2];
  stmlib::Svf filter_;
  float freq_[2] = {0.0f, 0.0f};
  float resonance_gain_ = 1.0f;
  float fast_decay_ = 0.0f;
  float slow_decay_ = 0.0f;
  float knee_ = 0.25f;
  float env_ = 0.0f;
};

}  // namespace drms

#endif  // DRMS_GEN_H_
