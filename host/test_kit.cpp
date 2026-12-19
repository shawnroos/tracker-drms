#include "test_util.h"
#include "drms_kit.h"

using namespace drms;

static void CheckKitAxis() {
  std::array<Slot,9> slots{};
  KitAxis<&Slot::c> axis;
  for(int i=0;i<9;i++) axis.SetLocal(slots,i,i/8.f);
  for(float amount : {1.f,-1.f,.5f,-.5f,0.f}) {
    axis.SetMaster(slots,amount);
    for(int i=0;i<9;i++) {
      float expected=(i/8.f)*(1-std::fabs(amount))+std::max(amount,0.f);
      CHECK(slots[i].c==expected,"relative kit sweep slot %d",i);
      CHECK(slots[i].a==.5f && slots[i].b==.5f,"other axes stay put");
    }
  }
  axis.SetMaster(slots,-.5f);
  axis.SetLocal(slots,8,.75f);
  CHECK(slots[8].c==.375f && slots[7].c==.4375f,"edit local under macro");
  axis.SetMaster(slots,0);
  CHECK(slots[8].c==.75f,"neutral restores latest local");
}

static void CheckFlamGaps() {
  auto kit=std::make_unique<Kit>();
  kit->expression.strokes=true;
  auto& slot=kit->slots[4];
  slot.a=slot.b=1;
  for (int id=0;id<kNumRecipes;++id) {
    const auto& r=kRecipes[id];
    if (r.kind!=SourceKind::kGenerator || r.type!=SoundType::kClap) continue;
    slot.sound=id;
    for (float crowd:{0.f,.5f,1.f}) for (int velocity:{10,72,127}) {
      kit->Reset();
      slot.c=crowd;
      kit->Hit(68,velocity);
      float grace=0,main=0;
      SlotBlock audio;
      for (int block=0;block<140;++block) {
        kit->RenderSlots(audio);
        for (float x:audio[4]) {
          if (block<20) grace+=x*x;
          if (block>=103) main+=x*x; // 28 ms after the grace note
        }
      }
      CHECK(grace>1e-7f && main>1e-7f,"flam main hit: %s Crowd %g velocity %d",r.name,crowd,velocity);
    }
  }
}

