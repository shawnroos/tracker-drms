#pragma once
#include "drms_source.h"

namespace drms {

// Modifier depths belong to a strike, not to the slot. Retain them even
// when the player moves the underlying sound controls during its tail.
struct KnobOffsets {
  float a=0, b=0;
  float A(float base) const { return std::clamp(base+a,0.f,1.f); }
  float B(float base) const { return std::clamp(base+b,0.f,1.f); }
};

struct Expression {
  float touch=0, grip=0;
  bool strokes=false, morph=false;

  KnobOffsets Apply(const Recipe& recipe, StrikeInput& hit, int note, int velocity) const {
    hit.morph=morph;
    KnobOffsets offset;
    if (touch && velocity!=90) {
      const float force=touch*std::clamp((velocity-90)/30.f,-1.f,1.f);
      Respond(recipe,force,hit,offset);
    }
    if (grip && note>=60 && note<=72) ShapeGrip(recipe.type,hit,offset);
    if (strokes) Alternate(note,recipe.type,hit,offset);
    return offset;
  }

 private:
  using T=SoundType;
  static void Respond(const Recipe& recipe,float x,StrikeInput& hit,KnobOffsets& offset) {
    // Increase the onset only. Never retune the tail or multiply hit gain.
    const float hard=std::max(0.f,x);
    float bend=0;
    if (recipe.kind==SourceKind::kOriginal) {
      // Hit the skin harder without changing a chord's voicing or the
      // spacing of mechanical contacts.
      switch (recipe.type) {
        case T::kKick: offset={.32f*x,-.1f*x}; bend=4; break;
        case T::kSnare: offset={-.22f*x,.25f*x}; break;
        case T::kConga: offset={.13f*x,.38f*x}; break;
        case T::kPluck: offset={-.12f*x,-.2f*x}; break;
        case T::kShaker: offset={-.17f*x,-.16f*x}; break;
        case T::kRide: offset={.17f*x,.16f*x}; break;
        case T::kCowbell: offset={.18f*x,-.22f*x}; break;
        case T::kHat: case T::kOpenHat: offset={.22f*x,.13f*x}; break;
        case T::kBell: offset.a=-.21f*x; break;
        default: offset.b=.23f*x; break;
      }
      hit.pitch_env=std::min(48.f,hit.pitch_env+hard*bend);
      return;
    }
    switch (recipe.type) {
      case T::kKick:
        offset.b=.33f*x;
        // Low resonators build up excess energy with large pitch jumps.
        if (recipe.kind==SourceKind::kDrum) bend=recipe.home_pitch<29 ? 2.f : 9.6f;
        break;
      case T::kSnare:
        // Snappy also raises the level of the noise burst.
        offset={.22f*x,.13f*x};
        hit.decay=std::clamp(hit.decay+.12f*x,0.f,1.f);
        break;
      case T::kHat: case T::kOpenHat: case T::kShaker:
        // The steepest Tone curves otherwise cancel most of the accent.
        offset.b=(recipe.knob_b.target[0].curve>1.5f ? .2f : .42f)*x;
        hit.decay=std::clamp(hit.decay+(recipe.type==T::kHat?.34f:.2f)*x,0.f,1.f);
        break;
      case T::kClap: offset={.36f*x,.19f*x}; break;
      case T::kTom: case T::kConga:
        offset={.12f*x,.24f*x};
        bend=recipe.type==T::kTom ? 5.f : 2.f;
        break;
      case T::kRide: case T::kCymbal: offset.b=.13f*x; break;
      case T::kCowbell: offset.a=.31f*x; break; // Keep oscillator detune fixed.
      case T::kVocal: offset={.065f*x,.12f*x}; break;
      case T::kBell: case T::kPluck: offset.b=.18f*x; break;
      case T::kRim: case T::kClick: case T::kTexture:
      case T::kZap: case T::kStab: offset.b=.24f*x; break;
    }
    hit.pitch_env=std::min(48.f,hit.pitch_env+hard*bend);
  }

  void ShapeGrip(T type,StrikeInput& hit,KnobOffsets& offset) const {
    float depth;
    switch (type) {
      case T::kHat: case T::kOpenHat: case T::kShaker: depth=.65f; break;
      case T::kClap: offset.a+=.38f*grip; depth=.42f; break;
      case T::kSnare: depth=.45f; break;
      case T::kCymbal: case T::kRide: depth=.34f; break;
      default: return;
    }
    hit.decay_scale*=1.f+depth*grip;
  }

  // Chromatic neighbours remain the same lane, with the same sends and chokes.
  static void Alternate(int note,T type,StrikeInput& hit,KnobOffsets& offset) {
    switch (note) {
      case 61: hit.decay_scale*=.32f; offset.b-=.25f; break;
      case 63:
        hit.pitch_offset+=7.f;
        hit.decay_scale*=.65f;
        offset.a+=.27f;
        offset.b+=.4f;
        break;
      case 66: hit.decay_scale*=.17f; offset.b-=.23f; break;
      case 68:
        if (type==T::kClap) hit.flam=true;
        else { offset.b+=.25f; hit.decay_scale*=1.4f; }
        break;
      case 70: hit.decay_scale*=.25f; offset.a-=.18f; break;
    }
  }
};

} // namespace drms
