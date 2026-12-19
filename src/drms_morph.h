#pragma once
#include <algorithm>
#include "drms_sounds.h"

namespace drms {

// Secondary paths in model units, after each recipe's own knob curves.
// Both centre positions are exact anchors. Each side of a path has a
// separate middle point, so an effect can bloom, reverse or arrive late.
inline float Path(float x,float low,float lower,float upper,float high) {
  const float t=x*4.f;
  if(t<1) return low+t*(lower-low);
  if(t<2) return lower*(2-t);
  if(t<3) return upper*(t-2);
  return upper+(high-upper)*(t-3);
}

inline void Morph(const Recipe& r,float a,float b,float* v) {
  using T=SoundType;
  using namespace val;
  auto add=[&](int id,float delta){v[id]=std::clamp(v[id]+delta,0.f,1.f);};
  if (r.kind==SourceKind::kOriginal) {
    // Keep tuning and chord intervals fixed. Vary the attack and relative
    // resonances instead of dragging both axes along the same path.
    switch (static_cast<Original>(r.model)) {
      case Original::Membrane:
        add(kExcitation,Path(a,-.1f,-.08f,.05f,.26f));
        add(kColour,Path(b,.24f,.03f,-.11f,-.36f)); break;
      case Original::Particles:
        add(kColour,Path(a,-.4f,-.08f,.1f,.44f));
        add(kExcitation,Path(b,-.26f,-.12f,.08f,-.07f)); break;
      case Original::Metal:
        add(kExcitation,Path(a,-.12f,-.03f,.07f,.19f));
        add(kColour,Path(b,-.26f,.03f,.09f,.4f)); break;
      case Original::Contact:
        add(kExcitation,Path(a,.12f,-.08f,-.05f,.25f));
        add(kA,Path(b,-.12f,-.04f,.04f,.18f)); break;
      case Original::String:
        add(kExcitation,Path(a,.32f,.06f,-.02f,-.06f));
        add(kColour,Path(b,.4f,.23f,-.08f,-.27f)); break;
      case Original::Chord:
        add(kColour,Path(a,-.28f,-.11f,.04f,.42f));
        add(kExcitation,Path(b,-.04f,-.02f,.04f,.27f)); break;
    }
    return;
  }
  if (r.kind==SourceKind::kVoice) {
    // Do not detune a bell when the player turns up its FM index.
    const auto model=static_cast<VoiceModel>(r.model);
    if (model==VoiceModel::Speech) {
      add(kVoiceTimbre,Path(a,.19f,.03f,.07f,.22f));
      add(kVoiceMorph,Path(b,-.08f,-.06f,.025f,.11f));
    } else if (model==VoiceModel::Modal) {
      add(kVoiceTimbre,Path(a,-.25f,-.06f,.16f,.05f));
      add(kVoiceHarmonics,Path(b,.08f,-.02f,.04f,.17f));
    } else {
      float edge;
      switch(r.type) {
        case T::kBell: edge=.13f; break;
        case T::kPluck: edge=-.16f; break;
        case T::kStab: edge=.24f; break;
        case T::kZap: case T::kTexture: edge=.36f; break;
        default: edge=.19f; break;
      }
      add(kVoiceTimbre,edge*Path(a,-.75f,-.15f,.88f,.35f));
      add(kVoiceMorph,Path(b,-.24f,-.06f,.035f,.32f));
      add(kVoiceTimbreEnv,Path(b,.14f,.05f,-.08f,-.26f));
    }
    return;
  }
  switch(r.type) {
    case T::kKick:
      add(kDrumTone,Path(a,-.12f,-.03f,.04f,.29f));
      add(kAnalogBassAttackFm,Path(b,-.16f,-.12f,.02f,.18f));
      break;
    case T::kTom: case T::kConga:
      add(kDrumTone,Path(a,-.13f,.015f,.13f,.18f));
      add(kAnalogBassSelfFm,Path(b,.07f,.01f,.025f,.12f));
      break;
    case T::kSnare:
      add(kDrumTone,Path(a,-.15f,-.04f,.18f,.06f));
      add(kSnareSnappy,Path(b,.14f,.05f,-.13f,-.17f));
      break;
    case T::kClap:
      v[kClapFreq]*=1+Path(a,-.21f,-.04f,.02f,.55f);
      v[kClapQ]+=Path(b,-.55f,-.44f,.14f,1.55f);
      break;
    case T::kCowbell:
      // A moving resonance between the endpoints, without making
      // maximum detune another brightness control.
      v[kCowbellQ]+=Path(a,0,-.41f,.95f,0);
      v[kCowbellFilter]*=1+Path(b,0,.19f,-.16f,0);
      break;
    case T::kHat: case T::kOpenHat: case T::kRide: case T::kCymbal: case T::kShaker:
      add(kDrumTone,Path(a,.16f,.04f,-.11f,-.19f));
      add(kHatNoisiness,Path(b,-.25f,-.06f,.04f,.25f));
      break;
    default: break;
  }
}
} // namespace drms
