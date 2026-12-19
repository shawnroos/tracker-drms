// DRMS sound sources.
//
// One Engine can play any recipe. It is struck with a recipe, a pitch offset,
// a hit gain and the stored (normalised) Tune, Attack, Decay and knob values,
// then renders one 12-sample block at a time into a mono buffer. The pool in
// the kit holds several Engines, so any Engine may be asked for any kind of
// source on any strike.
//
// Three kinds of source sit behind that one interface:
//   drum       a Plaits drum class called directly, re-initialised at each
//              strike so two strikes sound the same;
//   voice      plaits::Voice with its own 16 KB of engine RAM, driven the way
//              the macro synth drives it;
//   generator  the clap or the cowbell from drms_gen.h.
//
// Every sound has an attack fade-in. Decay drives either a model parameter
// (the sound carries its own decay) or a host amp envelope (the sound needs
// one). The Engine owns that amp envelope.
//
// Nothing here allocates, and no SDK header is included.

#ifndef DRMS_SOURCE_H_
#define DRMS_SOURCE_H_

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

#include "drms_gen.h"
#include "drms_character.h"
#include "drms_original.h"

#include "plaits/dsp/drums/analog_bass_drum.h"
#include "plaits/dsp/drums/analog_snare_drum.h"
#include "plaits/dsp/drums/hi_hat.h"
#include "plaits/dsp/drums/synthetic_bass_drum.h"
#include "plaits/dsp/drums/synthetic_snare_drum.h"
#include "plaits/dsp/dsp.h"
#include "plaits/dsp/engine/engine.h"
#include "plaits/dsp/voice.h"
#include "stmlib/utils/buffer_allocator.h"
#include "stmlib/utils/random.h"

namespace drms {

constexpr size_t kBlockSamples = plaits::kBlockSize;  // 12

// What the caller hands over at a strike. Tune, Attack, Decay and the knobs
// are the stored, normalised values.
struct StrikeInput {
  float pitch_offset = 0.0f;  // semitones from the recipe's home pitch (slot 9 notes)
  float gain = 1.0f;          // hit gain from velocity
  float tune = 0.0f;          // -1..+1
  float attack = 0.0f;        // 0..1
  float decay = 0.5f;         // 0..1
  float knob_a = 0.0f;        // 0..1
  float knob_b = 0.0f;        // 0..1
  float decay_scale = 1.0f;  // multiplies the mapped amplitude or model decay
  float pitch_env = 0.0f;    // semitones above the tuned note
  float pitch_decay_ms = 12.0f;
  bool flam = false;
  bool morph = false;
  float knob_c = .5f;
};

// Output below this is treated as silence: 3 steps of a 16-bit sample.
constexpr float kSilenceLevel = 3.0f / 32768.0f;
// Under the amp envelope or the gate, below this is closed (-80 dB).
constexpr float kClosedLevel = 1e-4f;

// Attack fade-in and, for sounds that need it, the exponential decay.
class AmpEnvelope {
 public:
  void Start(float attack_ms, bool decays, float decay_ms, bool grace=false) {
    hold_=grace ? int(.028f*plaits::kSampleRate) : 0;
    const float samples = attack_ms * 0.001f * plaits::kSampleRate;
    fade_ = samples < 1.0f ? 1.0f : 0.0f;
    fade_step_ = samples < 1.0f ? 0.0f : 1.0f / samples;
    decays_ = decays;
    level_ = 1.0f;
    decay_ = decays ? DecayPerSample(decay_ms) : 1.0f;
  }
  // Most sources already decay internally. Once the attack ends they
  // only need the strike gain, not a second envelope per sample.
  void Apply(float* out, float gain) {
    if (!decays_) {
      for (size_t i=0; i<kBlockSamples; ++i) {
        fade_ = std::min(1.0f, fade_ + fade_step_);
        out[i] *= fade_ * gain;
      }
      return;
    }
    for (size_t i=0; i<kBlockSamples; ++i) {
      fade_ = std::min(1.0f, fade_ + fade_step_);
      out[i] *= fade_ * level_ * gain;
      if (hold_>0) --hold_;
      else level_ *= decay_;
      if (level_ < kClosedLevel) level_ = 0.0f;
    }
  }
  bool finished() const { return decays_ && level_ == 0.0f; }

