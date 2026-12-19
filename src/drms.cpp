// DRMS: percussion kit for Tracker CE. The firmware owns one voice, not one per hit.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "drms_fx.h"
#include "drms_random.h"
#include "drms_editor.h"

#ifndef PLAITS_SAMPLE_RATE_IS_EXACT
#error "DRMS needs exact tuning"
#endif
static_assert(PLAITS_SAMPLE_RATE==44100.f);

namespace polysynth {
namespace params = drms::params;
using params::Field;
using drms::editor::Sound;
enum class DrmsId : int { First=0, Last=params::count-1 };
} // namespace polysynth

// The SDK's automatic scan stops at 127. The actual callback IDs are ints.
template<> struct enumutil::EnumMax<polysynth::DrmsId> {
  static constexpr int value = static_cast<int>(polysynth::DrmsId::Last);
};

namespace polysynth {
class DrmsVoice final : public sdk::CustomSynthVoice<DrmsVoice,DrmsId> {
  drms::Instrument instrument;
  drms::KitAxis<&drms::Slot::a> axisA;
  drms::KitAxis<&drms::Slot::b> axisB;
  drms::KitAxis<&drms::Slot::c> axisC;
  drms::Stereo fifo{};
  size_t cursor=drms::kBlockSamples;
  using Context=InstrumentVoiceContext;

  static_assert(kAudioBufferSize == 128); // generated groove clock
  static constexpr int previewKey = 60;
  int groove = -1;
  int step = 0, block = 0;

  static int GrooveIndex(float x) {
    return std::clamp(int(x+.5f),1,int(std::size(drms::grooves))+1)-2;
  }
  void StopPreview() {
    heldNotes.clear();
    lastNote = std::nullopt;
  }
  void AdvancePreview() {
    const auto& pattern = drms::grooves[groove];
    const auto& cell = pattern.steps[step];
    if (block++ != cell.block) return;
    for (auto note : cell.notes)
      if (note) instrument.kit.Hit(note, note==64 ? 90 : 114);
    if (++step == pattern.count) StopPreview();
  }

  static float Scale(float x) { return sdk::fastPow2(4*x-2); }

