#pragma once
#include "drms_kit.h"

namespace drms {
using Stereo=std::array<Block,2>;

inline float Blend(float x,float y,float mix) { return x+(y-x)*mix; }
inline float Limit(float x) { return std::clamp(x,-1.f,1.f); }

struct Channel {
  float left=0,right=0,send=0;
  float lastPan=2,panL=0,panR=0;
  float drive=0,amount=0,filter=.5f;
  float low=0,band=0,g=0,h=1,wet=0;
  void Update(const Slot& slot,float master,bool first) {
    const float rate=first?1.f:.053f;
    auto move=[rate](float& value,float target) {
      value=std::fabs(target-value)<.00001f ? target : Blend(value,target,rate);
    };
    if(lastPan!=slot.pan) {
      lastPan=slot.pan;
      const float angle=(slot.pan+1)*.785398163f;
      panL=slot.pan==1 ? 0 : std::cos(angle);
      panR=slot.pan==-1 ? 0 : std::sin(angle);
    }
    move(left,slot.level*panL);
    move(right,slot.level*panR);
    move(send,slot.squash);
    move(amount,slot.drive);
    move(drive,master);
    if(filter==slot.filter) return;
    move(filter,slot.filter);
    const float depth=std::clamp((std::fabs(filter-.5f)-.03f)/.47f,0.f,1.f);
    wet=std::min(1.f,depth*10);
    if(!wet) { low=band=0; return; }
    const float hz=filter<.5f ? 18000*std::pow(2.f,-7.49f*depth) : 25*std::pow(2.f,8.32f*depth);
    const float angleHz=hz*(3.14159265f/44100);
    g=std::sin(angleHz)/std::cos(angleHz);
    h=1/(1+g*(1+g));
  }

  float Process(float x) {
    if(drive && amount) {
      const float tape=x*1.22f/(1+.8f*std::fabs(x));
      const float grit=Limit((2+drive*2)*x)*.35f;
      // A cubic knee keeps low-level tails from becoming a square wave.
      const float u=12.5f*x;
      const float fuzz=Limit(u*(.08f+.92f*u*u))*.25f;
      const float warm=Blend(x,tape,std::min(1.f,drive*4));
      const float crunch=Blend(warm,grit,std::clamp((drive-.29f)/.08f,0.f,1.f));
      const float shaped=Blend(crunch,fuzz,std::clamp((drive-.62f)/.38f,0.f,1.f));
      x=Blend(x,shaped,amount);
    }
    if(!wet) return x;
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
  bool fresh=true;
  float volume=0,squash=0;
  void Render(const SlotBlock& in,const std::array<Slot,9>& slots,float drive,
              float compression,float level,Stereo& out) {
    volume=Blend(volume,level,fresh?1.f:.053f);
    squash=Blend(squash,compression,fresh?1.f:.053f);
    if(std::fabs(squash-compression)<1e-5f) squash=compression;
    for(int j=0;j<9;j++) channels[j].Update(slots[j],drive,fresh);
    fresh=false;
    if(squash) comp.Update(squash);
    else comp={};
    for(size_t i=0;i<kBlockSamples;i++) {
      float dryL=0,dryR=0,wetL=0,wetR=0;
      for(int j=0;j<9;j++) {
        auto& c=channels[j];
        if(in[j][i]==0 && c.low==0 && c.band==0) continue;
        float x=c.Process(in[j][i]);
        float l=x*c.left,r=x*c.right;
        if(squash && c.send) {
          wetL+=l*c.send;
          wetR+=r*c.send;
          l*=1-c.send;
          r*=1-c.send;
        }
        dryL+=l;
        dryR+=r;
      }
      if(squash) {
        comp.Detect(std::max(std::fabs(dryL+wetL),std::fabs(dryR+wetR)));
        dryL+=comp.Wet(wetL);
        dryR+=comp.Wet(wetR);
      }
      out[0][i]=volume*dryL;
      out[1][i]=volume*dryR;
    }
  }
};

struct Instrument {
  Kit kit;
  Mixer mixer;
  float drive=0,squash=0,volume=.5f;
  bool Active() const { return kit.Active() || !mixer.fresh; }
  void Reset() { kit.Reset(); mixer={}; }
  void Render(Stereo& out) {
    if(!Active()) { out={}; return; }
    SlotBlock in;
    kit.RenderSlots(in);
    mixer.Render(in,kit.slots,drive,squash,volume,out);
    if(!kit.Active() && mixer.comp.reduction==1) {
      for(const auto& c:mixer.channels)
        if(std::fabs(c.low)+std::fabs(c.band)>1e-6f) return;
      mixer={};
    }
  }
};
} // namespace drms
