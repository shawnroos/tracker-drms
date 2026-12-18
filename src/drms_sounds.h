// DRMS sound recipes.
//
// A recipe is one row of the sound table. It says which source plays the
// sound, the fixed starting values, what the two character knobs move, and how
// the stored Tune, Attack and Decay values map to real units for this sound.
//
// Stored values are normalised and identical for every sound: Tune -1..+1,
// Attack 0..1, Decay 0..1, Knob A and B 0..1. The recipe maps them when a
// sound is struck, so the stored range never depends on the sound.
//
// The table is plain data. A new sound is a new row; nothing else changes.
//
// No SDK headers in this file.

#ifndef DRMS_SOUNDS_H_
#define DRMS_SOUNDS_H_

#include <cmath>
#include <cstddef>
#include <cstdint>

namespace drms {

enum class SourceKind : uint8_t {
  kDrum,       // a Plaits drum class called directly
  kVoice,      // plaits::Voice, any of its 24 engines
  kGenerator,  // the clap or cowbell generator in drms_gen.h
};

enum class DrumModel : uint8_t {
  kAnalogBass,
  kSyntheticBass,
  kAnalogSnare,
  kSyntheticSnare,
  kHatSquare,   // 808 six-square hat
  kHatRingMod,  // ring-modulated hat with two-stage envelope
};

enum class GenModel : uint8_t { kClap, kCowbell };

// What an icon shows. Appended to as the catalogue grows.
enum class SoundType : uint8_t {
  kKick,
  kSnare,
  kClap,
  kHat,
  kOpenHat,
  kTom,
  kCymbal,
  kCowbell,
  kRim,
  kConga,
  kBell,
  kPluck,
  kZap,
  kTexture,
  kRide,
  kStab,
  kClick,
  kShaker,
  kVocal,
};

// A recipe holds up to kNumValues fixed values. What each index means depends
// on the source; the names below are the indices.
constexpr int kNumValues = 8;

namespace val {
// plaits::Voice sound (kVoice)
enum Voice : int8_t {
  kVoiceHarmonics = 0,
  kVoiceTimbre,
  kVoiceMorph,
  kVoicePitchEnv,   // pitch drop from Plaits' own decay envelope, 0..1
  kVoiceTimbreEnv,  // timbre sweep from the same envelope, -1..1
  kVoiceMorphEnv,   // morph sweep from the same envelope, -1..1
  kVoiceLpgDecay,   // Plaits' decay, used only by its ping gate
  kVoiceLpgColour,
};
// Drum classes (kDrum). Index 0 is tone (fm amount for the synthetic snare)
// and index 1 is the model's own decay for every drum model.
enum Drum : int8_t {
  kDrumTone = 0,
  kDrumDecay,
  // analog bass drum
  kAnalogBassAttackFm,
  kAnalogBassSelfFm,
  // synthetic bass drum
  kSyntheticBassDirtiness = 2,
  kSyntheticBassFmEnvAmount,
  kSyntheticBassFmEnvDecay,
  // both snares
  kSnareSnappy = 2,
  // both hats
  kHatNoisiness = 2,
};
// Clap generator: bursts, then a tail, through a band-pass.
enum Clap : int8_t {
  kClapFreq = 0,   // band-pass centre, Hz at the home pitch
  kClapQ,          // band-pass resonance
  kClapSpacing,    // ms between bursts
  kClapTail,       // tail decay, ms to -60 dB
  kClapBursts,     // 1..4
  kClapBurstDecay, // ms to -60 dB for one burst
  kClapTailLevel,  // 0..1
};
// Cowbell generator: two squares through a band-pass, two-stage decay.
enum Cowbell : int8_t {
  kCowbellFreqA = 0,  // Hz at the home pitch
  kCowbellFreqB,
  kCowbellFilter,     // band-pass centre, Hz at the home pitch
  kCowbellQ,
  kCowbellFast,       // first stage decay, ms to -60 dB
  kCowbellSlow,       // second stage decay, ms to -60 dB
  kCowbellKnee,       // envelope level where the second stage takes over
};
}  // namespace val

// Moves one value from `from` (knob at 0) to `to` (knob at 1) along x^curve.
// A knob has up to three of these, so one knob can move several values.
struct KnobTarget {
  int8_t value = -1;  // index into the recipe's values; -1 = unused
  float from = 0.0f;
  float to = 0.0f;
  float curve = 1.0f;
};

constexpr int kKnobTargets = 3;
constexpr int kMaxAxisName = 8;
constexpr int kMaxSoundName = 23;

struct Knob {
  char axis[kMaxAxisName + 1] = {};
  KnobTarget target[kKnobTargets] = {};
};

struct Recipe {
  char name[kMaxSoundName + 1];
  SoundType type;
  SourceKind kind;
  uint8_t model;       // DrumModel, plaits engine index (0..23) or GenModel
  float home_pitch;    // MIDI note the sound is tuned to at Tune 0

