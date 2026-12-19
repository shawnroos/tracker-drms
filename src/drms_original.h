#pragma once

#include <algorithm>
#include "drms_gen.h"
#include "drms_character.h"
#include "stmlib/dsp/units.h"

namespace drms {

// Six single-lane instruments. The common amp envelope owns the decay;
// damping below only changes the relative lifetimes of resonances.
class OriginalSource {
  using T = SoundType;
  static constexpr float rate = 44100.f;
  static constexpr float tick = 1000.f / rate;
  struct Mode {
    float phase = 0, step = 0, level = 0;
    void Set(float hz,float amplitude) {
      // Fade out partials above 17.6 kHz before they can fold back.
      step=std::min(hz/rate,.49f);
      level=amplitude*std::min(1.f,(.49f-step)*11.f);
    }
    float Next() {
      phase+=step;
      if (phase>.5f) phase-=1.f;
      const float y=phase*(8.f-16.f*__builtin_fabsf(phase));
      return level*y*(.775f+.225f*__builtin_fabsf(y));
    }
  };
  struct Controls {
    float hz, a, b, structure, noise, colour, ms;
  };

 public:
  void Strike(const Recipe& r,float note,bool flam) {
    for (auto& mode:modes_) mode={};
    low_=high_=until_=impact_=0;
    bounced_=false;
    age_=0;
    model_=static_cast<Original>(r.model);
    type_=r.type;
    tuned_=440.f*stmlib::SemitonesToRatioSafe(note-69.f);
    grace_=flam;
    noise_.Seed(0x1a6f2063);
    mouth_.Init();
  }

  void Render(const float* v,float pitch,float* out,size_t n) {
    const float hz=tuned_*(pitch>0 ? stmlib::SemitonesToRatio(pitch) : 1.f);
    const Controls c{std::clamp(hz,12.f,10000.f),v[val::kA],v[val::kB],
                     v[val::kStructure],v[val::kExcitation],v[val::kColour],age_*tick};
    switch (model_) {
      case Original::Membrane: Membrane(c,out,n); break;
      case Original::Particles: Particles(c,out,n); break;
      case Original::Metal: Metal(c,out,n); break;
      case Original::Contact: Contact(c,out,n); break;
      case Original::String: String(c,out,n); break;
      case Original::Chord: Chord(c,v[val::kStrum],out,n); break;
    }
    age_+=n;
  }

 private:
  // Band-limited attack noise with a per-strike seed. No shared state or
  // changes to note timing, even for the scatter of individual beads.
  float Noise(float brightness) {
    const float white=noise_.Next();
    low_+=brightness*(white-low_);
    high_+=.055f*(low_-high_);
    return low_-high_;
  }
  static float Fall(float time,float width) {
    const float x=width/(width+time);
    return x*x;
  }
  static float Mix(float a,float b,float t) { return a+(b-a)*t; }

  void Membrane(const Controls& c,float* out,size_t n) {
    const auto [f,a,b,ratio,noise,colour,t]=c;
    float damping=0, edge=0, strike=0, wires=0, bend=0;
    switch (type_) {
      case T::kKick:
        damping=b; edge=.12f+.52f*a; strike=.12f+.88f*a*a; bend=.14f+.43f*a;
        break;
      case T::kSnare:
        damping=a; edge=.85f-.58f*a; strike=.65f-.43f*a;
        wires=b*(.4f+.6f*b); bend=.09f;
        break;
      case T::kConga:
        damping=1-a; edge=b; strike=.08f+.93f*b*b; bend=.1f+.14f*b;
        break;
      default:
        damping=1-b; edge=a; strike=.16f+.69f*a; bend=.17f+.09f*b;
    }
    const float body=f*(1+bend*Fall(t,13));
    const float ring=Fall(t,32+500*(1-damping)*(1-damping));
    const float head=.98f-.54f*damping*std::min(1.f,t/9);
    const float weight=type_==T::kKick ? 1.58f : 1.f;
    modes_[0].Set(body,.51f*weight*head*(1-.39f*edge)*(.42f+.58f*ring));
    modes_[1].Set(body*ratio,(.055f+.28f*edge)*ring);
    modes_[2].Set(body*(ratio+1.18f+colour),(.035f+.18f*edge*edge)*Fall(t,12+75*(1-damping)));
    const float brush=Fall(t,4+5*colour)*strike;
    // The snares rattle after the head is damped, even with Cloth at maximum.
    const float rattle=wires*(.62f+.38f*std::min(1.f,t/5))*Fall(t,65+255*b);
    for (size_t i=0;i<n;++i) {
      const float x=Noise(.14f+.63f*edge);
      out[i]=modes_[0].Next()+modes_[1].Next()+modes_[2].Next()+noise*(brush+rattle)*x;
    }
  }

