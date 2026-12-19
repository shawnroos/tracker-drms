#pragma once

#include "drms_morph.h"

namespace drms {

// One gesture per physical model, independent of the current A/B position.
// Spare value slots are local to a model, just like the other targets.
namespace val {
constexpr int kBody = 5, kRattle = 5, kMetal = 5;
constexpr int kStrum = 5;
// FM and Modal do not use a Morph envelope. Reuse that slot for their
// extra excitation path. Speech retains its normal envelope.
constexpr int kExciter = kVoiceMorphEnv;
}

enum class Character {
  Weight, Hollow, Rattle, Metal, Crowd, Ring, Feedback, Accent, Mallet,
  Shell, Tension, Fill, Alloy, Surface, Strum, Unsupported
};

constexpr Character Third(const Recipe& r) {
  using C=Character;
  switch (r.kind) {
    case SourceKind::kDrum:
      switch (static_cast<DrumModel>(r.model)) {
        case DrumModel::kAnalogBass: return r.type==SoundType::kKick ? C::Weight : C::Hollow;
        case DrumModel::kAnalogSnare: return C::Rattle;
        case DrumModel::kHatSquare: case DrumModel::kHatRingMod: return C::Metal;
        default: return C::Unsupported;
      }
    case SourceKind::kGenerator:
      switch (static_cast<GenModel>(r.model)) {
        case GenModel::kClap: return C::Crowd;
        case GenModel::kCowbell: return C::Ring;
      }
      break;
    case SourceKind::kVoice:
      switch (static_cast<VoiceModel>(r.model)) {
        case VoiceModel::Speech: return C::Accent;
        case VoiceModel::Modal: return C::Mallet;
        case VoiceModel::FM: return C::Feedback;
      }
      break;
    case SourceKind::kOriginal:
      switch (static_cast<Original>(r.model)) {
        case Original::Membrane: return r.type==SoundType::kKick ? C::Shell : C::Tension;
        case Original::Particles: return C::Fill;
        case Original::Metal: return C::Alloy;
        case Original::Contact: return C::Surface;
        case Original::String: return C::Tension;
        case Original::Chord: return C::Strum;
      }
  }
  return C::Unsupported;
}

// Do not let new models inherit another model's value-slot assignments.
// Only speech owns the morph envelope; FM and Modal repurpose it.
static_assert([] {
  for (const auto& r:kRecipes) {
    if (Third(r)==Character::Unsupported) return false;
    if (r.kind!=SourceKind::kVoice || Third(r)==Character::Accent) continue;
    if (r.base[val::kExciter]!=0 || r.decay_target==val::kExciter) return false;
    for (const Knob* knob:{&r.knob_a,&r.knob_b})
      for (const auto& target:knob->target)
        if (target.value==val::kExciter) return false;
  }
  return true;
}(), "Missing third control or overlapping exciter slot");

constexpr const char* ThirdName(const Recipe& r) {
  constexpr const char* names[]={"Weight","Hollow","Rattle","Metal","Crowd","Ring",
    "Feedback","Accent","Mallet","Shell","Tension","Fill","Alloy","Surface","Strum","Unsupported"};
  static_assert(std::size(names)==static_cast<int>(Character::Unsupported)+1);
  return names[static_cast<int>(Third(r))];
}

// Apply after Morph. Zero displacement must never touch a designed value.
// Classic is linear on each side; Morph gives each side its own knee.
inline void Characterize(const Recipe& r,float c,bool morph,float* v) {
  if (c==.5f) return;
  using C=Character;
  using namespace val;
  const float x=morph ? Path(c,-1,-.62f,.36f,1) : 2*c-1;
  const float y=morph ? Path(c,-1,-.23f,.71f,1) : x;
  switch (Third(r)) {
    case C::Unsupported: break; // rejected for every catalogue entry above
    case C::Weight: case C::Hollow: v[kBody]=x; break;
    case C::Rattle:
      v[kRattle]=x;
      // With the wires completely muted, pick up a little sympathetic buzz.
      v[kSnareSnappy]+=std::max(0.f,.16f-v[kSnareSnappy])*__builtin_fabsf(y);
      break;
    case C::Metal: v[kMetal]=x; break;
    case C::Crowd:
      // Fewer hands on the left, then a denser cluster with a diffuse tail.
      v[kClapBursts]+=x*(x<0 ? v[kClapBursts]-1 : 7-v[kClapBursts]);
      v[kClapBurstDecay]*=1+.35f*y;
      v[kClapTailLevel]*=1+.53f*x;
      v[kClapQ]*=1+.54f*y;
      break;
    case C::Ring:
      v[kCowbellKnee]*=1+.78f*x;
      v[kCowbellFast]*=1+.67f*y;
      v[kCowbellQ]*=1+.51f*x;
      break;
    case C::Feedback: {
      // Negative phase feedback and positive operator feedback are distinct.
      const float base=v[kVoiceMorph];
      const float range=x<0 ? .7f : .9f;
      v[kVoiceMorph]=base+range*x*(x<0 ? base : 1-base);
      v[kExciter]=range*y;
      break;
    }
    case C::Accent:
      // Articulate the start of the vowel, without switching speech banks.
      v[kVoiceHarmonics]-=.035f*std::max(0.f,x);
      v[kVoiceTimbreEnv]+=.5f*x;
      v[kVoiceMorphEnv]=.65f*y;
      v[kVoiceLpgDecay]=.5f-.23f*y;
      break;
    case C::Mallet:
      v[kExciter]=x;
      v[kVoiceTimbreEnv]=.39f*y;
      break;
    case C::Shell:
      v[kStructure]*=1-.37f*x;
      v[kColour]=std::clamp(v[kColour]-.44f*y,0.f,1.f);
      break;
    case C::Tension:
      if (r.model==static_cast<int>(Original::String)) {
        // Stretch the upper partials but leave the fundamental alone.
        v[kStructure]+=x*(x<0 ? .006f : .014f);
        v[kExcitation]*=1+.91f*y;
        v[kColour]=std::clamp(v[kColour]+.36f*x,0.f,1.f);
      } else {
        const float range=r.type==SoundType::kSnare && x<0 ? .8f : 1.f;
        v[kStructure]*=1+.36f*range*x;
        if (r.type==SoundType::kSnare) v[kExcitation]*=1-.28f*range*x;
        v[kColour]=std::clamp(v[kColour]+.46f*range*y,0.f,1.f);
      }
      break;
    case C::Fill:
      v[kStructure]*=1-x*(x<0 ? 1.6f : .42f);
      v[kExcitation]*=1+(y<0 ? .29f : .174f)*y;
      v[kColour]=std::clamp(v[kColour]+(y<0 ? .42f : .252f)*y,0.f,1.f);
      break;
    case C::Alloy:
      v[kStructure]*=1+.34f*x;
      v[kColour]=std::clamp(v[kColour]+.5f*y,0.f,1.f);
      v[kExcitation]*=1+.48f*y;
      break;
    case C::Surface:
      v[kExcitation]*=1+.46f*x;
      v[kColour]=std::clamp(v[kColour]-.5f*x,0.f,1.f);
      v[kStructure]*=1+(r.type==SoundType::kZap ? .51f : .26f)*y;
      break;
    case C::Strum:
      v[kStrum]=x;
      v[kExcitation]*=1+.55f*y;
      break;
  }
}
} // namespace drms