  float base[kNumValues];
  Knob knob_a;
  Knob knob_b;

  // Tune: -1 maps to -tune_down semitones, +1 to +tune_up.
  float tune_down;
  float tune_up;
  // Attack: fade-in in ms, attack_min + (attack_max - attack_min) * x^curve.
  float attack_min;
  float attack_max;
  float attack_curve;
  // Decay: decay_min + (decay_max - decay_min) * x^curve, in the unit of what
  // it drives. decay_target is the value index it overwrites at the strike:
  // those are model parameters (0..1 for drums and Plaits engines, ms for the
  // generators). -1 means Decay drives the host amp envelope, in ms to -60 dB.
  float decay_min;
  float decay_max;
  float decay_curve;
  int8_t decay_target;
};

constexpr bool kAmpEnvelopeDecay(const Recipe& r) { return r.decay_target < 0; }

inline float Shape(float x, float curve) {
  x = x < 0.0f ? 0.0f : (x > 1.0f ? 1.0f : x);
  return curve == 1.0f ? x : std::pow(x, curve);
}

inline float MapRange(float lo, float hi, float curve, float x) {
  return lo + (hi - lo) * Shape(x, curve);
}

// Tune is stored -1..+1; the result is in semitones.
inline float MapTune(const Recipe& r, float tune) {
  tune = tune < -1.0f ? -1.0f : (tune > 1.0f ? 1.0f : tune);
  return tune < 0.0f ? tune * r.tune_down : tune * r.tune_up;
}

inline float MapAttackMs(const Recipe& r, float attack) {
  return MapRange(r.attack_min, r.attack_max, r.attack_curve, attack);
}

// The decay in the recipe's decay unit, before Decay Scale.
inline float MapDecay(const Recipe& r, float decay) {
  return MapRange(r.decay_min, r.decay_max, r.decay_curve, decay);
}

// The base values with both knobs applied. Knob B wins where both move the
// same value.
inline void MapKnobs(const Recipe& r, float knob_a, float knob_b, float* values) {
  for (int i = 0; i < kNumValues; ++i) values[i] = r.base[i];
  const Knob* knobs[2] = {&r.knob_a, &r.knob_b};
  const float x[2] = {knob_a, knob_b};
  for (int k = 0; k < 2; ++k) {
    for (const KnobTarget& t : knobs[k]->target) {
      if (t.value >= 0 && t.value < kNumValues) {
        values[t.value] = MapRange(t.from, t.to, t.curve, x[k]);
      }
    }
  }
}

constexpr size_t CStrLen(const char* s) {
  size_t n = 0;
  while (s[n]) ++n;
  return n;
}

// ---------------------------------------------------------------------------
// The table. Every kind of source is covered. Grow it by adding rows.
// ---------------------------------------------------------------------------

#define DRMS_KNOB(axis_name, ...) Knob{axis_name, {__VA_ARGS__}}

inline constexpr Recipe kRecipes[] = {
    {"Analog Kick", SoundType::kKick, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogBass), 33.0f,
     {0.35f, 0.5f, 0.3f, 0.0f, 0, 0, 0, 0},
     DRMS_KNOB("Punch", KnobTarget{val::kAnalogBassAttackFm, 0.0f, 1.0f, 1.0f},
               KnobTarget{val::kAnalogBassSelfFm, 0.0f, 0.4f, 2.0f}),
     DRMS_KNOB("Click", KnobTarget{val::kDrumTone, 0.1f, 0.8f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 0.2f, 0.9f, 1.0f, val::kDrumDecay},

    {"Analog Snare", SoundType::kSnare, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogSnare), 51.f,
     {.5f,.5f,.5f},
     DRMS_KNOB("Snap", KnobTarget{val::kSnareSnappy,.1f,.95f,1.f}),
     DRMS_KNOB("Shell", KnobTarget{val::kDrumTone,.05f,.95f,1.f}),
     9.f, 14.f, 0.f, 16.f, 2.f, .07f, .72f, 1.f, val::kDrumDecay},

    {"Closed Hat", SoundType::kHat, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatSquare), 58.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.01f, 0.32f, 1.0f, val::kDrumDecay},

