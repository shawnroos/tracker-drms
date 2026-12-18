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
#include "drms_sounds.h"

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
  float decay_scale = 1.0f;   // multiplies the mapped decay
};

// Output below this is treated as silence: 3 steps of a 16-bit sample.
constexpr float kSilenceLevel = 3.0f / 32768.0f;
// Under the amp envelope or the gate, below this is closed (-80 dB).
constexpr float kClosedLevel = 1e-4f;

// Attack fade-in and, for sounds that need it, the exponential decay.
class AmpEnvelope {
 public:
  void Start(float attack_ms, bool decays, float decay_ms) {
    const float samples = attack_ms * 0.001f * plaits::kSampleRate;
    fade_ = samples < 1.0f ? 1.0f : 0.0f;
    fade_step_ = samples < 1.0f ? 0.0f : 1.0f / samples;
    decays_ = decays;
    level_ = 1.0f;
    decay_ = decays ? DecayPerSample(decay_ms) : 1.0f;
  }
  // The gain for the next sample.
  float Tick() {
    fade_ = std::min(1.0f, fade_ + fade_step_);
    const float g = fade_ * level_;
    level_ *= decay_;
    if (decays_ && level_ < kClosedLevel) level_ = 0.0f;
    return g;
  }
  // The decay part alone: what the gate follows for sounds that need a host envelope.
  float level() const { return level_; }
  bool finished() const { return decays_ && level_ == 0.0f; }

 private:
  float fade_ = 1.0f;
  float fade_step_ = 0.0f;
  float level_ = 0.0f;
  float decay_ = 1.0f;
  bool decays_ = false;
};

