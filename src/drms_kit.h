#pragma once
#include <array>
#include "drms_source.h"

namespace drms {
constexpr int SlotFor(int note) {
  constexpr int keys[] = {0,0,1,1,2,3,3,4,4,5,5,6,7};
  return note>=60 && note<=72 ? keys[note-60] : 8;
}

inline float HitGain(int velocity) {
  const float v=velocity/127.f;
  return std::max(0.03162278f,v*v);
}

struct Slot {
  int sound=0, chokes=0; // target is one-based, zero disables
  float a=.5f,b=.5f,tune=0,attack=0,decay=.5f;
  float level=1,pan=0,filter=.5f,drive=1,squash=1;
};
using Block=std::array<float,kBlockSamples>;
using SlotBlock=std::array<Block,9>;

class Kit {
  static constexpr int fadeSamples=8*kBlockSamples;
  struct HitData {
    int slot=-1,note=-1;
    const Recipe* recipe=nullptr;
    StrikeInput input{};
  };
  struct Lane {
    Engine engine;
    HitData current, pending;
    int fade=0;
    unsigned age=0;
    uint64_t serial=0;
    float peak=0,a=0,b=0;

    // During a steal, the reservation owns the lane even while the old
    // signal fades. A choke can cancel it without reviving the old hit.
    const HitData& Owner() const { return fade ? pending : current; }
    void Cut() {
      pending={};
      if(!age || engine.Silent()) {
        engine.Stop();
        current={};
        fade=0;
      } else if(!fade) fade=fadeSamples;
    }
    void Start(const HitData& hit) {
      current=hit;
      pending={};
      age=0;
      peak=0;
      a=hit.input.knob_a;
      b=hit.input.knob_b;
      engine.Stop();
      engine.Strike(*hit.recipe,hit.input);
    }
    float Score() const {
      return fade || age*kBlockSamples<882 ? 1000.f : peak;
    }
    void Render(const Slot& settings,Block& dst) {
      if(a!=settings.a || b!=settings.b) {
        auto smooth=[](float x, float target) {
          return std::fabs(target-x)<1e-5f ? target : x+.053f*(target-x);
        };
        a=smooth(a,settings.a);
        b=smooth(b,settings.b);
        engine.SetKnobs(a,b);
      }
      Block samples;
      engine.RenderBlock(samples.data());
      peak*=.98f;
      for(size_t i=0;i<samples.size();++i) {
        float x=samples[i];
        if(fade) x*=float(fade--)/fadeSamples;
        dst[i]+=x;
        peak=std::max(peak,std::fabs(x)*settings.level);
      }
      ++age;
      if(!fade && pending.slot>=0) {
        const HitData next=pending;
        Start(next);
      } else if(engine.Silent() && !fade) current={};
    }
  };
  std::array<Lane,4> pool_;
  uint64_t sequence_=0;

  Lane& Allocate(const HitData& hit) {
    Lane* available=nullptr;
    Lane* quietest=&pool_[0];
    for(auto& lane:pool_) {
      const auto& owner=lane.Owner();
      if(owner.slot==hit.slot && (hit.slot!=8 || owner.note==hit.note)) return lane;
      if(owner.slot<0) {
        const auto* old=lane.engine.recipe();
        if(!available || (available->fade && !lane.fade) ||
           (bool(available->fade)==bool(lane.fade) && old &&
            old->kind==hit.recipe->kind && old->model==hit.recipe->model))
          available=&lane;
      }
      if(lane.Score()<quietest->Score() ||
         (lane.Score()==quietest->Score() && lane.serial<quietest->serial))
        quietest=&lane;
    }
    return available ? *available : *quietest;
  }

 public:
  std::array<Slot,9> slots{};
  float scale=1;

  void Hit(int note,int velocity) {
    if(note<0 || note>127 || velocity<=0 || velocity>127) return;
    int s=SlotFor(note);
    const Slot& p=slots[s];
    if(p.chokes>0 && p.chokes!=s+1)
      for(auto& lane:pool_) if(lane.Owner().slot==p.chokes-1) lane.Cut();
    const auto& recipe=kRecipes[std::clamp(p.sound,0,int(std::size(kRecipes))-1)];
    HitData hit{s,note,&recipe,{s==8 ? note-60.f : 0.f,HitGain(velocity),
                                p.tune,p.attack,p.decay,p.a,p.b,scale}};
    auto& lane=Allocate(hit);
    lane.serial=++sequence_;
    lane.Cut();
    if(lane.fade) lane.pending=hit;
    else lane.Start(hit);
  }

  void RenderSlots(SlotBlock& out) {
    out={};
    for(auto& lane:pool_) {
      const int s=lane.current.slot;
      if(s<0) continue;
      const bool stopping=lane.fade && lane.pending.slot<0;
      lane.Render(slots[s],out[s]);
      if(stopping && !lane.fade) {
        lane.engine.Stop();
        lane.current={};
      }
    }
  }
  void Reset() {
    for(auto& lane:pool_) {
      lane.engine.Stop();
      lane.current=lane.pending={};
      lane.fade=0;
    }
    sequence_=0;
  }
  bool Active() const {
    for(auto& lane:pool_) if(lane.current.slot>=0) return true;
    return false;
  }
  int Count(int slot) const {
    int count=0;
    for(auto& lane:pool_) count+=lane.Owner().slot==slot;
    return count;
  }
  bool HasNote(int note) const {
    for(auto& lane:pool_) if(lane.Owner().note==note) return true;
    return false;
  }
};
} // namespace drms
