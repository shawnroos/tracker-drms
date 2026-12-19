#pragma once

#include "drms_params.h"
#include "psyn/psyn_plugin.h"

namespace drms::editor {
using params::Field;

// The Tracker caches rows until the player changes sections. Keep every
// selector on Kit and every dependent label on a different page.
constexpr const char* selectors[]={
  "1 C5","2 D5","3 E5","4 F5","5 G5","6 A5","7 B5","8 C6","9 Pitched"
};
constexpr const char* roles[]={
  "1 Kick","2 Snare","3 Closed Hihat","4 Open Hihat","5 Percussion Clap",
  "6 Percussion Bell","7 Cymbal","8 Percussion Rim","9 Tom"
};
static_assert(std::size(selectors)==params::slots && std::size(roles)==params::slots);

constexpr Field drumRows[]={
  Field::KnobA, Field::KnobB, Field::KnobC, Field::Tune, Field::PitchEnv, Field::PitchDecay,
  Field::Attack, Field::Decay, Field::Level, Field::Pan, Field::Filter,
  Field::DriveSend, Field::SquashSend, Field::Chokes
};
constexpr Field masters[]={
  Field::Scale, Field::Squash, Field::Drive, Field::Saturate, Field::Volume,
  Field::Touch, Field::Strokes, Field::Grip, Field::KnobMode, Field::Preview,
  Field::KitA, Field::KitB, Field::KitC
};

constexpr PsynLayoutElement Row(Field field,int slot=0) {
  return {.type=1, .reserved=0, .id=static_cast<int16_t>(params::Id(field,slot))};
}
inline constexpr auto drums=[] {
  std::array<std::array<PsynLayoutElement,std::size(drumRows)>,params::slots> pages{};
  for (int slot=0; slot<params::slots; ++slot)
    for (size_t i=0; i<std::size(drumRows); ++i) pages[slot][i]=Row(drumRows[i],slot);
  return pages;
}();
inline constexpr auto kit=[] {
  std::array<PsynLayoutElement,params::slots+std::size(masters)> rows{};
  int next=0;
  for (int slot=0; slot<params::slots; ++slot) rows[next++]=Row(Field::Sound,slot);
  for (auto field:masters) rows[next++]=Row(field);
  return rows;
}();
static_assert(params::slots*std::size(drumRows)+kit.size()==params::count);

inline int Sound(float value) {
  return std::clamp(int(value+.5f),0,kNumRecipes-1);
}

inline const char* Label(const params::Spec& spec,const Recipe& recipe) {
  switch (spec.field) {
    case Field::Sound: return selectors[spec.slot];
    case Field::KnobA: return recipe.knob_a.axis;
    case Field::KnobB: return recipe.knob_b.axis;
    case Field::KnobC: return ThirdName(recipe);
    case Field::DriveSend: return "Drive Send";
    case Field::SquashSend: return "Squash Send";
    default: return spec.name;
  }
}

// The host copies the descriptors. Don't build temporary vectors or strings:
// a random kit causes nine synchronous rebuilds with audio interrupts masked.
inline void Describe(const PsynHostApi& host,const void* patch,void* builder) {
  host.meta_set_info(builder,2,false,false,1);
  host.meta_set_param_count(builder,params::count);
  int sounds[params::slots];
  for (int slot=0; slot<params::slots; ++slot) {
    const int id=kit[slot].id;
    float value;
    sounds[slot]=patch && host.patch_get_param_value(patch,id,&value)
        ? Sound(value) : Sound(params::table[id].initial);
  }
  for (int id=0; id<params::count; ++id) {
    const auto& spec=params::table[id];
    PsynParamDesc p{};
    p.display_name=Label(spec,kRecipes[sounds[spec.slot]]);
    p.default_value=spec.initial;
    p.has_default=1;
    p.min_value=spec.low;
    p.max_value=spec.high;
    p.is_enum=spec.IsEnum();
    p.curve=spec.field==Field::PitchDecay ? 1 : 0; // exponential / linear
    p.midi_cc=0xff;
    p.invalidates_metadata=spec.field==Field::Sound;
    host.meta_set_param(builder,id,&p);
  }

  for (int slot=0; slot<params::slots; ++slot) {
    char shortName[]="Slot 1";
    shortName[5]+=slot;
    const auto& page=drums[slot];
    host.meta_add_flat_section(builder,roles[slot],shortName,page.data(),page.size());
    host.meta_add_33_section(builder,roles[slot],shortName,page.data(),9);
    host.meta_add_33_section(builder,roles[slot],shortName,page.data()+9,page.size()-9);
  }
  // CE injects Voice Sleep only into a section named "Voice" (long or
  // short). Keep the existing grid tile; the heading inside it reads Kit.
  host.meta_add_flat_section(builder,"Kit","Voice",kit.data(),kit.size());
  host.meta_add_33_section(builder,"Kit","Kit",kit.data(),9);
  host.meta_add_33_section(builder,"Kit","Master",kit.data()+9,9);
  host.meta_add_33_section(builder,"Kit","Voice",kit.data()+18,kit.size()-18);
  int i=0;
  for (const auto& macro:params::macros) {
    PsynMacroDesc desc{};
    desc.display_name=macro.name;
    desc.bipolar=macro.bipolar;
    desc.modifier_count=1;
    desc.modifiers[0].param_id=macro.target;
    desc.modifiers[0].amount=1.f;
    host.meta_set_default_macro(builder,i++,&desc);
  }
}
} // namespace drms::editor