  template<size_t Id>
  void Set(float value) {
    constexpr auto spec = params::table[Id];
    auto& slots = instrument.kit.slots;
    auto& p = slots[spec.slot];
    switch (spec.field) {
      case Field::Preview:
        if (groove != GrooveIndex(value)) StopPreview();
        groove = GrooveIndex(value);
        break;
      case Field::Strokes: instrument.kit.expression.strokes=value>=1.5f; break;
      case Field::Touch: instrument.kit.expression.touch=value; break;
      case Field::Grip: instrument.kit.expression.grip=value; break;
      case Field::KnobMode: instrument.kit.expression.morph=value>=.5f; break;
      case Field::Saturate: instrument.saturate=value; break;
      case Field::Sound: p.sound=Sound(value); break;
      case Field::KnobA: axisA.SetLocal(slots,spec.slot,value); break;
      case Field::KnobB: axisB.SetLocal(slots,spec.slot,value); break;
      case Field::KnobC: axisC.SetLocal(slots,spec.slot,params::ThirdAmount(value)); break;
      case Field::KitA: axisA.SetMaster(slots,params::KitAmount(value)); break;
      case Field::KitB: axisB.SetMaster(slots,params::KitAmount(value)); break;
      case Field::KitC: axisC.SetMaster(slots,params::KitAmount(value)); break;
      case Field::Tune: p.tune=value; break;
      case Field::PitchEnv: p.pitch_env=params::Semitones(value); break;
      case Field::PitchDecay: p.pitch_decay_ms=value; break;
      case Field::Attack: p.attack=value; break;
      case Field::Decay: p.decay=value; break;
      case Field::Level: p.level=value; break;
      case Field::Pan: p.pan=value; break;
      case Field::Filter: p.filter=value; break;
      case Field::Chokes: p.chokes=int(value+.5f); break;
      case Field::Scale: instrument.kit.scale=Scale(value); break;
      case Field::Squash: instrument.squash=value; break;
      case Field::Drive: instrument.drive=value; break;
      case Field::Volume: instrument.volume=value; break;
      case Field::SquashSend: p.squash=value; break;
      case Field::DriveSend: p.drive=value; break;
    }
  }
  template<size_t... I>
  static void Handlers(std::index_sequence<I...>) {
    (paramHandlers.push_back(+[](DrmsVoice& v,Patch::optional_paramvalue_t x){v.Set<I>(*x);}),...);
  }
  static std::string Format(int id,const Patch& patch,float x) {
    const auto& spec=params::table[id];
    const auto recipe=[&]() -> const drms::Recipe& {
      const int sound=spec.slot*params::stripSize;
      return drms::kRecipes[Sound(patch.getParamValue(sound).value_or(params::table[sound].initial))];
    };
    switch (spec.field) {
      case Field::Preview: return GrooveIndex(x)<0 ? "Off" : drms::grooves[GrooveIndex(x)].name;
      case Field::Strokes: return x>=1.5f ? "On" : "Off";
      case Field::KnobMode: return x>=.5f ? "Morph" : "Classic";
      case Field::Saturate:
      case Field::Touch: return x==0 ? "Off" : fmt::format("{:.0f} %",x*100);
      case Field::KitA:
      case Field::KitB:
      case Field::KitC: return x==1 ? "Neutral" :
          fmt::format("{}{:.0f} %",x<1?"-":"+",std::fabs(params::KitAmount(x))*100);
      case Field::Grip: return x==0 ? "Neutral" :
          fmt::format("{} {:.0f} %",x<0?"Tight":"Loose",std::fabs(x)*100);
      case Field::Scale: return fmt::format("{:.2f}x",Scale(x));
      case Field::Sound: return drms::kRecipes[Sound(x)].name;
      case Field::KnobC: return fmt::format("{:.0f} %",params::ThirdAmount(x)*100);
      case Field::Tune: return fmt::format("{:.2f} st",drms::MapTune(recipe(),x));
      case Field::PitchEnv: return x<=1 ? "Off" : fmt::format("+{:.1f} st",params::Semitones(x));
      case Field::PitchDecay: return fmt::format("{:.1f} ms",x);
      case Field::Attack: return fmt::format("{:.1f} ms",drms::MapAttackMs(recipe(),x));
      case Field::Filter: return x>=.47f && x<=.53f ? "Off" :
          fmt::format("{} {:.0f} %",x<.5f?"LP":"HP",std::fabs(x-.5f)*200);
      case Field::Chokes: return x<.5f || int(x+.5f)==spec.slot+1 ? "None" : fmt::format("Slot {}",int(x+.5f));
      default: return fmt::format("{:.0f} %",x*100);
    }
  }
 public:
  bool isActive() override { return handlesAnyNote() || cursor<drms::kBlockSamples || instrument.Active(); }
  void reset() override { StopPreview(); instrument.Reset(); cursor=drms::kBlockSamples; }
  void onMidiEvent(const Context& ctx,const MidiEvent& e) override {
    const bool down=e.type==MidiEvent::Type::kNoteOn;
    if (!down && e.type!=MidiEvent::Type::kNoteOff) return;
    const auto note=e.data.note;
    // CE routes release through handlesNote(). Register ONLY the preview
    // trigger with the SDK: its note stack must never re-fire a drum hit.
    if (groove>=0 && note.note==previewKey) {
      if (!down || !note.velocity) return StopPreview();
      CustomSynthVoice::onMidiEvent(ctx,e);
      step = block = 0;
    } else if (down) {
      // While preview owns C5, C#5 must remain the normal kick.
      const int key=groove>=0 && note.note==61 ? previewKey : note.note;
      instrument.kit.Hit(key,note.velocity);
    }
  }
  void onNoteOn(const Context&,note_t,float,bool) override {}
  void onNoteOff(const Context&,note_t) override {}
  using CustomSynthVoice::renderVoiceAudio;
  void renderVoiceAudio(const Context&,AudioBufferStereoRef out) override {
    if (handlesAnyNote()) AdvancePreview();
    for(size_t i=0;i<out[0].size();i++) {
      if(cursor==drms::kBlockSamples) { instrument.Render(fifo); cursor=0; }
      out[0][i]=fifo[0][cursor];
      out[1][i]=fifo[1][cursor++];
    }
  }
  static void InitControls() {
    if (!paramHandlers.empty()) return;
    Handlers(std::make_index_sequence<params::count>{});
    auto& formatters=psyn_bridge::PluginAdapter<DrmsVoice>::s_formatters;
    formatters.resize(params::count);
    for (int id=0; id<params::count; ++id)
      formatters[id]=[id](const Patch& patch,float x){return Format(id,patch,x);};
  }
};
} // namespace polysynth

// Use the SDK's voice and formatting adapters but avoid reconstructing a
// C++ Patch::Metadata on every Sound change. No patch state is shared.
template<>
void psyn_bridge::PluginAdapter<polysynth::DrmsVoice>::createMetadata(
    const void* patch,void* builder) {
  if (!g_host || !builder) return;
  polysynth::DrmsVoice::InitControls();
  drms::editor::Describe(*g_host,patch,builder);
}

// The C++ randomizer constructs a temporary PsynPatchProxy (320-byte
// allocation) while CE has audio interrupts disabled. This write-only
// callback needs no proxy. Keep every other callback from the SDK adapter.
static void RandomizeKit(void* patch,uint32_t seed) {
  const auto* host=psyn_bridge::g_host;
  if (!patch || !host || !host->patch_set_param_value) return;
  constexpr int assign=static_cast<int>(polysynth::Patch::ParamChangeSource::kPatchAssign);
  drms::random_kit::Roll(seed,[&](int id,float value) {
    host->patch_set_param_value(patch,id,true,value,assign);
  });
}

extern "C" const PsynPluginApi* psyn_plugin_entry(const PsynHostApi* host) {
  psyn_bridge::g_host=host;
  static PsynPluginApi api{};
  api=*psyn_bridge::PluginAdapter<polysynth::DrmsVoice>::getApi();
  api.randomize_patch=&RandomizeKit;
  return &api;
}