int main() {
  CheckKitAxis();
  CheckFlamGaps();
  constexpr int keys[] = {0,0,1,1,2,3,3,4,4,5,5,6,7};
  for (int n=0;n<128;n++)
    CHECK(SlotFor(n)==(n>=60 && n<=72 ? keys[n-60] : 8), "note %d",n);

  auto kit = std::make_unique<Kit>();
  auto& k=*kit;
  SlotBlock out{};
  auto run=[&](int blocks) {
    while(blocks--) k.RenderSlots(out);
  };
  auto audible=[&](int slot) {
    for(float s:out[slot]) if(std::abs(s)>1e-6f) return true;
    return false;
  };
  auto reset=[&] {
    k.Reset();
    for(auto& p:k.slots) p=Slot{};
    k.scale=1;
  };
  reset();
  k.slots[8].sound=8;
  for(int n=54;n<58;n++) k.Hit(n,n==55?10:127);
  run(84);
  CHECK(k.Count(8)==4,"four pitched notes");
  k.Hit(60,127);
  run(9);
  CHECK(!k.HasNote(55) && k.Count(8)==3 && audible(0),"quietest tom stolen");
  reset();
  for(int n=50;n<=54;n++) k.Hit(n,127);
  CHECK(!k.HasNote(50) && k.Count(8)==4,"oldest tie");
  k.Hit(54,100);
  CHECK(k.Count(8)==4 && k.HasNote(51),"same pitch retriggers");
  k.Hit(60,127);
  k.Hit(62,127);
  run(12);
  CHECK(audible(0)&&audible(1),"same-step hits retained");
  reset();
  k.Hit(60,15);
  for(int i=52;i<55;i++) k.Hit(i,127);
  run(80);
  k.Hit(62,127);
  CHECK(!k.Count(0),"quiet fixed slot stolen");
  k.Hit(63,90);
  k.Hit(61,127);
  run(10);
  CHECK(audible(0)&&audible(1)&&k.Count(1)==1,"pending retrigger and stolen slot reuse");

  reset();
  k.slots[2].chokes=4;
  k.slots[3].chokes=3;
  for(int first:{64,65}) {
    k.Hit(first,127);
    k.Hit(129-first,127);
    run(12);
    CHECK(!audible(SlotFor(first)) && audible(SlotFor(129-first)),"mutual order %d",first);
  }
  k.Hit(65,127);
  run(24);
  CHECK(audible(3),"open ringing");
  k.Hit(64,127);
  run(11);
  CHECK(!audible(3)&&audible(2),"choke within 3 ms");
  reset();
  k.slots[0].chokes=2;
  k.slots[1].chokes=3;
  k.Hit(62,127);
  k.Hit(64,127);
  k.Hit(60,127);
  run(10);
  CHECK(!audible(1)&&audible(2),"non-transitive");
  k.slots[0].chokes=1;
  k.Hit(61,127);
  run(10);
  CHECK(audible(0)&&k.Count(0)==1,"self choke");
  reset();
  for(int i=50;i<54;i++) k.Hit(i,127);
  k.slots[0].chokes=9;
  k.Hit(60,0);
  k.Hit(200,127);
  CHECK(k.Count(8)==4 && !k.Count(0),"invalid hit ignored");
  k.Hit(60,127);
  run(12);
  CHECK(!audible(8)&&audible(0),"choke all toms");

  reset();
  k.Hit(60,127);
  run(100);
  for(int n=51;n<=53;n++) k.Hit(n,2);
  k.Hit(62,90);
  CHECK(!k.Count(0) && k.Count(8)==3,"recent hits protected");
  k.slots[2].chokes=2;
  k.Hit(64,127);
  run(12);
  CHECK(!k.Count(1) && !audible(1) && audible(2),"queued hit cancelled by choke");
  reset();
  k.Hit(60,127);
  run(20);
  k.Hit(60,127);
  k.slots[0].sound=1;
  k.slots[0].attack=1;
  k.scale=.25f;
  run(9);
  auto queued=out;
  reset();
  k.Hit(60,127);
  run(1);
  CHECK(out==queued && audible(0),"queued hit retains strike parameters");

  reset();
  k.Hit(60,127);
  run(15);
  k.slots[0].sound=1;
  k.scale=0.25f;
  run(1);
  SlotBlock tail=out;
  reset();
  k.Hit(60,127);
  run(16);
  CHECK(out==tail && audible(0),"sound and scale latched");
  k.slots[0].sound=1;
  k.Hit(60,127);
  run(16);
  CHECK(out!=tail,"new sound on next hit");
  Engine snare;
  StrikeInput reference;
  reference.knob_a=reference.knob_b=.5f;
  snare.Strike(kRecipes[1],reference);
  Block expected;
  for(int i=0;i<8;i++) snare.RenderBlock(expected.data());
  CHECK(out[0]==expected,"selected recipe after retrigger");
  CHECK(std::abs(HitGain(40)-0.09920f)<0.0001f && HitGain(127)==1,"velocity curve");
  CHECK(HitGain(1)>0.031 && HitGain(1)<0.032,"velocity floor");
  run(30000);
  CHECK(!k.Active()&&!audible(0),"idle");
  reset();
  k.Hit(60,127);
  run(25);
  k.slots[0].pitch_env=24;
  k.slots[0].pitch_decay_ms=35;
  k.Hit(60,127);
  // A queued hit owns its initial pitch and time, not the next row's.
  k.slots[0].pitch_env=0;
  k.slots[0].pitch_decay_ms=1;
  run(24);
  auto bent=out[0];
  reset();
  k.slots[0].pitch_env=24;
  k.slots[0].pitch_decay_ms=35;
  k.Hit(60,127);
  run(16);
  CHECK(out[0]==bent && audible(0),"queued pitch latched");
  reset();
  k.Hit(60,127);
  run(16);
  CHECK(out[0]!=bent,"pitch routed to slot");

  for (int sound : {9,10,90,93}) {
    auto attack = [&](bool steal) {
      reset();
      k.slots[0].sound = k.slots[1].sound = sound;
      if (steal) {
        k.slots[0].level = 0;
        k.slots[0].tune = -1;
        k.Hit(60,127);
        for (int n : {64,65,67}) k.Hit(n,127);
        run(90);
      }
      k.Hit(62,127);
      if (steal) run(8);
      std::array<Block,64> result;
      for (auto& block : result) {
        run(1);
        block = out[1];
      }
      return result;
    };
    const auto fresh = attack(false);
    const auto stolen = attack(true);
    CHECK(fresh == stolen && fresh != decltype(fresh){}, "fresh stolen owner %d",sound);
  }
  // Every recipe responds to velocity; at the reference velocity it nulls.
  for (int sound=0;sound<kNumRecipes;++sound) {
    auto strike = [&](int velocity,float touch) {
      reset();
      k.slots[0].sound=sound;
      k.expression.touch=touch;
      k.Hit(60,velocity);
      std::array<Block,96> result;
      for(auto& block:result) {
        run(1);
        block=out[0];
        for(float sample:block) CHECK(std::isfinite(sample),"finite hit %d",sound);
      }
      return result;
    };
    CHECK(strike(90,1)==strike(90,0),"Touch reference %d",sound);
    for(int v:{60,120}) CHECK(strike(v,1)!=strike(v,0),"Touch response %d at %d",sound,v);
  }
  // Check the delayed strike separately from the live edit: an edit
  // after Note On must not rewrite the queued clap's burst count.
  auto crowd = [&](float atHit,float afterHit,float live) {
    reset();
    k.slots[4].sound=4;
    k.Hit(67,90);
    run(20);
    k.slots[4].c=atHit;
    k.Hit(67,90);
    k.slots[4].c=afterHit;
    run(8);
    k.slots[4].c=live;
    std::array<Block,260> result;
    for(auto& block:result) { run(1); block=out[4]; }
    return result;
  };
  CHECK(crowd(0,1,0)==crowd(0,0,0),"queued Crowd latches the strike");
  CHECK(crowd(0,1,1)!=crowd(1,1,1),"third knob at strike");
  CHECK(crowd(1,1,0)!=crowd(1,1,1),"third knob live");
  auto queuedClap = [&](bool change, bool edit) {
    reset();
    k.expression={1,.7f,true};
    k.slots[4].sound=4;
    k.Hit(67,90);
    run(25);
    k.Hit(68,72);
    if(change) k.expression={};
    run(10);
    if(edit) k.slots[4].b=.9f;
    std::array<Block,180> result;
    for(auto& block:result) { run(1); block=out[4]; }
    return result;
  };
  const auto flam=queuedClap(false,false);
  CHECK(flam==queuedClap(true,false),"queued expression latched");
  CHECK(flam!=queuedClap(true,true),"live knobs under expression");
  auto energy=[&](int start) {
    float sum=0;
    for(int i=start;i<start+10;i++)
      for(float x:flam[i]) sum+=x*x;
    return sum;
  };
  CHECK(energy(0)>1e-5f && energy(101)>100*energy(90),"delayed clap cluster");
  std::printf("Kit: %d failures\n",g_failures);
  return g_failures!=0;
}