// ---------------------------------------------------------------------------
// Drum source
// ---------------------------------------------------------------------------
class DrumSource {
 public:
  // `values` are the recipe values with knobs and decay applied.
  void Strike(DrumModel model, float note, float accent) {
    model_ = model;
    f0_ = plaits::NoteToFrequency(note);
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

  void Render(const float* v, float* out, size_t size) {
    const bool trigger = trigger_;
    trigger_ = false;
    float* temp1 = temp_;
    float* temp2 = temp_ + plaits::kMaxBlockSize;
    switch (model_) {
      case DrumModel::kAnalogBass:
        analog_bass_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                            v[val::kAnalogBassAttackFm], v[val::kAnalogBassSelfFm], out, size);
        break;
      case DrumModel::kSyntheticBass:
        synthetic_bass_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                               v[val::kSyntheticBassDirtiness], v[val::kSyntheticBassFmEnvAmount],
                               v[val::kSyntheticBassFmEnvDecay], out, size);
        break;
      case DrumModel::kAnalogSnare:
        analog_snare_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                             v[val::kSnareSnappy], out, size);
        break;
      case DrumModel::kSyntheticSnare:
        synthetic_snare_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                                v[val::kSnareSnappy], out, size);
        break;
      case DrumModel::kHatSquare:
        hat_square_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                           v[val::kHatNoisiness], temp1, temp2, out, size);
        break;
      case DrumModel::kHatRingMod:
        hat_ring_.Render(false, trigger, accent_, f0_, v[val::kDrumTone], v[val::kDrumDecay],
                         v[val::kHatNoisiness], temp1, temp2, out, size);
        break;
    }
    for (size_t i = 0; i < size; ++i) out[i] *= kOutputGain;
  }

 private:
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

  // `fresh` is true when the engine was silent: the gate starts from closed.
  void Strike(int model, float note, bool fresh) {
    patch_.engine = model;
    patch_.note = note;
    if (fresh) voice_.ResetLPG();
    pending_ = true;
    age_blocks_ = 0;
    silent_blocks_ = 0;
  }

  // `level` is what the gate follows: the host envelope for sounds that need
  // one, the accent for sounds that carry their own decay.
  void Render(const float* v, float level, float* out, size_t size) {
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
    patch_.morph_modulation_amount = v[val::kVoiceMorphEnv];
    patch_.decay = v[val::kVoiceLpgDecay];
    patch_.lpg_colour = v[val::kVoiceLpgColour];
    mods_.trigger = high ? 1.0f : 0.0f;
    mods_.trigger_patched = true;  // false would put drum models into sustain
    mods_.level_patched = true;
    mods_.level = GateLevel(level);

    voice_.Render(patch_, mods_, frames_, size);
    float peak = 0.0f;
    for (size_t i = 0; i < size; ++i) {
      out[i] = static_cast<float>(frames_[i].out) * (1.0f / 32768.0f);
      peak = std::max(peak, std::fabs(out[i]));
    }
    ++age_blocks_;
    silent_blocks_ = peak < kSilenceLevel ? silent_blocks_ + 1 : 0;
  }

  // For sounds that carry their own decay: the output has stayed silent for
  // a quarter of a second (and no speech word is playing). Not before the
  // strike has landed: Plaits delays the trigger by 5 blocks.
  bool OwnDecayFinished() const {
    if (pending_ || age_blocks_ <= kSettleBlocks) return false;
    return silent_blocks_ >= kSilentBlocks && !voice_.speech_word_playing();
  }

  // Plaits compresses its level input as 1.3x / (0.3 + x). Invert that so the
  // gate opens linearly in the envelope.
  static float GateLevel(float e) {
    e = std::clamp(e, 0.0f, 1.0f);
    return 0.3f * e / (1.3f - e);
  }

 private:
  static constexpr int kSettleBlocks = 16;
  static constexpr int kSilentBlocks = static_cast<int>(0.25f * 44100.0f / plaits::kBlockSize);

  plaits::Voice voice_;
  alignas(16) char engine_ram_[16384];
  plaits::Patch patch_;
  plaits::Modulations mods_;
  plaits::Voice::Frame frames_[plaits::kBlockSize];
  bool pending_ = false;
  bool last_high_ = false;
  int age_blocks_ = 0;
  int silent_blocks_ = 0;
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
    const bool fresh = !active_;
    recipe_ = &recipe;
    gain_ = in.gain * (recipe.kind == SourceKind::kGenerator ? .45f :
                       recipe.kind == SourceKind::kVoice ? .75f : 1.f);
    // Apply velocity only at the output. Varying model accent also changes level.

    const float note = recipe.home_pitch + in.pitch_offset + MapTune(recipe, in.tune);
    const float attack_ms = MapAttackMs(recipe, in.attack);
    float decay = MapDecay(recipe, in.decay) * in.decay_scale;

    MapKnobs(recipe, in.knob_a, in.knob_b, values_);
    const bool amp_decay = kAmpEnvelopeDecay(recipe);
    decay_slot_ = amp_decay ? -1 : recipe.decay_target;
    if (decay_slot_ >= 0) {
      // Model decays are 0..1 for drums and Plaits engines, ms for generators.
      if (recipe.kind != SourceKind::kGenerator) decay = std::min(std::max(decay, 0.0f), 1.0f);
      decay_value_ = decay;
      values_[decay_slot_] = decay;
    }
    envelope_.Start(attack_ms, amp_decay, decay);

    rng_ = kDrumSeed;
    switch (recipe.kind) {
      case SourceKind::kDrum:
        drum_.Strike(static_cast<DrumModel>(recipe.model), note, accent_);
        break;
      case SourceKind::kVoice:
        voice_.Strike(recipe.model, note, fresh);
        break;
      case SourceKind::kGenerator:
        StrikeGenerator(recipe, note);
        break;
    }
    active_ = true;
    age_blocks_ = 0;
    silent_blocks_ = 0;
  }

  // Live: the knobs move the values they are mapped to. The decay chosen at
  // the strike stays.
  void SetKnobs(float knob_a, float knob_b) {
    if (recipe_ == nullptr) return;
    MapKnobs(*recipe_, knob_a, knob_b, values_);
    if (decay_slot_ >= 0) values_[decay_slot_] = decay_value_;
    if (recipe_->kind == SourceKind::kGenerator) UpdateGenerator();
  }

  // Renders one block of kBlockSamples into `out` (overwritten). Silent
  // engines write zeros.
  void RenderBlock(float* out) {
    constexpr size_t n = kBlockSamples;
    if (!active_) {
      std::fill(out, out + n, 0.0f);
      return;
    }
    switch (recipe_->kind) {
      case SourceKind::kDrum: {
        const uint32_t outer = stmlib::Random::state();
        stmlib::Random::Seed(rng_);
        drum_.Render(values_, out, n);
        rng_ = stmlib::Random::state();
        stmlib::Random::Seed(outer);
        break;
      }
      case SourceKind::kVoice: {
        const uint32_t outer = stmlib::Random::state();
        stmlib::Random::Seed(rng_);
        const float level = decay_slot_ >= 0 ? accent_ : envelope_.level();
        voice_.Render(values_, level, out, n);
        rng_ = stmlib::Random::state();
        stmlib::Random::Seed(outer);
        break;
      }
      case SourceKind::kGenerator:
        if (recipe_->model == static_cast<uint8_t>(GenModel::kClap)) {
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
      if (std::fabs(raw) > .8f)
        out[i] = std::copysign(1.f - .04f / (std::fabs(raw)-.6f),raw);
      peak = std::max(peak, std::fabs(out[i]) * gain_);
      out[i] *= envelope_.Tick() * gain_;
    }
    ++age_blocks_;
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
  static constexpr int kStartBlocks = 4;

  // Sounds with their own decay end on silence. A host-enveloped voice sound
  // ends when its envelope has closed and the gate's output has gone quiet:
  // the gate's own gain falls too slowly to be the test.
  bool Finished() const {
    if (recipe_->kind == SourceKind::kVoice && decay_slot_ >= 0) return voice_.OwnDecayFinished();
    if (envelope_.finished()) {
      return recipe_->kind != SourceKind::kVoice || silent_blocks_ >= kSilentBlocks;
    }
    if (recipe_->kind == SourceKind::kVoice) return false;
    return age_blocks_ > kStartBlocks && silent_blocks_ >= kSilentBlocks;
  }

  // The generator values that can change while a sound plays.
  void UpdateGenerator() {
    const float* v = values_;
    if (recipe_->model == static_cast<uint8_t>(GenModel::kClap)) {
      clap_.Update(v[val::kClapFreq] * pitch_ratio_, v[val::kClapQ]);
    } else {
      cowbell_.Update(v[val::kCowbellFreqA] * pitch_ratio_, v[val::kCowbellFreqB] * pitch_ratio_,
                      v[val::kCowbellFilter] * pitch_ratio_, v[val::kCowbellQ]);
    }
  }

  void StrikeGenerator(const Recipe& r, float note) {
    const float ratio = stmlib::SemitonesToRatio(note - r.home_pitch);
    pitch_ratio_ = ratio;
    const float* v = values_;
    if (r.model == static_cast<uint8_t>(GenModel::kClap)) {
      clap_.Strike(v[val::kClapFreq] * ratio, v[val::kClapQ], v[val::kClapSpacing],
                   v[val::kClapTail], static_cast<int>(v[val::kClapBursts] + 0.5f),
                   v[val::kClapBurstDecay], v[val::kClapTailLevel]);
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
  int decay_slot_ = -1;
  float decay_value_ = 0.0f;
  float pitch_ratio_ = 1.0f;  // generators: frequency scale from the pitch
  uint32_t rng_ = kDrumSeed;
  int age_blocks_ = 0;
  int silent_blocks_ = 0;
  AmpEnvelope envelope_;

  DrumSource drum_;
  VoiceSource voice_;
  ClapGenerator clap_;
  CowbellGenerator cowbell_;
};

}  // namespace drms

#endif  // DRMS_SOURCE_H_
