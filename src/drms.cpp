// DRMS: percussion kit for Tracker CE. The firmware owns one voice, not one per hit.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "drms_fx.h"

#ifndef PLAITS_SAMPLE_RATE_IS_EXACT
#error "DRMS needs exact tuning"
#endif
static_assert(PLAITS_SAMPLE_RATE==44100.f);

namespace polysynth {
enum class DrmsId : int { First=0, Last=111 };

class DrmsVoice final : public sdk::CustomSynthVoice<DrmsVoice,DrmsId> {
  drms::Instrument instrument;
  drms::Stereo fifo{};
  size_t cursor=drms::kBlockSamples;
  static constexpr int initial[]={0,1,2,3,4,5,6,7,8};
  using Context=InstrumentVoiceContext;
  using Layout=Patch::Metadata::EditorLayout;
  using Param=Patch::Metadata::Param;

  void Set(int id,float value) {
    if(id<90) {
      auto& p=instrument.kit.slots[id/10];
      switch(id%10) {
        case 0: p.sound=std::clamp(int(value+.5f),0,drms::kNumRecipes-1); break;
        case 1: p.a=value; break;
        case 2: p.b=value; break;
        case 3: p.tune=value; break;
        case 4: p.attack=value; break;
        case 5: p.decay=value; break;
        case 6: p.level=value; break;
        case 7: p.pan=value; break;
        case 8: p.filter=value; break;
        case 9: p.chokes=int(value+.5f); break;
      }
    } else if(id==90) instrument.kit.scale=sdk::fastPow2(4*value-2);
    else if(id==91) instrument.squash=value;
    else if(id==92) instrument.drive=value;
    else if(id==93) instrument.volume=value;
    else if(id<103) instrument.kit.slots[id-94].squash=value;
    else instrument.kit.slots[id-103].drive=value;
  }
  template<size_t... I>
  static void Handlers(std::index_sequence<I...>) {
    (paramHandlers.push_back(+[](DrmsVoice& v,Patch::optional_paramvalue_t x){v.Set(I,*x);}),...);
  }
  static std::string Format(int id,const Patch& patch,float x) {
    if(id==90) return fmt::format("{:.2f}x",sdk::fastPow2(4*x-2));
    if(id<90) {
      const int s=id/10;
      if(id%10==0) return drms::kRecipes[std::clamp(int(x+.5f),0,drms::kNumRecipes-1)].name;
      const float sound=patch.getParamValue(10*s).value_or(initial[s]);
      const auto& r=drms::kRecipes[std::clamp(int(sound+.5f),0,drms::kNumRecipes-1)];
      switch(id%10) {
        case 1: return fmt::format("{} {:.0f} %",r.knob_a.axis,x*100);
        case 2: return fmt::format("{} {:.0f} %",r.knob_b.axis,x*100);
        case 3: return fmt::format("{:.2f} st",drms::MapTune(r,x));
        case 4: return fmt::format("{:.1f} ms",drms::MapAttackMs(r,x));
        case 8: return x>=.47f && x<=.53f ? "Off" :
          fmt::format("{} {:.0f} %",x<.5f?"LP":"HP",std::fabs(x-.5f)*200);
        case 9: return x<.5f || int(x+.5f)==s+1 ? "None" : fmt::format("Slot {}",int(x+.5f));
      }
    }
    return fmt::format("{:.0f} %",x*100);
  }
 public:
  bool isActive() override { return cursor<drms::kBlockSamples || instrument.Active(); }
  void reset() override { instrument.Reset(); cursor=drms::kBlockSamples; }
  // Avoid the SDK stack: releasing a hat would otherwise re-fire a held kick.
  void onMidiEvent(const Context&,const MidiEvent& e) override {
    if(e.type==MidiEvent::Type::kNoteOn) instrument.kit.Hit(e.data.note.note,e.data.note.velocity);
  }
  void onNoteOn(const Context&,note_t,float,bool) override {}
  void onNoteOff(const Context&,note_t) override {}
  using CustomSynthVoice::renderVoiceAudio;
  void renderVoiceAudio(const Context&,AudioBufferStereoRef out) override {
    for(size_t i=0;i<out[0].size();i++) {
      if(cursor==drms::kBlockSamples) { instrument.Render(fifo); cursor=0; }
      out[0][i]=fifo[0][cursor];
      out[1][i]=fifo[1][cursor++];
    }
  }
  static void randomizePatch(Patch& patch,uint32_t seed) {
    psyn::Rng rng(seed);
    for(int i=0;i<90;i+=10)
      for(int k:{1,2}) patch.setParamValue(i+k,rng.range(0,1),Patch::ParamChangeSource::kPatchAssign);
  }
  static void createMetadata(const Patch&,Patch::Metadata& meta) {
    if(paramHandlers.empty()) Handlers(std::make_index_sequence<112>{});
    constexpr const char* fields[]={"Sound","Knob A","Knob B","Tune","Attack","Decay","Level","Pan","Filter","Chokes"};
    constexpr const char* master[]={"Decay Scale","Squash","Drive","Volume"};
    meta.params.resize(112);
    Layout layout;
    for(int s=0;s<10;s++) {
      // Tracker CE derives the bitmap from case-sensitive words in the full
      // section name. These are slot roles, not the currently selected recipe.
      constexpr const char* roles[]={
        "1 Kick","2 Snare","3 Closed Hihat","4 Open Hihat","5 Percussion Clap",
        "6 Percussion Bell","7 Cymbal","8 Percussion Rim","9 Tom","Voice"
      };
      Layout::EditorSection section{.name=roles[s],.shortName=s==9?"Voice":fmt::format("Slot {}",s+1)};
      for(int id=s*10;id<(s==9?112:s*10+10);++id) {
        auto& p=meta.params[id];
        p.minValue=0;
        p.maxValue=1;
        if(s<9) {
          int f=id%10;
          p.displayName=fmt::format("{} {}",s+1,fields[f]);
          p.minValue=(f==3||f==7)?-1:0;
          p.maxValue=f==0?drms::kNumRecipes-1:f==9?9:1;
          p.isEnum=f==0||f==9;
          const float defaults[]={float(initial[s]),.5f,.5f,0,0,.5f,1,0,.5f,s==2?4.f:s==3?3.f:0.f};
          p.defaultValue=defaults[f];
        } else if(id<94) {
          p.displayName=master[id-90];
          p.defaultValue=(id==90||id==93)?.5f:0.f;
        } else {
          p.displayName=fmt::format("{} {}",id<103?"Squash":"Drive",1+(id-94)%9);
          p.defaultValue=1;
        }
        p.valueFormatter=[id](const Patch& patch,float x){return Format(id,patch,x);};
        section.elements.push_back({.type=Layout::EditorElement::Type::kParam,.id=id});
      }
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
      constexpr int targets[]={90,91,92,1,11,28};
      constexpr const char* names[]={"Decay Scale","Squash","Drive","Slot 1 A","Slot 2 A","Slot 3 Filter"};
      for(int i=0;i<6;++i)
        macros[i]=Patch::Metadata::Macro{.displayName=names[i],.modifiers={{targets[i],1.f}},.bipolar=i==0||i>=3};
    };
  }
};
} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::DrmsVoice)
