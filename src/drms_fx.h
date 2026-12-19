#pragma once
#include "drms_kit.h"
#include "stmlib/dsp/units.h"

namespace drms {
using Stereo=std::array<Block,2>;

inline float Blend(float x,float y,float mix) { return x+(y-x)*mix; }
inline float Limit(float x) { return std::clamp(x,-1.f,1.f); }

// The SDK disables builtins. Request VABS explicitly in the audio path.
inline float Magnitude(float x) { return __builtin_fabsf(x); }

inline float Slew(float value,float target,float rate) {
  return Magnitude(target-value)<.00001f ? target : Blend(value,target,rate);
}

// The master curve is common to all sends. Advance it once per block,
// including when some drums are silent or bypass Drive.
struct DriveCurve {
  float drive=0,tapeMix=0,gritMix=0,fuzzMix=0;
  void Update(float master,float rate) {
    if (drive==master) return;
    drive=Slew(drive,master,rate);
    tapeMix=std::min(1.f,drive*4);
    gritMix=std::clamp((drive-.29f)/.08f,0.f,1.f);
    fuzzMix=std::clamp((drive-.62f)/.38f,0.f,1.f);
  }

  float Process(float x,float amount) const {
    if(!x || !drive || !amount) return x;
    const float tape=x*1.22f/(1+.8f*Magnitude(x));
    const float grit=Limit((2+drive*2)*x)*.35f;
    // A cubic knee keeps low-level tails from becoming a square wave.
    const float u=12.5f*x;
    const float fuzz=Limit(u*(.08f+.92f*u*u))*.25f;
    const float warm=Blend(x,tape,tapeMix);
    const float crunch=Blend(warm,grit,gritMix);
    return Blend(x,Blend(crunch,fuzz,fuzzMix),amount);
  }
};

struct Channel {
  float left=0,right=0,send=0;
  float lastPan=2,panL=0,panR=0;
  float amount=0,filter=.5f;
  float low=0,band=0,g=0,h=1,wet=0;
  void Update(const Slot& slot,float rate) {
    if(lastPan!=slot.pan) {
      lastPan=slot.pan;
      const float angle=(slot.pan+1)*.785398163f;
      panL=slot.pan==1 ? 0 : std::cos(angle);
      panR=slot.pan==-1 ? 0 : std::sin(angle);
    }
    left=Slew(left,slot.level*panL,rate);
    right=Slew(right,slot.level*panR,rate);
    send=Slew(send,slot.squash,rate);
    amount=Slew(amount,slot.drive,rate);
    if(filter==slot.filter) return;
    filter=Slew(filter,slot.filter,rate);
    const float depth=std::clamp((Magnitude(filter-.5f)-.03f)/.47f,0.f,1.f);
    wet=std::min(1.f,depth*10);
    if(!wet) { low=band=0; return; }
    const float base=filter<.5f ? 18000.f : 25.f;
    const float octaves=(filter<.5f ? -7.49f : 8.32f)*depth;
    if (filter == slot.filter) {
      // Preserve the exact static response of stored patches.
      const float angle=base*std::pow(2.f,octaves)*(3.14159265f/44100);
      g=std::sin(angle)/std::cos(angle);
    } else {
      // During sweeps avoid nine pow/sin/cos calls per 12 samples. Use
      // cot(x) above pi/4 to keep the polynomial inside its accurate range.
      const float f=base*stmlib::Exp2Safe(octaves)/44100.f;
      using stmlib::OnePole;
      g=f<=.25f ? OnePole::tan<stmlib::FREQUENCY_ACCURATE>(f)
                : 1.f/OnePole::tan<stmlib::FREQUENCY_ACCURATE>(.5f-f);
    }
    h=1/(1+g*(1+g));
  }

  float Process(float x,const DriveCurve& curve) {
    x=curve.Process(x,amount);
    return wet ? Filter(x) : x;
  }

