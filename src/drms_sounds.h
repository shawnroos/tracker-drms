// DRMS sound recipes.
//
// A recipe is one row of the sound table. It says which source plays the
// sound, the fixed starting values, what the first two character knobs move, and how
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

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace drms {

enum class SourceKind : uint8_t {
  kDrum,       // a Plaits drum class called directly
  kVoice,      // supported plaits::Voice engines, indexed by VoiceModel
  kGenerator,  // the clap or cowbell generator in drms_gen.h
  kOriginal,   // DRMS models in drms_original.h
};

enum class DrumModel : uint8_t {
  kAnalogBass,
  kSyntheticBass,
  kAnalogSnare,
  kSyntheticSnare,
  kHatSquare,   // 808 six-square hat
  kHatRingMod,  // ring-modulated hat with two-stage envelope
};

enum class Original : uint8_t { Membrane, Particles, Metal, Contact, String, Chord };
enum class GenModel : uint8_t { kClap, kCowbell };
enum class VoiceModel : uint8_t { FM=10, Speech=15, Modal=20 };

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
enum OriginalControl : int8_t { kA, kB, kStructure, kExcitation, kColour };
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
  kClapBursts,     // 1..7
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
  uint8_t model;       // DrumModel, VoiceModel, GenModel or Original, selected by kind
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

  constexpr bool IsClapGenerator() const {
    return kind==SourceKind::kGenerator && model==static_cast<uint8_t>(GenModel::kClap);
  }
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

namespace seed {
inline constexpr Recipe AnalogKick{"Analog Kick", SoundType::kKick, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogBass), 33.0f,
     {0.35f, 0.5f, 0.3f, 0.0f, 0, 0, 0, 0},
     DRMS_KNOB("Punch", KnobTarget{val::kAnalogBassAttackFm, 0.0f, 1.0f, 1.0f},
               KnobTarget{val::kAnalogBassSelfFm, 0.0f, 0.4f, 2.0f}),
     DRMS_KNOB("Click", KnobTarget{val::kDrumTone, 0.1f, 0.8f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 0.2f, 0.9f, 1.0f, val::kDrumDecay};

inline constexpr Recipe AnalogSnare{"Analog Snare", SoundType::kSnare, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogSnare), 51.f,
     {.5f,.5f,.5f},
     DRMS_KNOB("Snap", KnobTarget{val::kSnareSnappy,.1f,.95f,1.f}),
     DRMS_KNOB("Shell", KnobTarget{val::kDrumTone,.05f,.95f,1.f}),
     9.f, 14.f, 0.f, 16.f, 2.f, .07f, .72f, 1.f, val::kDrumDecay};

inline constexpr Recipe ClosedHat{"Closed Hat", SoundType::kHat, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatSquare), 58.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.01f, 0.32f, 1.0f, val::kDrumDecay};

inline constexpr Recipe OpenHat{"Open Hat", SoundType::kOpenHat, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatSquare), 58.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.3f, 0.83f, 1.0f, val::kDrumDecay};

