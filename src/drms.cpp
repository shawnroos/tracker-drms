// DRMS: percussion kit for Tracker CE. The firmware owns one voice, not one per hit.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "drms_fx.h"
#include "drms_params.h"

#ifndef PLAITS_SAMPLE_RATE_IS_EXACT
#error "DRMS needs exact tuning"
#endif
static_assert(PLAITS_SAMPLE_RATE==44100.f);

namespace polysynth {
namespace params = drms::params;
using params::Field;
enum class DrmsId : int { First=0, Last=params::count-1 };
} // namespace polysynth

// The SDK's automatic scan stops at 127. The actual callback IDs are ints.
template<> struct enumutil::EnumMax<polysynth::DrmsId> {
  static constexpr int value = static_cast<int>(polysynth::DrmsId::Last);
};

namespace polysynth {
class DrmsVoice final : public sdk::CustomSynthVoice<DrmsVoice,DrmsId> {
  drms::Instrument instrument;
  drms::Stereo fifo{};
  size_t cursor=drms::kBlockSamples;
  using Context=InstrumentVoiceContext;
  using Layout=Patch::Metadata::EditorLayout;
  using Param=Patch::Metadata::Param;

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

  static int Sound(float x) {
    return std::clamp(int(x+.5f),0,drms::kNumRecipes-1);
  }
  static float Scale(float x) { return sdk::fastPow2(4*x-2); }

  template<size_t Id>
  void Set(float value) {
    constexpr auto spec = params::table[Id];
    auto& p = instrument.kit.slots[spec.slot];
    switch (spec.field) {
      case Field::Preview:
        if (groove != GrooveIndex(value)) StopPreview();
        groove = GrooveIndex(value);
        break;
      case Field::Sound: p.sound=Sound(value); break;
      case Field::KnobA: p.a=value; break;
      case Field::KnobB: p.b=value; break;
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
      case Field::Scale: return fmt::format("{:.2f}x",Scale(x));
      case Field::Sound: return drms::kRecipes[Sound(x)].name;
      case Field::KnobA: return fmt::format("{} {:.0f} %",recipe().knob_a.axis,x*100);
      case Field::KnobB: return fmt::format("{} {:.0f} %",recipe().knob_b.axis,x*100);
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
      instrument.kit.Hit(note.note,note.velocity);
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
  static void randomizePatch(Patch& patch,uint32_t seed) {
    psyn::Rng rng(seed);
    for(int id=0; id<params::count; ++id) {
      const auto field=params::table[id].field;
      if(field==Field::KnobA || field==Field::KnobB)
        patch.setParamValue(id,rng.range(0,1),Patch::ParamChangeSource::kPatchAssign);
    }
  }
  static void createMetadata(const Patch&,Patch::Metadata& meta) {
    if(paramHandlers.empty()) Handlers(std::make_index_sequence<params::count>{});
    meta.params.resize(params::count);
    Layout layout;
    for(int s=0;s<=params::slots;s++) {
      // Tracker CE derives the bitmap from case-sensitive words in the full
      // section name. These are slot roles, not the currently selected recipe.
      constexpr const char* roles[]={
        "1 Kick","2 Snare","3 Closed Hihat","4 Open Hihat","5 Percussion Clap",
        "6 Percussion Bell","7 Cymbal","8 Percussion Rim","9 Tom","Voice"
      };
      static_assert(std::size(roles)==params::slots+1);
      const bool voice=s==params::slots;
      Layout::EditorSection section{.name=roles[s],.shortName=voice?"Voice":fmt::format("Slot {}",s+1)};
      const int start=s*params::stripSize;
      const int end=voice ? params::pitchStart : start+params::stripSize;
      auto add=[&](int id) {
        auto& p=meta.params[id];
        const auto& spec=params::table[id];
        p.minValue=spec.low;
        p.maxValue=spec.high;
        p.isEnum=spec.IsEnum();
        if(spec.field==Field::PitchDecay) p.editCurve=Param::Curve::kExponential;
        p.defaultValue=spec.initial;
        if(!voice) p.displayName=fmt::format("{} {}",s+1,spec.name);
        else if(id<params::sendStart || spec.field==Field::Preview) p.displayName=spec.name;
        else p.displayName=fmt::format("{} {}",spec.name,spec.slot+1);
        p.valueFormatter=[id](const Patch& patch,float x){return Format(id,patch,x);};
        section.elements.push_back({.type=Layout::EditorElement::Type::kParam,.id=id});
      };
      for(int id=start; id<end; ++id) {
        add(id);
        if(params::table[id].field==Field::Tune) {
          add(params::Id(Field::PitchEnv,s));
          add(params::Id(Field::PitchDecay,s));
        }
      }
      if(voice) add(params::previewId);
      layout.sections.push_back(std::move(section));
    }
    meta.layoutFlat=layout;
    meta.layout23=layout;
    for(const auto& section:layout.sections) {
      int count=0;
      for(auto element:section.elements) {
        if(count%9==0)
          meta.layout33.sections.push_back({.name=section.name,.shortName=section.shortName});
        meta.layout33.sections.back().elements.push_back(element);
        ++count;
      }
    }
    meta.outputChannels=Patch::Metadata::OutputChannels::kStereo;
    meta.maxVoices=1;
    meta.initDefaultMacros=[](auto& macros){
      int i=0;
      for(const auto& m : params::macros)
        macros[i++]=Patch::Metadata::Macro{.displayName=m.name,.modifiers={{m.target,1.f}},.bipolar=m.bipolar};
    };
  }
};
} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::DrmsVoice)