 private:
  float fade_ = 1.0f;
  float fade_step_ = 0.0f;
  float level_ = 0.0f;
  float decay_ = 1.0f;
  bool decays_ = false;
  int hold_ = 0;
};

// ---------------------------------------------------------------------------
// Pitch transient shared by all source types
// ---------------------------------------------------------------------------
// Evaluate a cubic at the 12-sample control rate, independently of amp decay.
class PitchDrop {
 public:
  void Start(float depth, float ms) {
    depth_ = std::clamp(depth, 0.f, 48.f);
    phase_ = depth_ > 0 ? 1.f : 0.f;
    step_ = (1000.f * kBlockSamples / plaits::kSampleRate) / std::clamp(ms, 1.f, 100.f);
  }

  float Next() {
    if (phase_ <= 0) return 0;
    const float x = phase_;
    phase_ = std::max(0.f, x - step_);
    return depth_ * x * x * x;
  }

 private:
  float depth_ = 0, phase_ = 0, step_ = 0;
};

// Reinforce the first few cycles, not the model's initial pitch snap or
// long sub tail. Toms blend a tuned overtone instead, silent at centre.
class KickBody {
 public:
  void Start(bool kick, float f0) {
    kick_ = kick;
    sample_ = 0;
    band_.Init();
    const float centre = kick ? 85.f / plaits::kSampleRate : std::min(.38f,2.4f*f0);
    band_.set_f_q<stmlib::FREQUENCY_ACCURATE>(centre, kick ? .7f : 1.9f);
  }

  void Process(float* out, size_t size, float amount) {
    const float gain = kick_ ? .55f+1.05f*amount : 1.8f*amount;
    for (size_t i = 0; i < size && sample_ < end; ++i, ++sample_) {
      const float body = band_.Process<stmlib::FILTER_MODE_BAND_PASS_NORMALIZED>(out[i]);
      if (sample_ < onset) continue;
      const float rise = float(sample_ - onset) / (peak - onset);
      const float fall = float(end - sample_) / (end - peak);
      out[i] += body * (gain * std::min(rise, fall));
    }
  }

 private:
  static constexpr int onset = 265, peak = 529, end = 4410;  // 6, 12, 100 ms
  int sample_ = end;
  bool kick_ = false;
  stmlib::Svf band_;
};

class DrumSource {
 public:
  // `values` are the recipe values with knobs and decay applied.
  void Strike(const Recipe& recipe, float note, float accent) {
    model_ = static_cast<DrumModel>(recipe.model);
    f0_ = plaits::NoteToFrequency(note);
    if (model_ == DrumModel::kAnalogBass) body_.Start(recipe.type==SoundType::kKick,f0_);
    accent_ = accent;
    trigger_ = true;
    // Clear everything first: some members are not set by Init().
    switch (model_) {
      case DrumModel::kAnalogBass: Reset(analog_bass_); break;
      case DrumModel::kSyntheticBass: Reset(synthetic_bass_); break;
      case DrumModel::kAnalogSnare: Reset(analog_snare_); break;
      case DrumModel::kSyntheticSnare: Reset(synthetic_snare_); break;
      case DrumModel::kHatSquare: Reset(hat_square_); break;
      case DrumModel::kHatRingMod: Reset(hat_ring_); break;
    }
  }

  void Render(const float* v, float pitch, float* out, size_t size) {
    const float f0 = pitch > 0 ? std::min(.499f, f0_ * stmlib::SemitonesToRatio(pitch)) : f0_;
    const bool trigger = trigger_;
    trigger_ = false;
    float* temp1 = temp_;
    float* temp2 = temp_ + plaits::kMaxBlockSize;
    switch (model_) {
      case DrumModel::kAnalogBass:
        analog_bass_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                            v[val::kAnalogBassAttackFm], v[val::kAnalogBassSelfFm], out, size);
        body_.Process(out, size, v[val::kBody]);
        break;
      case DrumModel::kSyntheticBass:
        synthetic_bass_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                               v[val::kSyntheticBassDirtiness], v[val::kSyntheticBassFmEnvAmount],
                               v[val::kSyntheticBassFmEnvDecay], out, size);
        break;
      case DrumModel::kAnalogSnare:
        analog_snare_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                             v[val::kSnareSnappy], out, size, v[val::kRattle]);
        break;
      case DrumModel::kSyntheticSnare:
        synthetic_snare_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                                v[val::kSnareSnappy], out, size);
        break;
      case DrumModel::kHatSquare:
        hat_square_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                           v[val::kHatNoisiness], temp1, temp2, out, size, v[val::kMetal]);
        break;
      case DrumModel::kHatRingMod:
        hat_ring_.Render(false, trigger, accent_, f0, v[val::kDrumTone], v[val::kDrumDecay],
                         v[val::kHatNoisiness], temp1, temp2, out, size, v[val::kMetal]);
        break;
    }
    for (size_t i = 0; i < size; ++i) out[i] *= kOutputGain;
  }

 private:
  KickBody body_;
  // Plaits' own post gain for its drum engines.
  static constexpr float kOutputGain = 0.8f;

  template <typename T>
  static void Reset(T& drum) {
    std::memset(static_cast<void*>(&drum), 0, sizeof(T));
    drum.Init();
  }

  DrumModel model_ = DrumModel::kAnalogBass;
  float f0_ = 0.0f;
  float accent_ = 0.0f;
  bool trigger_ = false;
  float temp_[plaits::kMaxBlockSize * 2] = {};

  plaits::AnalogBassDrum analog_bass_;
  plaits::SyntheticBassDrum synthetic_bass_;
  plaits::AnalogSnareDrum analog_snare_;
  plaits::SyntheticSnareDrum synthetic_snare_;
  plaits::HiHat<plaits::SquareNoise, plaits::SwingVCA, true, false> hat_square_;
  plaits::HiHat<plaits::RingModNoise, plaits::LinearVCA, false, true> hat_ring_;
};