inline constexpr Recipe Clap{"Clap", SoundType::kClap, SourceKind::kGenerator,
     static_cast<uint8_t>(GenModel::kClap), 60.0f,
     {1100.0f, 2.0f, 10.0f, 150.0f, 4.0f, 12.0f, 0.5f, 0},
     DRMS_KNOB("Spread", KnobTarget{val::kClapSpacing, 7.0f, 14.0f, 1.0f}),
     DRMS_KNOB("Tone", KnobTarget{val::kClapFreq, 800.0f, 2000.0f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 80.0f, 500.0f, 1.0f, val::kClapTail};

inline constexpr Recipe Cowbell{"Cowbell", SoundType::kCowbell, SourceKind::kGenerator,
     static_cast<uint8_t>(GenModel::kCowbell), 60.0f,
     {540.0f, 800.0f, 1500.0f, 0.8f, 80.0f, 300.0f, 0.25f, 0},
     DRMS_KNOB("Tone", KnobTarget{val::kCowbellFilter, 1000.0f, 2200.0f, 1.0f}),
     DRMS_KNOB("Detune", KnobTarget{val::kCowbellFreqA, 540.0f, 360.0f, 1.0f},
               KnobTarget{val::kCowbellFreqB, 800.0f, 1240.0f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 100.0f, 800.0f, 1.0f, val::kCowbellSlow};

inline constexpr Recipe BronzeCymbal{"Bronze Cymbal", SoundType::kCymbal, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kHatRingMod), 49.0f,
     {0.6f, 0.3f, 0.2f, 0, 0, 0, 0, 0},
     DRMS_KNOB("Noise", KnobTarget{val::kHatNoisiness, 0.03f, 1.0f, 0.5f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.3f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 10.0f, 2.0f, 0.55f, 0.96f, 1.0f, val::kDrumDecay};

inline constexpr Recipe RimShot{"Rim Shot", SoundType::kRim, SourceKind::kVoice, static_cast<uint8_t>(VoiceModel::FM), 76.0f,
     {0.3f, 0.5f, 0.3f, 0.6f, 0.4f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Ratio", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.7f, 1.0f}),
     DRMS_KNOB("Index", KnobTarget{val::kVoiceTimbre, 0.2f, 0.8f, 1.0f},
               KnobTarget{val::kVoiceTimbreEnv, 0.2f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 18.0f, 140.0f, 2.0f, -1};

inline constexpr Recipe FloorTom{"Floor Tom", SoundType::kTom, SourceKind::kDrum,
     static_cast<uint8_t>(DrumModel::kAnalogBass), 45.0f,
     {0.2f, 0.45f, 0.0f, 0.0f, 0, 0, 0, 0},
     DRMS_KNOB("Punch", KnobTarget{val::kAnalogBassAttackFm, 0.0f, 0.5f, 1.0f}),
     DRMS_KNOB("Tone", KnobTarget{val::kDrumTone, 0.1f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 20.0f, 2.0f, 0.15f, 0.8f, 1.0f, val::kDrumDecay};

inline constexpr Recipe WoodBlock{"Wood Block", SoundType::kRim, SourceKind::kVoice, static_cast<uint8_t>(VoiceModel::Modal), 60.0f,
     {0.35f, 0.6f, 0.4f, 0.0f, 0.0f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Struct", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.9f, 1.0f}),
     DRMS_KNOB("Bright", KnobTarget{val::kVoiceTimbre, 0.2f, 0.9f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 0.02f, 0.5f, 1.0f, val::kVoiceMorph};

inline constexpr Recipe FmZap{"FM Zap", SoundType::kZap, SourceKind::kVoice, static_cast<uint8_t>(VoiceModel::FM), 48.0f,
     {0.3f, 0.5f, 0.3f, 0.6f, 0.4f, 0.0f, 0.5f, 0.5f},
     DRMS_KNOB("Ratio", KnobTarget{val::kVoiceHarmonics, 0.1f, 0.7f, 1.0f}),
     DRMS_KNOB("Index", KnobTarget{val::kVoiceTimbre, 0.2f, 0.8f, 1.0f},
               KnobTarget{val::kVoiceTimbreEnv, 0.2f, 0.7f, 1.0f}),
     12.0f, 12.0f, 0.0f, 30.0f, 2.0f, 40.0f, 600.0f, 2.0f, -1};
} // namespace seed

#undef DRMS_KNOB

namespace sounds {
using T = SoundType;

// Variations keep the playing technique of a seed but reshape its axes,
// tuning and decay. The table below is evaluated entirely at compile time.
constexpr Recipe Variation(Recipe r, const char* name, T type, float pitch,
                           float length, float shape, float color) {
  for(int i=0;i<=kMaxSoundName;++i) {
    r.name[i]=name[i];
    if(!name[i]) break;
  }
  r.type=type;
  r.home_pitch=pitch;
  r.decay_min*=length;
  r.decay_max=std::min(r.decay_max*length,r.kind==SourceKind::kGenerator ||
                       r.decay_target<0 ? 2400.f : .98f);
  r.attack_max*=length;
  for(auto& t:r.knob_a.target) t.curve*=shape;
  for(auto& t:r.knob_b.target) t.curve*=color;
  return r;
}

constexpr Recipe Clap(const char* name, T type, float pitch, float length,
                      float shape, float color) {
  Recipe r=Variation(seed::Clap,name,type,pitch,length,shape,color);
  r.base[val::kClapBursts]=shape<.8f ? 2 : shape<1.2f ? 3 : 4;
  r.base[val::kClapBurstDecay]=6+5*color;
  return r;
}

constexpr Recipe Cowbell(const char* name, T type, float pitch, float length,
                         float shape, float color) {
  Recipe r=Variation(seed::Cowbell,name,type,pitch,length,shape,color);
  const float ratio=pitch/seed::Cowbell.home_pitch;
  for(auto& target:r.knob_b.target) {
    target.from*=ratio;
    target.to*=ratio;
  }
  return r;
}

constexpr Recipe Tone(const char* name,T type,float pitch,float ms,
                      float ratio,float index,float drop,float sweep) {
  Recipe r=Variation(seed::FmZap,name,type,pitch,ms/180,ratio,index);
  r.base[val::kVoicePitchEnv]=drop;
  r.base[val::kVoiceMorph]=sweep;
  r.knob_b.target[1].to=sweep;
  r.tune_down=type==T::kBell ? 24 : 12;
  return r;
}

constexpr Recipe Vowel(const char* name,float pitch,float length,float bank,float bend) {
  Recipe r=Variation(seed::FmZap,name,T::kVocal,pitch,length,1,1);
  r.model=static_cast<uint8_t>(VoiceModel::Speech);
  r.base[val::kVoiceHarmonics]=bank;
  r.base[val::kVoicePitchEnv]=bend;
  r.knob_a=Knob{"Mouth",{{val::kVoiceMorph,.04f,.96f,1}}};
  r.knob_b=Knob{"Throat",{{val::kVoiceTimbre,.08f,.92f,1}}};
  return r;
}

// Original models share an amplitude envelope in milliseconds. Structure
// sets mode spacing, impact rate or chord quality; excitation sets the
// strength of the noisy attack. Both remain available to Morph.
struct Axis {
  const char* name;
  float curve = 1;
};

constexpr Recipe OriginalSound(const char* name, T type, Original model, float pitch,
                               float ms, Axis a, Axis b, float structure, float excitation) {
  Recipe r{};
  for (int i=0; name[i]; ++i) r.name[i]=name[i];
  r.type=type;
  r.kind=SourceKind::kOriginal;
  r.model=static_cast<uint8_t>(model);
  r.home_pitch=pitch;
  r.base[val::kStructure]=structure;
  r.base[val::kExcitation]=excitation;
  r.base[val::kColour]=.5f;
  auto axis=[](Axis x,int8_t index) {
    Knob knob{};
    for (int i=0; x.name[i]; ++i) knob.axis[i]=x.name[i];
    knob.target[0]={index,0,1,x.curve};
    return knob;
  };
  r.knob_a=axis(a,val::kA);
  r.knob_b=axis(b,val::kB);
  r.tune_down=type==T::kPluck ? 24 : 12;
  r.tune_up=12;
  r.attack_max=std::min(ms*.32f,90.f);
  r.attack_curve=2;
  r.decay_min=ms*.15f;
  r.decay_max=ms*1.85f;
  r.decay_curve=1;
  r.decay_target=-1;
  return r;
}

inline constexpr Recipe kRecipes[] = {
  seed::AnalogKick,seed::AnalogSnare,seed::ClosedHat,seed::OpenHat,
  seed::Clap,seed::Cowbell,seed::BronzeCymbal,seed::RimShot,seed::FloorTom,
  seed::WoodBlock,seed::FmZap,

  Variation(seed::AnalogKick,"Warehouse",T::kKick,29,1.2,.6,.55),
  Variation(seed::AnalogKick,"Paper Kick",T::kKick,43,.45,2,1.8),
  Variation(seed::AnalogKick,"Subway",T::kKick,24,1.45,2.3,2.1),
  Variation(seed::AnalogKick,"Rubber Boot",T::kKick,38,.8,.45,1.6),
  Variation(seed::AnalogKick,"Dry Six",T::kKick,35,.53,1.55,.7),
  Variation(seed::AnalogKick,"Nine Punch",T::kKick,31,1,.36,.4),
  Variation(seed::AnalogKick,"Tight Room",T::kKick,40,.65,.8,2.2),
  Tone("Laser Kick",T::kKick,31,290,2,2,.87,.32),

  Variation(seed::AnalogSnare,"Wire Snare",T::kSnare,55,1.15,.4,1.8),
  Variation(seed::AnalogSnare,"Tin Snare",T::kSnare,61,.6,2.4,.5),
  Variation(seed::AnalogSnare,"March",T::kSnare,49,.85,2.1,1.8),
  Variation(seed::AnalogSnare,"Brush",T::kSnare,47,1.06,.65,1.4),
  Variation(seed::AnalogSnare,"Nine Snare",T::kSnare,53,.68,.87,1.2),
  Variation(seed::AnalogSnare,"Six Snare",T::kSnare,57,.52,1.25,1.6),
  Clap("Double Slap",T::kClap,60,.65,.6,1.9),
  Clap("Bleachers",T::kClap,60,1.7,1.65,.6),
  Clap("Palm",T::kClap,60,.45,1.15,.4),
  Clap("Tile Room",T::kClap,60,1.2,.85,2),
  Clap("Snap Back",T::kClap,60,.55,2.2,1.2),
  Tone("Clave",T::kRim,82,55,2,1.6,.07,.5),
  Tone("Cross Stick",T::kRim,68,72,1.8,2.5,.31,.1),
  Tone("Plywood",T::kRim,63,95,.6,.85,.15,.4),

  Variation(seed::ClosedHat,"Nine Tick",T::kHat,64,.72,.6,.55),
  Variation(seed::ClosedHat,"Six Tick",T::kHat,53,.88,1.6,1.7),
  Variation(seed::ClosedHat,"Pin Hat",T::kHat,73,.52,.48,.8),
  Variation(seed::ClosedHat,"Dust Hat",T::kHat,44,1.3,.85,2.3),
  Variation(seed::ClosedHat,"Glass Hat",T::kHat,69,1.5,1.55,.45),
  Variation(seed::OpenHat,"Nine Open",T::kOpenHat,62,1.1,.62,.6),
  Variation(seed::OpenHat,"Six Open",T::kOpenHat,51,.87,1.65,1.8),
  Variation(seed::OpenHat,"Steam",T::kOpenHat,45,1.32,.45,2.2),
  Variation(seed::OpenHat,"Loose Pedal",T::kOpenHat,67,.76,1.8,.8),
  Variation(seed::BronzeCymbal,"Crash",T::kCymbal,45,1.1,.7,.45),
  Variation(seed::BronzeCymbal,"China",T::kCymbal,56,.88,1.45,1.7),
  Variation(seed::BronzeCymbal,"Splash",T::kCymbal,68,.69,1.3,.5),
  Variation(seed::BronzeCymbal,"Trash Lid",T::kCymbal,37,.78,.5,2),
  Variation(seed::BronzeCymbal,"Sand Ride",T::kRide,54,1.3,.5,1.2),
  Variation(seed::BronzeCymbal,"Steel Ride",T::kRide,66,1.2,1.8,.6),
  Variation(seed::BronzeCymbal,"Flat Ride",T::kRide,59,.72,1.9,1.85),
  Variation(seed::BronzeCymbal,"Dark Ride",T::kRide,41,1.2,1.1,2.5),

  Variation(seed::FloorTom,"Rack Tom",T::kTom,53,.83,.7,.6),
  Variation(seed::FloorTom,"Deep Tom",T::kTom,39,1.2,2,1.6),
  Variation(seed::FloorTom,"Skin Tom",T::kTom,49,.6,.38,.9),
  Variation(seed::FloorTom,"Six Tom",T::kTom,46,.7,2.4,2.3),
  Variation(seed::FloorTom,"Nine Tom",T::kTom,50,1.1,.44,.52),
  Variation(seed::FloorTom,"Low Conga",T::kConga,54,.71,1.4,.4),
  Variation(seed::FloorTom,"High Conga",T::kConga,62,.6,.7,.65),
  Variation(seed::FloorTom,"Bongo",T::kConga,68,.48,.6,.35),
  Variation(seed::FloorTom,"Tabla",T::kConga,59,1.15,.4,1.2),
  Variation(seed::FloorTom,"Muted Palm",T::kConga,57,.33,2,.55),

  Tone("Temple Bell",T::kBell,67,620,.7,1.8,0,.25),
  Tone("Door Chime",T::kBell,76,410,2.4,2,0,.6),
  Tone("Gamelan",T::kBell,57,500,.55,.8,.05,.3),
  Tone("Glass Bowl",T::kBell,87,310,1.6,2.6,0,.15),
  Tone("Iron Bell",T::kBell,50,700,.33,.6,.02,.74),
  Cowbell("Rail Bell",T::kCowbell,45,1.6,2,.45),
  Cowbell("Agogo",T::kCowbell,82,.8,.6,1.85),
  Cowbell("Small Block",T::kCowbell,71,.44,.35,2.4),
  Cowbell("Truck Bell",T::kCowbell,34,1.3,1.45,.85),
  Tone("Thumb Piano",T::kPluck,65,245,2.1,1.9,.04,.2),
  Tone("Wire Pluck",T::kPluck,54,190,.8,.65,.15,.8),
  Tone("Rubber Band",T::kPluck,42,160,2.2,1.7,.44,.35),
  Tone("Bamboo",T::kPluck,72,100,1.7,2.7,.12,.12),
  Tone("Muted String",T::kPluck,59,80,2.4,1.8,.1,.3),

  Tone("Relay",T::kClick,88,23,.8,.55,.2,.6),
  Tone("Needle",T::kClick,97,16,1.3,2.1,.67,.25),
  Tone("Typewriter",T::kClick,62,32,.52,.76,.13,.2),
  Tone("Socket",T::kClick,75,27,2.3,1.5,.32,.88),
  Tone("Ricochet",T::kZap,60,215,.65,.7,.98,.48),
  Tone("Arcade",T::kZap,70,135,2.1,1.7,.75,.2),
  Tone("Meteor",T::kZap,38,470,1.6,.53,1,.7),
  Tone("Blip",T::kZap,81,50,2,2.25,.5,.3),
  Variation(seed::ClosedHat,"Egg",T::kShaker,47,1.16,.35,.9),
  Variation(seed::ClosedHat,"Rice",T::kShaker,60,.9,.5,1.85),
  Variation(seed::ClosedHat,"Seeds",T::kShaker,38,1.45,.58,1.45),
  Variation(seed::ClosedHat,"Cabasa",T::kShaker,76,.82,.35,.48),
  Tone("Rust",T::kTexture,29,550,.35,.4,.17,.9),
  Tone("Glitch",T::kTexture,82,73,.46,.38,.87,.12),
  Tone("Gravel",T::kTexture,37,255,.52,.44,.53,.72),
  Tone("Ice Sheet",T::kTexture,93,440,.68,.51,.12,.18),
  Vowel("Yah",52,.8,.1,.25),
  Vowel("Huh",45,.53,.25,.32),
  Vowel("Eep",73,.42,.18,.52),
  Vowel("Oh",59,1.5,.32,.07),
  Tone("Brass Stab",T::kStab,51,210,1.7,.55,.03,.6),
  Tone("Organ Cut",T::kStab,63,335,2.1,1.35,0,.77),
  Tone("Rave Stab",T::kStab,56,170,.7,.42,.08,.66),
  Tone("Funk Hit",T::kStab,48,130,1.3,.74,.1,.25),
  Tone("Alarm",T::kStab,78,240,.36,.7,.21,.84),
  Tone("Bass Chop",T::kStab,33,190,1.9,.63,.06,.42),

  // IDs 100–141. Preserve the previous Sound values in saved patches.
  OriginalSound("Felt Kick",T::kKick,Original::Membrane,36,390,{"Beater",1.4},{"Pillow",.8},2.05,.30),
  OriginalSound("Suitcase",T::kKick,Original::Membrane,42,255,{"Beater",.72},{"Pillow",1.3},2.72,.52),
  OriginalSound("Big Skin",T::kKick,Original::Membrane,29,720,{"Beater",2},{"Pillow",1.7},1.56,.18),
  OriginalSound("Tea Towel",T::kSnare,Original::Membrane,49,320,{"Cloth",.65},{"Wires",1.2},1.59,.62),
  OriginalSound("Piccolo",T::kSnare,Original::Membrane,64,235,{"Cloth",1.55},{"Wires",.85},1.84,.82),
  OriginalSound("Field Drum",T::kSnare,Original::Membrane,52,555,{"Cloth",1.8},{"Wires",.65},2.14,.54),
  OriginalSound("Concert Tom",T::kTom,Original::Membrane,46,740,{"Spot",.9},{"Shell",1.2},1.59,.24),
  OriginalSound("Rotary Tom",T::kTom,Original::Membrane,58,445,{"Spot",1.4},{"Shell",.6},1.92,.37),
  OriginalSound("Heel Toe",T::kConga,Original::Membrane,57,360,{"Palm",.8},{"Edge",1.3},1.51,.51),
  OriginalSound("Clay Pot",T::kConga,Original::Membrane,43,530,{"Palm",1.4},{"Edge",.65},2.63,.28),

  OriginalSound("Seed Pod",T::kShaker,Original::Particles,82,310,{"Grain",1.2},{"Throw",.9},1,.75),
  OriginalSound("Sand Tube",T::kShaker,Original::Particles,96,525,{"Grain",1.5},{"Throw",1.45},.27,.95),
  OriginalSound("Pebbles",T::kShaker,Original::Particles,71,440,{"Grain",.7},{"Throw",.7},2.6,.46),
  OriginalSound("Jingle Hat",T::kOpenHat,Original::Particles,98,580,{"Pairs",1.1},{"Swing",.85},1.1,.42),
  OriginalSound("Anklets",T::kOpenHat,Original::Particles,87,820,{"Pairs",.6},{"Swing",1.4},1.9,.26),
  OriginalSound("Coin Hat",T::kHat,Original::Particles,105,162,{"Pairs",1.3},{"Swing",1.2},.52,.59),
  OriginalSound("Zip Tie",T::kTexture,Original::Particles,84,430,{"Teeth",.82},{"Pull",1},1.55,.34),
  OriginalSound("Wash Board",T::kTexture,Original::Particles,67,650,{"Teeth",1.4},{"Pull",.68},2.35,.66),

  OriginalSound("Bell & Bow",T::kRide,Original::Metal,83,1290,{"Position",.88},{"Wash",1.3},1.47,.35),
  OriginalSound("Dry Dome",T::kRide,Original::Metal,91,850,{"Position",1.65},{"Wash",1.7},1.84,.19),
  OriginalSound("Rivet Crash",T::kCymbal,Original::Metal,78,1570,{"Rivets",.8},{"Drag",.9},1.39,.73),
  OriginalSound("Chain Splash",T::kCymbal,Original::Metal,96,750,{"Rivets",1.35},{"Drag",1.6},1.73,.58),
  OriginalSound("Bowed Glass",T::kBell,Original::Metal,74,1650,{"Rub",.65},{"Beating",1.2},2.68,.14),
  OriginalSound("Wine Stem",T::kBell,Original::Metal,87,1080,{"Rub",1.5},{"Beating",.75},3.24,.26),
  OriginalSound("Cencerro",T::kCowbell,Original::Metal,71,520,{"Lip",1.1},{"Palm",.85},1.63,.29),
  OriginalSound("Spring Drop",T::kZap,Original::Metal,56,940,{"Coil",.86},{"Catch",1.1},2.27,.27),

  OriginalSound("Finger Snap",T::kClap,Original::Contact,76,156,{"Cup",1.2},{"Nail",.92},1.82,.73),
  OriginalSound("Knuckle",T::kClap,Original::Contact,62,207,{"Cup",.8},{"Nail",1.4},2.54,.45),
  OriginalSound("Stick Tip",T::kHat,Original::Contact,94,115,{"Tip",.72},{"Gap",1.35},2.05,.81),
  OriginalSound("Hoop Knock",T::kRim,Original::Contact,75,188,{"Wood",1.15},{"Bounce",.86},2.89,.26),
  OriginalSound("Latch",T::kClick,Original::Contact,87,139,{"Travel",1},{"Weight",.72},1.47,.58),
  OriginalSound("Tss Kah",T::kVocal,Original::Contact,82,322,{"Tongue",1.35},{"Air",.8},2.7,.93),
  OriginalSound("Chiff",T::kVocal,Original::Contact,91,495,{"Tongue",.7},{"Air",1.6},1.97,.72),
  OriginalSound("Bubble",T::kZap,Original::Contact,60,227,{"Lift",.7},{"Pop",1.2},2.1,.3),

  OriginalSound("Palm Bass",T::kPluck,Original::String,40,660,{"Pick",1.15},{"Mute",.82},.0002,.19),
  OriginalSound("Gut String",T::kPluck,Original::String,53,930,{"Pick",1.6},{"Mute",1.5},.0006,.11),
  OriginalSound("Music Box",T::kPluck,Original::String,79,1170,{"Pick",.64},{"Mute",1.8},.006,.065),
  OriginalSound("Spring Wire",T::kPluck,Original::String,63,480,{"Pick",.86},{"Mute",1.15},.016,.34),
  // Third interval in semitones. The other notes open around this interval.
  OriginalSound("Dub Chord",T::kStab,Original::Chord,52,535,{"Voicing",1},{"Shade",1.25},3,.14),
  OriginalSound("Sun Porch",T::kStab,Original::Chord,60,815,{"Voicing",.72},{"Shade",1.55},4,.045),
  OriginalSound("Suspended",T::kStab,Original::Chord,55,430,{"Voicing",1.4},{"Shade",.76},5,.07),
  OriginalSound("Cold Steps",T::kStab,Original::Chord,49,310,{"Voicing",.88},{"Shade",.58},2,.26),
};
} // namespace sounds
using sounds::kRecipes;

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
