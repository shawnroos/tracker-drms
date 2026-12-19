#pragma once
#include <array>
#include "drms_kit.h"
#include "grooves.h"

namespace drms::params {
enum class Field {
  Sound, KnobA, KnobB, Tune, Attack, Decay, Level, Pan, Filter, Chokes,
  Scale, Squash, Drive, Volume, SquashSend, DriveSend, PitchEnv, PitchDecay, Preview, Strokes, Touch, Grip,
  KnobMode, Saturate, KnobC, KitA, KitB, KitC
};

struct Spec {
  Field field;
  const char* name;
  float initial;
  float low = 0, high = 1;
  int slot = 0;
  bool IsEnum() const { return field == Field::Sound || field == Field::Chokes ||
                               field == Field::Preview || field == Field::Strokes ||
                               field == Field::KnobMode; }
};

// These positions are saved in patches. Append new IDs; never reorder them.
inline constexpr int slots = std::tuple_size_v<SlotBlock>;
inline constexpr Spec strip[] = {
  {Field::Sound,"Sound",0,0,kNumRecipes-1},
  {Field::KnobA,"Knob A",.5f}, {Field::KnobB,"Knob B",.5f},
  {Field::Tune,"Tune",0,-1}, {Field::Attack,"Attack",0},
  {Field::Decay,"Decay",.5f}, {Field::Level,"Level",1},
  {Field::Pan,"Pan",0,-1}, {Field::Filter,"Filter",.5f},
  {Field::Chokes,"Chokes",0,0,slots}
};
inline constexpr Spec master[] = {
  {Field::Scale,"Decay Scale",.5f}, {Field::Squash,"Squash",0},
  {Field::Drive,"Drive",0}, {Field::Volume,"Volume",.5f}
};
inline constexpr Spec sends[] = {
  {Field::SquashSend,"Squash",1}, {Field::DriveSend,"Drive",1}
};
inline constexpr int stripSize = std::size(strip);
inline constexpr int voiceStart = slots * stripSize;
inline constexpr int sendStart = voiceStart + std::size(master);
// 0.1 files put Voice Sleep at 112. One means unison; zero is outside
// the new range and CE restores the default. Each further unit is an octave.
inline constexpr Spec pitch[] = {
  {Field::PitchEnv,"Pitch Env",1,1,5}, {Field::PitchDecay,"Pitch Decay",12,1,100}
};
inline constexpr int pitchStart = sendStart + slots * std::size(sends);
inline constexpr int previewId = pitchStart + slots * std::size(pitch);
// 0.3 injected Voice Sleep at 131: both 0 (invalid) and 1 load as Off.
inline constexpr Spec expression[] = {
  {Field::Strokes,"Strokes",1,1,2}, {Field::Touch,"Touch",0}, {Field::Grip,"Grip",0,-1},
  {Field::KnobMode,"Knob Mode",0}, {Field::Saturate,"Saturate",0}
};
// Old files put Voice Sleep here. On (1) is neutral; Off (0) is out of
// range, so CE restores the neutral default. Display and DSP use 0..1.
inline constexpr int thirdStart = previewId + 1 + std::size(expression);
// 0.8/0.9 Voice Sleep occupied 145. One is centre; CE replaces zero
// (outside this range) with the same default. A full bipolar sweep is ±.5.
inline constexpr Spec kitAxes[] = {
  {Field::KitA,"Kit A",1,.5f,1.5f}, {Field::KitB,"Kit B",1,.5f,1.5f},
  {Field::KitC,"Kit C",1,.5f,1.5f}
};
inline constexpr int count = thirdStart + slots + std::size(kitAxes);
constexpr float KitAmount(float value) { return 2.f*(value-1.f); }
constexpr float ThirdAmount(float value) { return std::clamp(value-.5f,0.f,1.f); }
constexpr float Semitones(float stored) { return (stored - 1.f) * 12.f; }

inline constexpr auto table = [] {
  std::array<Spec,count> result{};
  int id = 0;
  for (int s=0; s<slots; ++s) {
    for (auto p : strip) {
      p.slot = s;
      if (p.field == Field::Sound) p.initial = s;
      if (p.field == Field::Chokes) p.initial = s==2 ? 4 : s==3 ? 3 : 0;
      result[id++] = p;
    }
  }
  for (auto p : master) result[id++] = p;
  for (auto p : sends) {
    for (int s=0; s<slots; ++s) {
      p.slot = s;
      result[id++] = p;
    }
  }
  for (int s=0; s<slots; ++s) {
    for (auto p : pitch) {
      p.slot = s;
      result[id++] = p;
    }
  }
  // Former Voice Sleep ID: 1 is Off, 0 falls back to Off on load.
  result[id++] = {Field::Preview,"Preview",1,1,1+std::size(grooves)};
  for (auto p : expression) result[id++] = p;
  for (int s=0; s<slots; ++s) result[id++]={Field::KnobC,"Knob C",1,.5f,1.5f,s};
  for (auto p : kitAxes) result[id++] = p;
  return result;
}();

constexpr int Id(Field field, int slot=0) {
  for (int i=0; i<count; ++i)
    if (table[i].field == field && table[i].slot == slot) return i;
  return -1;
}
static_assert(Id(Field::Sound) == 0 && Id(Field::PitchEnv) == 112 && previewId == 130 && thirdStart == 136);

struct Macro {
  int target;
  const char* name;
  bool bipolar;
};
inline constexpr Macro macros[] = {
  {Id(Field::Scale),"Decay Scale",true}, {Id(Field::Squash),"Squash",false},
  {Id(Field::Drive),"Drive",false}, {Id(Field::KitA),"Kit A",true},
  {Id(Field::KitB),"Kit B",true}, {Id(Field::KitC),"Kit C",true}
};
} // namespace drms::params