// ---------------------------------------------------------------------------
// Voice source: plaits::Voice with the macro synth's wiring.
// ---------------------------------------------------------------------------
class VoiceSource {
 public:
  VoiceSource() {
    stmlib::BufferAllocator allocator(engine_ram_, sizeof(engine_ram_));
    voice_.Init(&allocator);
    std::memset(&patch_, 0, sizeof(patch_));
    std::memset(&mods_, 0, sizeof(mods_));
    std::memset(frames_, 0, sizeof(frames_));
  }

  void Strike(int model, float note, bool new_owner) {
    if (new_owner) {
      stmlib::BufferAllocator allocator(engine_ram_, sizeof(engine_ram_));
      voice_.ResetOwner(model, &allocator);
      last_high_ = false;
    }
    patch_.engine = model;
    note_ = note;
    voice_.ResetLPG();
    pending_ = true;
  }

  void Render(const float* v, float pitch, float* out, size_t size) {
    patch_.note = note_ + pitch;
    // A strike needs one block with the trigger low before the rising edge.
    bool high = false;
    if (pending_ && !last_high_) {
      high = true;
      pending_ = false;
    }
    last_high_ = high;

    patch_.harmonics = v[val::kVoiceHarmonics];
    patch_.timbre = v[val::kVoiceTimbre];
    patch_.morph = v[val::kVoiceMorph];
    patch_.frequency_modulation_amount = v[val::kVoicePitchEnv];
    patch_.timbre_modulation_amount = v[val::kVoiceTimbreEnv];
    const bool speech = patch_.engine==static_cast<int>(VoiceModel::Speech);
    patch_.morph_modulation_amount = speech ? v[val::kVoiceMorphEnv] : 0.f;
    patch_.decay = v[val::kVoiceLpgDecay];
    patch_.lpg_colour = v[val::kVoiceLpgColour];
    mods_.trigger = high ? 1.0f : 0.0f;
    mods_.trigger_patched = true;  // false would put drum models into sustain
    mods_.level_patched = true;
    mods_.level = 1.0f;  // Only the output envelope controls amplitude decay.

    voice_.Render(patch_, mods_, frames_, size, false, speech ? 0.f : v[val::kExciter]);
    for (size_t i = 0; i < size; ++i)
      out[i] = static_cast<float>(frames_[i].out) * (1.0f / 32768.0f);
  }

  bool OwnDecayFinished(int quiet_blocks) const {
    return !pending_ && quiet_blocks >= kSilentBlocks && !voice_.speech_word_playing();
  }

 private:
  static constexpr int kSilentBlocks = static_cast<int>(0.25f * 44100.0f / plaits::kBlockSize);

  float note_ = 0;
  plaits::Voice voice_;
  alignas(16) char engine_ram_[16384];
  plaits::Patch patch_;
  plaits::Modulations mods_;
  plaits::Voice::Frame frames_[plaits::kBlockSize];
  bool pending_ = false;
  bool last_high_ = false;
};

// ---------------------------------------------------------------------------
// Engine: any source kind behind one interface.
// ---------------------------------------------------------------------------
class Engine {
 public:
  Engine() = default;
  Engine(const Engine&) = delete;
  Engine& operator=(const Engine&) = delete;

