#pragma once
#include <array>
#include "drms_expression.h"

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
  float a=.5f,b=.5f,c=.5f,tune=0,attack=0,decay=.5f;
  float level=1,pan=0,filter=.5f,drive=1,squash=1;
  float pitch_env=0, pitch_decay_ms=12;
};
using Block=std::array<float,kBlockSamples>;
using SlotBlock=std::array<Block,9>;

// Tracker macros only store six modifiers. One Kit control drives nine
// positions here, when a control changes, never inside the sample loop.
// Keep the patch's local values separate so a sweep cannot overwrite them.
template<float Slot::*knob>
class KitAxis {
  std::array<float,9> local;
  float amount=0;
  float Map(float base) const {
    return base+amount*(amount<0 ? base : 1-base);
  }
 public:
  KitAxis() { local.fill(.5f); }
  void SetLocal(std::array<Slot,9>& slots,int index,float value) {
    local[index]=value;
    slots[index].*knob=Map(value);
  }
  void SetMaster(std::array<Slot,9>& slots,float value) {
    amount=std::clamp(value,-1.f,1.f);
    for(size_t i=0;i<local.size();++i) slots[i].*knob=Map(local[i]);
  }
};

class Kit {
  static constexpr int fadeSamples=8*kBlockSamples;
  struct HitData {
    int slot=-1,note=-1;
    const Recipe* recipe=nullptr;
    StrikeInput input{};
    KnobOffsets offset{};
  };
  class Lane {
    enum class State { Idle, Playing, Fading };
    Engine engine;
    State state = State::Idle;
    HitData current, pending;
    int remaining = 0;
    unsigned age = 0;
    float peak = 0;
    float a = 0, b = 0, c = .5f;

    // A retrigger keeps the same owner's oscillator phase. A different
    // slot, pitched note or recipe must not inherit the outgoing voice.
    void Start(const HitData& hit) {
      if (!SameOwner(current, hit) || current.recipe != hit.recipe)
        engine.Stop();
      current = hit;
      pending = {};
      age = 0;
      peak = 0;
      a = hit.input.knob_a;
      b = hit.input.knob_b;
      c = hit.input.knob_c;
      auto strike = hit.input;
      strike.knob_a = hit.offset.A(a);
      strike.knob_b = hit.offset.B(b);
      engine.Strike(*hit.recipe, strike);
      state = State::Playing;
    }

    static bool SameOwner(const HitData& owner, const HitData& hit) {
      return owner.slot==hit.slot && (hit.slot!=8 || owner.note==hit.note);
    }

   public:
    uint64_t serial = 0;
    bool Active() const { return state != State::Idle; }
    const HitData& Owner() const {
      return state == State::Fading ? pending : current;
    }
    bool Owns(const HitData& hit) const { return SameOwner(Owner(), hit); }
    int Availability(const Recipe& wanted) const {
      if (Owner().slot >= 0) return 0;
      const auto* old = engine.recipe();
      const bool warm = old && old->kind == wanted.kind && old->model == wanted.model;
      return (Active() ? 1 : 3) + int(warm);
    }
    float Score() const {
      return state == State::Fading || age*kBlockSamples<882 ? 1000.f : peak;
    }
    void Reset() {
      engine.Stop();
      current = pending = {};
      state = State::Idle;
    }
    void Cut() {
      pending = {};
      if (state != State::Playing) return;
      if (!age) return Reset();
      state = State::Fading;
      remaining = fadeSamples;
    }
    void Schedule(const HitData& hit, uint64_t order) {
      serial = order;
      Cut();
      if (state == State::Fading) pending = hit;
      else Start(hit);
    }
    void Render(const std::array<Slot,9>& slots, SlotBlock& out) {
      if (!Active()) return;
      const auto& settings = slots[current.slot];
      auto& dst = out[current.slot];
      if (a != settings.a || b != settings.b || c != settings.c) {
        a = settings.a;
        b = settings.b;
        c = settings.c;
        engine.SetKnobs(current.offset.A(a),current.offset.B(b),c);
      }
      Block samples;
      engine.RenderBlock(samples.data());
      peak *= .98f;
      for (size_t i=0; i<samples.size(); ++i) {
        float x = samples[i];
        if (state == State::Fading) x *= float(remaining--)/fadeSamples;
        dst[i] += x;
        peak = std::max(peak,std::fabs(x)*settings.level);
      }
      ++age;
      if (state == State::Fading) {
        if (remaining) return;
        if (pending.slot < 0) return Reset();
        const HitData next = pending;
        Start(next);
      } else if (engine.Silent()) {
        Reset();
      }
    }
  };
  std::array<Lane,4> pool_;
  uint64_t sequence_=0;

  Lane& Allocate(const HitData& hit) {
    Lane* available = nullptr;
    int best = 0;
    Lane* quietest = &pool_[0];
    for (auto& lane : pool_) {
      if (lane.Owns(hit)) return lane;
      const int rank = lane.Availability(*hit.recipe);
      if (rank > best) {
        available = &lane;
        best = rank;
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
  Expression expression;

  void Hit(int note,int velocity) {
    if(note<0 || note>127 || velocity<=0 || velocity>127) return;
    int s=SlotFor(note);
    const Slot& p=slots[s];
    if(p.chokes>0 && p.chokes!=s+1)
      for(auto& lane:pool_) if(lane.Owner().slot==p.chokes-1) lane.Cut();
    const auto& recipe=kRecipes[std::clamp(p.sound,0,int(std::size(kRecipes))-1)];
    HitData hit{s,note,&recipe,{s==8 ? note-60.f : 0.f,HitGain(velocity),
                                p.tune,p.attack,p.decay,p.a,p.b,scale,
                                p.pitch_env,p.pitch_decay_ms}};
    hit.input.knob_c=p.c;
    hit.offset=expression.Apply(recipe,hit.input,note,velocity);
    Allocate(hit).Schedule(hit, ++sequence_);
  }

  void RenderSlots(SlotBlock& out) {
    out = {};
    for (auto& lane : pool_) lane.Render(slots, out);
  }
  void Reset() {
    for (auto& lane : pool_) lane.Reset();
    sequence_=0;
  }
  bool Active() const {
    for(auto& lane:pool_) if(lane.Active()) return true;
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
