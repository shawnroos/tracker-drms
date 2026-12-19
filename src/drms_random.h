#pragma once

#include "drms_params.h"
#include "psyn/psyn_random.h"

namespace drms::random_kit {
using T = SoundType;
using params::Field;

// CE disables audio interrupts during Randomize Patch. Build each pool in
// ROM, so selection needs one bounded draw, no retries or catalogue scan.
template<T... types>
constexpr auto Pool() {
  constexpr int count=[] {
    int n=0;
    for (const auto& r:kRecipes) if (((r.type==types) || ...)) ++n;
    return n;
  }();
  static_assert(count>0);
  std::array<int,count> ids{};
  int next=0;
  for (int i=0; i<kNumRecipes; ++i)
    if (((kRecipes[i].type==types) || ...)) ids[next++]=i;
  return ids;
}

template<T... types>
int Pick(psyn::Rng& rng) {
  static constexpr auto choices=Pool<types...>();
  return choices[rng.rangeInt(0,int(choices.size())-1)];
}

template<class Write>
void Roll(uint32_t seed,Write write) {
  psyn::Rng rng(seed);
  // Disjoint families mean nine different sounds. The normal white-key
  // pattern still works, even when rolling from a completely custom kit.
  const int sounds[]={
    Pick<T::kKick>(rng), Pick<T::kSnare>(rng), Pick<T::kHat>(rng), Pick<T::kOpenHat>(rng),
    Pick<T::kClap,T::kVocal>(rng), Pick<T::kConga,T::kCowbell,T::kShaker>(rng),
    Pick<T::kRide,T::kCymbal,T::kTexture>(rng), Pick<T::kRim,T::kClick,T::kZap>(rng),
    Pick<T::kTom,T::kPluck,T::kBell,T::kStab>(rng)
  };
  static_assert(std::size(sounds)==params::slots);
  // Share a general length across the kit. Keep the backbeat centred,
  // hats out of each other's way, and the pitched slot at home tuning.
  const float length=rng.range(.36f,.60f);
  const float spread=rng.range(.12f,.42f);
  for (int i=0; i<params::slots; ++i) {
    const bool anchor=i<2;
    const bool pitched=i==8;
    const float tune=anchor ? .12f : .23f;
    const int start=i*params::stripSize;
    for (int id=start; id<start+params::stripSize; ++id) {
      const auto& p=params::table[id];
      float value=p.initial;
      switch (p.field) {
        case Field::Sound: value=sounds[i]; break;
        case Field::KnobA: case Field::KnobB:
          value=anchor ? rng.range(.24f,.76f) : rng.range(.1f,.9f);
          break;
        case Field::Tune: value=pitched ? 0 : rng.range(-tune,tune); break;
        case Field::Decay: value=length+rng.range(-.08f,.08f); break;
        case Field::Level: value=anchor ? rng.range(.87f,1.f) : rng.range(.57f,.84f); break;
        case Field::Pan:
          if (!anchor && !pitched) value=(i%2 ? spread : -spread)*rng.range(.35f,1.f);
          break;
        default: break; // immediate attack, open filter, standard hat chokes
      }
      write(id,value);
    }
    // Don't inherit a long FX sweep from the previous slot assignment.
    const int pitch=params::pitchStart+i*std::size(params::pitch);
    const float depth=i==0 ? rng.range(2,10) : i==1 ? rng.range(1,4) : 0;
    write(pitch,1+depth/12);
    write(pitch+1,anchor ? rng.range(4,i==0 ? 19 : 9) : 12);
  }
  // Draw last so a seed still produces the same lineup and A/B settings.
  for (int s=0; s<params::slots; ++s)
    write(params::thirdStart+s,rng.range(.75f,1.25f));
  write(params::previewId,params::table[params::previewId].initial);
}
} // namespace drms::random_kit