  // Start the recipe's sound. Replaces whatever this Engine was playing.
  void Strike(const Recipe& recipe, const StrikeInput& in) {
    const bool new_owner = !active_ || recipe_ != &recipe;
    recipe_ = &recipe;
    gain_ = in.gain * (recipe.kind == SourceKind::kGenerator ? .45f :
                       recipe.kind == SourceKind::kVoice ? .75f : 1.f);
    // Apply velocity only at the output. Varying model accent also changes level.

    const float note = recipe.home_pitch + in.pitch_offset + MapTune(recipe, in.tune);
    const float attack_ms = MapAttackMs(recipe, in.attack);
    float decay = MapDecay(recipe, in.decay) * in.decay_scale;

    smoothing_ = false;
    morph_ = in.morph;
    SetTargets(in.knob_a, in.knob_b, in.knob_c, values_);
    const bool amp_decay = kAmpEnvelopeDecay(recipe);
    decay_slot_ = amp_decay ? -1 : recipe.decay_target;
    if (decay_slot_ >= 0) {
      // Model decays are 0..1 for drums and Plaits engines, ms for generators.
      if (recipe.kind != SourceKind::kGenerator) decay = std::min(std::max(decay, 0.0f), 1.0f);
      decay_value_ = decay;
      values_[decay_slot_] = decay;
    }
    envelope_.Start(attack_ms, amp_decay, decay, amp_decay && in.flam);
    pitch_.Start(in.pitch_env, in.pitch_decay_ms);

    rng_ = kDrumSeed;
    switch (recipe.kind) {
      case SourceKind::kOriginal:
        original_.Strike(recipe, note, in.flam);
        break;
      case SourceKind::kDrum:
        drum_.Strike(recipe, note, accent_);
        break;
      case SourceKind::kVoice:
        voice_.Strike(recipe.model, note, new_owner);
        break;
      case SourceKind::kGenerator:
        StrikeGenerator(recipe, note, in.flam);
        break;
    }
    active_ = true;
    age_blocks_ = 0;
    silent_blocks_ = 0;
  }

  // Live: the knobs move the values they are mapped to. The decay chosen at
  // the strike stays.
  void SetKnobs(float knob_a, float knob_b, float knob_c=.5f) {
    if (recipe_ == nullptr) return;
    // Map nonlinear targets once per control event, not once per block.
    SetTargets(knob_a, knob_b, knob_c, targets_);
    if (decay_slot_ >= 0) targets_[decay_slot_] = decay_value_;
    smoothing_ = true;
  }

  // Renders one block of kBlockSamples into `out` (overwritten). Silent
  // engines write zeros.
  void RenderBlock(float* out) {
    constexpr size_t n = kBlockSamples;
    if (!active_) {
      std::fill(out, out + n, 0.0f);
      return;
    }
    const float pitch = pitch_.Next();
    const bool knobs_changed = smoothing_;
    if (smoothing_) {
      smoothing_ = false;
      for (int i=0; i<kNumValues; ++i) {
        if (values_[i] == targets_[i]) continue;
        const float delta = targets_[i] - values_[i];
        if (__builtin_fabsf(delta) < 1e-5f * std::max(1.f, __builtin_fabsf(targets_[i]))) {
          values_[i] = targets_[i];
        } else {
          values_[i] += .053f * delta;
          smoothing_ = true;
        }
      }
    }
    switch (recipe_->kind) {
      case SourceKind::kOriginal:
        original_.Render(values_,pitch,out,n);
        break;
      case SourceKind::kDrum: {
        const uint32_t outer = stmlib::Random::state();
        stmlib::Random::Seed(rng_);
        drum_.Render(values_, pitch, out, n);
        rng_ = stmlib::Random::state();
        stmlib::Random::Seed(outer);
        break;
      }
      case SourceKind::kVoice: {
        const uint32_t outer = stmlib::Random::state();
        stmlib::Random::Seed(rng_);
        voice_.Render(values_, pitch, out, n);
        rng_ = stmlib::Random::state();
        stmlib::Random::Seed(outer);
        break;
      }
      case SourceKind::kGenerator:
        // Restore the exact tuned frequency on the first settled block.
        if (knobs_changed || pitch > 0 || generator_bent_) {
          generator_bent_ = pitch > 0;
          UpdateGenerator(pitch);
        }
        if (recipe_->IsClapGenerator()) {
          clap_.Render(out, n);
        } else {
          cowbell_.Render(out, n);
        }
        break;
    }
    float peak = 0.0f;
    for (size_t i = 0; i < n; ++i) {
      // Silence is judged before the attack fade, which starts at zero.
      // Bound resonant spikes before applying velocity so quiet hits scale identically.
      const float raw = out[i];
      // SDK uses -fno-builtin. Request VABS explicitly in the sample loop.
      const float magnitude = __builtin_fabsf(raw);
      if (magnitude > .8f)
        out[i] = __builtin_copysignf(1.f - .04f / (magnitude-.6f),raw);
      peak = std::max(peak, magnitude);
    }
    envelope_.Apply(out,gain_);
    ++age_blocks_;
    if (recipe_->kind != SourceKind::kVoice) peak *= gain_;
    silent_blocks_ = peak < kSilenceLevel ? silent_blocks_ + 1 : 0;
    if (Finished()) active_ = false;
  }