  void Particles(const Controls& c,float* out,size_t n) {
    const auto [f,a,b,spacing,noise,colour,t]=c;
    const bool scrape=type_==T::kTexture;
    const bool discs=type_==T::kHat || type_==T::kOpenHat;
    // A scrape runs over evenly spaced teeth. A toss starts at time zero
    // and spreads deterministically, with a separate shell after each impact.
    const float progress=t/(t+75.f);
    const float interval=scrape ?
        spacing*(12-10*a)*(.35f+2.f*Mix(progress,1-progress,b)) :
        spacing*(.5f+4.f*(discs ? 1-a : a))*(.65f+progress*(1+9*b));
    const float grain=discs ? a : 1-a;
    modes_[0].Set(f*(.72f+.76f*grain),discs ? .30f : .19f);
    modes_[1].Set(f*(1.55f+.59f*colour+.4f*b),discs ? .21f : .09f);
    const float loss=.965f+.032f*(discs ? b : a);
    const float level=scrape ? 2.15f : discs ? 1.1f : std::clamp(spacing,.78f,1.85f);
    const float grit=discs ? .1f+.49f*grain+.34f*b : .16f+.77f*grain;
    for (size_t i=0;i<n;++i) {
      if (until_<=0) {
        until_+=interval*(rate*.001f)*(scrape ? 1.f : 1.f+.54f*noise_.Next());
        impact_=std::min(1.f,impact_+.77f+.23f*noise_.Next());
      }
      until_-=1;
      const float x=Noise(grit);
      out[i]=level*impact_*(modes_[0].Next()+modes_[1].Next()+noise*x);
      impact_*=loss;
    }
  }

  void Metal(const Controls& c,float* out,size_t n) {
    const auto [f,a,b,ratio,noise,colour,t]=c;
    float ping=.28f, wash=.2f, second=ratio, scrape=0, drift=0;
    switch (type_) {
      case T::kRide:
        ping=(.49f-.37f*a)*(.28f+.72f*Fall(t,75));
        wash=(.06f+.23f*b)*(.4f+a);
        scrape=(.28f+a)*Fall(t,14)+.45f*b;
        break;
      case T::kCymbal:
        ping=.13f; wash=.14f+.14f*b;
        scrape=.42f+.38f*Fall(t,30);
        break;
      case T::kBell:
        second=1+.001f+.024f*b*b;
        ping=.27f*(1-.94f*a*Fall(t,180));
        wash=.04f+.12f*(1-a)*Fall(t,110);
        scrape=a*Fall(t,90);
        break;
      case T::kCowbell:
        ping=.43f*Fall(t,36+490*(1-b)); wash=.08f+.21f*a;
        second=ratio+.27f*a;
        scrape=(.4f+a)*Fall(t,6);
        break;
      default: // A wave travelling down a spring disperses on the return.
        drift=(.12f+.61f*a)*Fall(t,30+160*b);
        second=ratio-drift;
        ping=.18f+.15f*b;
        // Reflections diverge as the spring loses energy.
        wash=.1f+.24f*Fall(t,14+90*b);
        for (float delay : {27.f,71.f,138.f}) {
          if (t>=delay) wash+=.19f*b*Fall(t-delay,18);
        }
        scrape=Fall(t,12);
    }
    modes_[0].Set(f*(1+drift),ping);
    modes_[1].Set(f*second,type_==T::kBell ? ping*.81f : wash*.84f);
    modes_[2].Set(f*(ratio+1.22f+drift*3),wash*.73f);
    modes_[3].Set(f*(3.57f+colour-drift),wash*.57f);
    modes_[4].Set(f*(5.71f+drift*5),wash*.38f);
    for (size_t i=0;i<n;++i) {
      float rattle=0;
      if (type_==T::kCymbal) {
        if (until_<=0) {
          until_+=(60.f+440.f*(1-a))*(1+.45f*noise_.Next());
          impact_=.7f*a;
        }
        until_-=1;
        impact_*=.963f+.033f*b;
        rattle=impact_;
      }
      float y=0;
      for (auto& mode:modes_) y+=mode.Next();
      out[i]=y+(scrape*noise+rattle)*Noise(.46f+.39f*colour);
    }
  }