    {"Open Hat", SoundType::kOpenHat, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatSquare), 58.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.3f, 0.83f, 1.0f, val::kDrumDecay},

    {"Clap", SoundType::kClap, SourceKind::kGenerator,
     static_cast<uint8_t>(GenModel::kClap), 60.0f,
     {1100.0f, 2.0f, 10.0f, 150.0f, 4.0f, 12.0f, 0.5f, 0},
     DRMS_KNOB("Spread", KnobTarget{val::kClapSpacing, 7.0f, 14.0f, 1.0f}),
     DRMS_KNOB("Tone", KnobTarget{val::kClapFreq, 800.0f, 2000.0f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 80.0f, 500.0f, 1.0f, val::kClapTail},

    {"Cowbell", SoundType::kCowbell, SourceKind::kGenerator,
     static_cast<uint8_t>(GenModel::kCowbell), 60.0f,
     {540.0f, 800.0f, 1500.0f, 0.8f, 80.0f, 300.0f, 0.25f, 0},
     DRMS_KNOB("Tone", KnobTarget{val::kCowbellFilter, 1000.0f, 2200.0f, 1.0f}),
     DRMS_KNOB("Detune", KnobTarget{val::kCowbellFreqA, 540.0f, 360.0f, 1.0f},
               KnobTarget{val::kCowbellFreqB, 800.0f, 1240.0f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 100.0f, 800.0f, 1.0f, val::kCowbellSlow},

    {"Bronze Cymbal", SoundType::kCymbal, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatRingMod), 49.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.55f, 0.96f, 1.0f, val::kDrumDecay},

    {"Rim Shot", SoundType::kRim, SourceKind::kVoice, 10, 76.0f,
     {0.3f, 0.5f, 0.3f, 0.6f, 0.4f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Ratio", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.7f, 1.0f}),
     DRMS_KNOB("Index", KnobTarget{val::kVoiceTimbre, 0.2f, 0.8f, 1.0f},
               KnobTarget{val::kVoiceTimbreEnv, 0.2f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 18.0f, 140.0f, 2.0f, -1},

    {"Floor Tom", SoundType::kTom, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogBass), 45.0f,
     {0.2f, 0.45f, 0.0f, 0.0f, 0, 0, 0, 0},
     DRMS_KNOB("Punch", KnobTarget{val::kAnalogBassAttackFm, 0.0f, 0.5f, 1.0f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.1f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 0.15f, 0.8f, 1.0f, val::kDrumDecay},

    {"Wood Block", SoundType::kRim, SourceKind::kVoice, 20, 60.0f,
     {0.35f, 0.6f, 0.4f, 0.0f, 0.0f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Struct", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.9f, 1.0f}),
     DRMS_KNOB("Bright", KnobTarget{val::kVoiceTimbre, 0.2f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 0.02f, 0.5f, 1.0f, val::kVoiceMorph},

    {"FM Zap", SoundType::kZap, SourceKind::kVoice, 10, 48.0f,
     {0.3f, 0.5f, 0.3f, 0.6f, 0.4f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Ratio", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.7f, 1.0f}),
     DRMS_KNOB("Index", KnobTarget{val::kVoiceTimbre, 0.2f, 0.8f, 1.0f},
               KnobTarget{val::kVoiceTimbreEnv, 0.2f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 40.0f, 600.0f, 2.0f, -1},
};

#undef DRMS_KNOB

constexpr int kNumRecipes = static_cast<int>(sizeof(kRecipes) / sizeof(kRecipes[0]));

// Name and axis lengths are limits of the Tracker's list strings.
constexpr bool RecipeTextFits() {
  for (const Recipe& r : kRecipes) {
    if (CStrLen(r.name) > kMaxSoundName) return false;
    if (CStrLen(r.knob_a.axis) > kMaxAxisName) return false;
    if (CStrLen(r.knob_b.axis) > kMaxAxisName) return false;
  }
  return true;
}
static_assert(RecipeTextFits(), "sound name <= 23 characters, axis name <= 8");

}  // namespace drms

#endif  // DRMS_SOUNDS_H_