  // True when nothing is sounding or about to sound.
  bool Silent() const { return !active_; }

  // Stop at once, without a fade.
  void Stop() { active_ = false; }

  const Recipe* recipe() const { return recipe_; }

 private:
  static constexpr uint32_t kDrumSeed = 0x2545F491u;
  // Drum and generator sounds decay smoothly: this much silence ends them.
  static constexpr int kSilentBlocks = static_cast<int>(0.02f * 44100.0f / plaits::kBlockSize);
  bool morph_ = false;
  void SetTargets(float a,float b,float c,float* dst) const {
    MapKnobs(*recipe_,a,b,dst);
    if (morph_) Morph(*recipe_,a,b,dst);
    Characterize(*recipe_,c,morph_,dst);
  }

  static constexpr int kStartBlocks = 4;

  // Host-enveloped oscillators can run indefinitely behind a closed envelope.
  bool Finished() const {
    if (recipe_->kind == SourceKind::kVoice && decay_slot_ >= 0) return voice_.OwnDecayFinished(silent_blocks_);
    if (kAmpEnvelopeDecay(*recipe_)) return envelope_.finished();
    if (age_blocks_ <= kStartBlocks || silent_blocks_ < kSilentBlocks) return false;
    // A flam can be quiet for longer than the silence window. Only the
    // generator knows whether a main strike or another hand is still due.
    return !recipe_->IsClapGenerator() || !clap_.HasPendingBurst();
  }

  // The generator values that can change while a sound plays.
  void UpdateGenerator(float pitch) {
    const float ratio = pitch > 0 ? pitch_ratio_ * stmlib::SemitonesToRatio(pitch) : pitch_ratio_;
    const float* v = values_;
    if (recipe_->IsClapGenerator()) {
      clap_.Update(v[val::kClapFreq] * ratio, v[val::kClapQ], v[val::kClapSpacing]);
    } else {
      cowbell_.Update(v[val::kCowbellFreqA] * ratio, v[val::kCowbellFreqB] * ratio,
                      v[val::kCowbellFilter] * ratio, v[val::kCowbellQ]);
    }
  }

  void StrikeGenerator(const Recipe& r, float note, bool flam) {
    const float ratio = stmlib::SemitonesToRatio(note - r.home_pitch);
    pitch_ratio_ = ratio;
    generator_bent_ = false;
    const float* v = values_;
    if (r.IsClapGenerator()) {
      clap_.Strike(v[val::kClapFreq] * ratio, v[val::kClapQ], v[val::kClapSpacing],
                   v[val::kClapTail], static_cast<int>(v[val::kClapBursts] + 0.5f),
                   v[val::kClapBurstDecay], v[val::kClapTailLevel], flam);
    } else {
      cowbell_.Strike(v[val::kCowbellFreqA] * ratio, v[val::kCowbellFreqB] * ratio,
                      v[val::kCowbellFilter] * ratio, v[val::kCowbellQ], v[val::kCowbellFast],
                      v[val::kCowbellSlow], v[val::kCowbellKnee]);
    }
  }

  const Recipe* recipe_ = nullptr;
  bool active_ = false;
  float gain_ = 1.0f;
  static constexpr float accent_ = 1.0f;
  float values_[kNumValues] = {};
  float targets_[kNumValues] = {};
  bool smoothing_ = false;
  int decay_slot_ = -1;
  float decay_value_ = 0.0f;
  float pitch_ratio_ = 1.0f;  // generators: frequency scale from the pitch
  uint32_t rng_ = kDrumSeed;
  int age_blocks_ = 0;
  int silent_blocks_ = 0;
  AmpEnvelope envelope_;
  PitchDrop pitch_;
  bool generator_bent_ = false;

  DrumSource drum_;
  VoiceSource voice_;
  ClapGenerator clap_;
  CowbellGenerator cowbell_;
  OriginalSource original_;
};

}  // namespace drms

#endif  // DRMS_SOURCE_H_