  float Filter(float x) {
    // Trapezoidal state-variable filter, Q=1.
    const float hp=(x-low-(1+g)*band)*h;
    const float bp=band+g*hp;
    const float lp=low+g*bp;
    band=2*bp-band;
    low=2*lp-low;
    return Blend(x,filter<.5f?lp:hp,wet);
  }
};

struct Compressor {
  float reduction=1,threshold=1,attack=0,release=0,makeup=1,strength=0;
  float last=-1;
  void Update(float x) {
    if(last==x) return;
    last=x;
    threshold=.6f*std::pow(2.f,-6*x);
    attack=.002f+.08f*x*x*x;
    release=.00016f+.0008f*x;
    makeup=1+9*x*x;
    strength=x*(2-x);
  }
  void Detect(float peak) {
    float target=peak>threshold ? Blend(1,threshold/peak,strength) : 1;
    reduction=Blend(reduction,target,target<reduction?attack:release);
    if(target==1 && reduction>.9995f) reduction=1;
  }
  float Wet(float x) const { return Limit(x*reduction*makeup); }
};

struct Mixer {
  std::array<Channel,9> channels{};
  Compressor comp;
  DriveCurve curve;
  bool fresh=true;
  float volume=0,squash=0,saturation=0;
  void Render(const SlotBlock& in,const std::array<Slot,9>& slots,float drive,
              float compression,float level,Stereo& out,float saturate=0) {
    const float rate=fresh?1.f:.053f;
    curve.Update(drive,rate);
    saturation=Blend(saturation,saturate,rate);
    if(Magnitude(saturation-saturate)<1e-5f) saturation=saturate;
    // Soft knee on the complete stereo mix. Keep a 0.19 input at unity
    // as the knee comes down, rather than making the loudest hit louder.
    const float knee=4*saturation*saturation;
    const float trim=1+.19f*knee;
    volume=Blend(volume,level,rate);
    squash=Blend(squash,compression,rate);
    if(Magnitude(squash-compression)<1e-5f) squash=compression;
    for(size_t j=0;j<channels.size();++j) channels[j].Update(slots[j],rate);
    fresh=false;
    if(squash) comp.Update(squash);
    else comp={};
    Stereo wetBus{};
    out = {};
    for(size_t j=0;j<channels.size();++j) {
      auto& c=channels[j];
      const bool silent=std::all_of(in[j].begin(),in[j].end(),[](float x){return x==0;});
      // Finish ringing filters, but don't waveshape or mix a silent lane.
      if(silent && Magnitude(c.low)+Magnitude(c.band)<1e-7f) {
        c.low=c.band=0;
        continue;
      }
      const float send=squash ? c.send : 0;
      // Most slots are fully dry or wet. Route these straight to a single
      // bus, without multiplying by a zero send or duplicating additions.
      if (send==0 || send==1) {
        auto& bus = send ? wetBus : out;
        for(size_t i=0;i<kBlockSamples;i++) {
          const float x=silent ? c.Filter(0) : c.Process(in[j][i],curve);
          bus[0][i]+=x*c.left;
          bus[1][i]+=x*c.right;
        }
      } else {
        const float wetL=c.left*send, wetR=c.right*send;
        const float dryL=c.left*(1-send), dryR=c.right*(1-send);
        for(size_t i=0;i<kBlockSamples;i++) {
          const float x=silent ? c.Filter(0) : c.Process(in[j][i],curve);
          wetBus[0][i]+=x*wetL;
          wetBus[1][i]+=x*wetR;
          out[0][i]+=x*dryL;
          out[1][i]+=x*dryR;
        }
      }
    }
    for(size_t i=0;i<kBlockSamples;i++) {
      float dryL=out[0][i], dryR=out[1][i];
      if(squash) {
        const float wetL=wetBus[0][i], wetR=wetBus[1][i];
        comp.Detect(std::max(Magnitude(dryL+wetL),Magnitude(dryR+wetR)));
        dryL+=comp.Wet(wetL);
        dryR+=comp.Wet(wetR);
      }
      if(knee) {
        dryL=trim*dryL/(1+knee*Magnitude(dryL));
        dryR=trim*dryR/(1+knee*Magnitude(dryR));
      }
      out[0][i]=volume*dryL;
      out[1][i]=volume*dryR;
    }
  }
};

struct Instrument {
  Kit kit;
  Mixer mixer;
  float drive=0,squash=0,volume=.5f,saturate=0;
  bool Active() const { return kit.Active() || !mixer.fresh; }
  void Reset() { kit.Reset(); mixer={}; }
  void Render(Stereo& out) {
    if(!Active()) { out={}; return; }
    SlotBlock in;
    kit.RenderSlots(in);
    mixer.Render(in,kit.slots,drive,squash,volume,out,saturate);
    if(!kit.Active() && mixer.comp.reduction==1) {
      for(const auto& c:mixer.channels)
        if(Magnitude(c.low)+Magnitude(c.band)>1e-6f) return;
      mixer={};
    }
  }
};
} // namespace drms