  void Contact(const Controls& c,float* out,size_t n) {
    const auto [f,a,b,ratio,noise,colour,t]=c;
    const bool voice=type_==T::kVocal;
    const bool latch=type_==T::kClick;
    if (voice) {
      const float formant=std::min(10000.f,f*(.85f+2.7f*a+Fall(t,18)));
      mouth_.set_f_q<stmlib::FREQUENCY_ACCURATE>(formant/rate,3.4f);
    }
    const float gap=latch ? 2+33*a : type_==T::kClap ? 1+3*a : 1+18*b;
    const float lift=type_==T::kZap ? 1+3*a*t/(t+16) : 1;
    const float cavity=voice ? .52f+1.25f*a+.6f*Fall(t,20) :
                        latch ? 1.37f-.71f*b : 1.53f-.91f*a;
    modes_[0].Set(f*cavity*lift,voice ? .08f : .35f);
    modes_[1].Set(f*ratio*lift,.07f+.21f*(latch ? a : b));
    const float edge=latch ? 1-b : type_==T::kHat ? a :
                     type_==T::kRim ? .92f-.84f*a : b;
    const float width=type_==T::kZap ? 39.f : voice ? 16.f : 3+6*colour;
    const float air=voice ? (.08f+.93f*a)*Fall(t,15+370*b) :
                    type_==T::kHat ? b*b*Fall(t,79) : 0;
    for (size_t i=0;i<n;++i) {
      const float ms=t+i*tick;
      const float hit=grace_ && ms<28 ? .48f : 1.f;
      const float local=grace_ && ms>=28 ? ms-28 : ms;
      if (local>=gap && !bounced_) {
        bounced_=true;
        impact_=latch ? .33f+.67f*b : .12f+.78f*b;
      }
      const float first=Fall(local,width);
      const float tone=modes_[0].Next()+modes_[1].Next();
      float x=Noise(.13f+.78f*(voice ? a : edge));
      if (voice) x=(.08f+.52f*b*b)*x+mouth_.Process<stmlib::FILTER_MODE_BAND_PASS>(x);
      out[i]=hit*(tone*(first+impact_)+noise*x*(air+first*(.28f+edge)+impact_*.54f));
      impact_*=.986f;
      if (grace_ && ms<28 && ms+tick>=28) { bounced_=false; impact_=0; }
    }
  }

  void String(const Controls& c,float* out,size_t n) {
    // Modal string: pick position changes the excitation of each partial,
    // stiffness stretches the high modes and a palm damps them first.
    const auto [f,a,b,stiffness,noise,colour,t]=c;
    for (int k=1;k<=5;++k) {
      const float position=k*(.045f+.42f*a);
      const float x=position-static_cast<int>(position);
      const float pick=4*x*(1-x);
      const float level=(k==1 ? .30f+.16f*pick : .46f*pick/k);
      const float damping=Fall(t,12+(1-b)*(1-b)*1800/k);
      modes_[k-1].Set(f*k*(1+stiffness*(k*k-1)),level*(.16f+.84f*damping));
    }
    const float scrape=noise*Fall(t,3+8*colour);
    for (size_t i=0;i<n;++i) {
      float y=0;
      for (auto& mode:modes_) y+=mode.Next();
      out[i]=y+scrape*Noise(.86f-.64f*a);
    }
  }

  void Chord(const Controls& c,float strum,float* out,size_t n) {
    const auto [f,a,b,third,noise,colour,t]=c;
    // Crossfade fixed pitches, not pitch ratios: no sliding out of key
    // when the voicing moves on a sustained chord.
    const float shade=.15f+.85f*Fall(t,24+1400*b*b);
    const float seventh=third==4 ? 1.8877486f : 1.7817974f;
    modes_[0].Set(f,.24f);
    modes_[1].Set(f*stmlib::SemitonesToRatio(third),.21f*shade*(1-.58f*a));
    modes_[2].Set(f*1.498307f,.17f*shade*(1-.85f*a));
    modes_[3].Set(f*seventh,.19f*shade*std::min(1.f,1.85f*a));
    modes_[4].Set(f*2.244924f,.21f*shade*std::max(0.f,2*a-1));
    // Leave the first note on the grid. Fan the remaining attacks up or
    // down without bending their pitches or starting extra hit lanes.
    if (strum!=0) {
      const float gap=__builtin_fabsf(strum)*10.f;
      const int top=a>.5f ? 4 : a>0 ? 3 : 2;
      for (int i=0;i<5;++i) {
        const int order=strum<0 ? top-i : i;
        if (order) modes_[i].level*=std::clamp(1+(t-order*gap)*.5f,0.f,1.f);
      }
    }
    const float bite=noise*Fall(t,2+9*colour);
    for (size_t i=0;i<n;++i) {
      float y=0;
      for (auto& mode:modes_) y+=mode.Next();
      out[i]=y+bite*Noise(.12f+.78f*b);
    }
  }

  Original model_{};
  T type_{};
  Mode modes_[5]{};
  uint32_t age_=0;
  drms::Noise noise_;
  stmlib::Svf mouth_;
  float tuned_=0,low_=0,high_=0,until_=0,impact_=0;
  bool bounced_=false,grace_=false;
};

} // namespace drms
