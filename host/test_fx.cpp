#include "test_util.h"
#include "drms_fx.h"
using namespace drms;

float tone(float filter,float hz,float drive=0) {
  Channel c;
  Slot p;
  p.filter=filter;
  DriveCurve curve;
  curve.Update(drive,1);
  c.Update(p,1);
  double sum=0;
  for(int i=0;i<4410;++i) {
    float x=.35f*std::sin(i*(6.2831853f*hz/44100));
    float y=c.Process(x,curve);
    if(filter==.5f && drive==0) CHECK(x==y,"bypass");
    if(i>=2205) sum+=y*y;
  }
  return std::sqrt(sum/2205);
}
void CheckDriveOnHit(int sound) {
  auto engine=std::make_unique<Engine>();
  StrikeInput hit;
  hit.knob_a=hit.knob_b=.5f;
  engine->Strike(kRecipes[sound],hit);
  std::vector<float> samples;
  Block block;
  while(!engine->Silent() && samples.size()<441000) {
    engine->RenderBlock(block.data());
    samples.insert(samples.end(),block.begin(),block.end());
  }
  for(float amount:{.1f,.3f,.5f,.7f,.95f,1.f}) {
    DriveCurve curve;
    curve.Update(amount,1);
    double in=0,out=0;
    for(float x:samples) {
      float y=curve.Process(x,1);
      in+=x*x;
      out+=y*y;
    }
    double db=10*std::log10(out/in);
    CHECK(std::fabs(db)<3,"%s: Drive %g changes RMS by %.2f dB",kRecipes[sound].name,amount,db);
  }
}

int main() {
  CheckDriveOnHit(0);
  CheckDriveOnHit(2);
  CHECK(tone(.1f,5000)<.015f,"low pass");
  CHECK(tone(.9f,100)<.015f,"high pass");
  float ref=tone(.5f,200);
  for(float d:{.1f,.3f,.5f,.7f,.95f}) {
    float ratio=tone(.5f,200,d)/ref;
    CHECK(ratio>.708f&&ratio<1.413f,"drive %g: RMS ratio %g",d,ratio);
  }
  Channel c;
  Slot s;
  s.drive=0;
  c.Update(s,1);
  DriveCurve tape,overdrive,fuzz;
  fuzz.Update(1,1);
  CHECK(c.Process(.7f,fuzz)==.7f,"dry drive send");
  for(float edge:{.33f,.66f}) {
    float ratio=tone(.5f,200,edge+.001f)/tone(.5f,200,edge-.001f);
    CHECK(std::fabs(20*std::log10(ratio))<1,"drive continuity");
  }
  tape.Update(.2f,1);
  overdrive.Update(.5f,1);
  CHECK(tape.Process(.9f,1)>.5f && tape.Process(.9f,1)<.89f,"tape rounds peaks");
  CHECK(std::fabs(overdrive.Process(.9f,1)-.35f)<.00001f,"overdrive plateau");
  CHECK(std::fabs(fuzz.Process(.08f,1)-.25f)<.001f,"fuzz squares quiet signal");
  CHECK(c.Process(-.36f,fuzz)==-.36f,"negative bypass");
  float previous=1;
  for(float amount:{.2f,.5f,.8f,1.f}) {
    Compressor comp;
    comp.Update(amount);
    for(int i=0;i<4410;i++) comp.Detect(.85f);
    CHECK(comp.reduction<previous,"gain reduction at %g",amount);
    previous=comp.reduction;
    CHECK(std::fabs(comp.Wet(500))<=1,"wet ceiling");
  }
  std::array<Slot,9> slots{};
  slots[0].pan=-1;
  slots[1].pan=1;
  slots[0].squash=0;
  SlotBlock in{};
  in[0].fill(.85f);
  in[1].fill(.02f);
  Mixer mix,dry,solo;
  Stereo a{},b{},h{};
  for(int i=0;i<400;i++) {
    mix.Render(in,slots,0,.7f,1,a);
    dry.Render(in,slots,0,0,1,b);
    auto hats=in;
    hats[0]={};
    solo.Render(hats,slots,0,.7f,1,h);
  }
  CHECK(a[0]==b[0] && a[0][0]==.85f,"dry kick unchanged");
  CHECK(h[0][0]==0,"pan isolation");
  CHECK(a[1][0]>0 && a[1][0]<.5f*h[1][0],"kick ducks wet hat");
  slots[1].squash=.5f;
  Mixer parallel;
  Stereo blend;
  for(int i=0;i<400;i++) parallel.Render(in,slots,0,.7f,1,blend);
  CHECK(std::fabs(blend[1][0]-(a[1][0]+b[1][0])*.5f)<1e-5f,"parallel send");
  slots[1].squash=0;
  Mixer zero;
  zero.Render(in,slots,0,1,1,a);
  CHECK(a==b,"all dry sends");
  Mixer half;
  half.Render(in,slots,0,0,.5f,h);
  CHECK(h[0][0]==.425f && h[1][0]==.01f,"master volume");
  // Even two individually dry signals must share one nonlinear curve.
  slots[2].pan=-1;
  slots[2].squash=0;
  in[2].fill(-.25f);
  auto master=[&](float saturation,float level) {
    Stereo result;
    Mixer m;
    m.Render(in,slots,0,0,level,result,saturation);
    return result;
  };
  auto clean=master(0,1), warm=master(.5f,1), hot=master(1,1);
  CHECK(clean[0][0]==.85f-.25f && clean[1][0]==.02f,"Saturate bypass");
  CHECK(clean[0][0]>warm[0][0] && warm[0][0]>hot[0][0] && hot[0][0]>.2f,"rounded bus peaks");
  CHECK(hot[1][0]>clean[1][0] && hot[1][0]<.04f,"quiet detail");
  CHECK(master(1,.5f)[0][0]==hot[0][0]*.5f,"saturate before volume");
  in[0].fill(.6f);
  in[2].fill(0);
  CHECK(std::abs(master(1,1)[0][0]-hot[0][0])<1e-6f,"saturate after sum");
  in[0].fill(-.6f);
  CHECK(std::abs(master(1,1)[0][0]+hot[0][0])<1e-6f,"symmetric saturation");
  // Two hard-panned drums must see the same smoothed drive on every
  // block. A bypassed master must start moving on the first edit.
  Mixer driveSweep;
  std::array<Slot,9> pair{};
  pair[0].pan=-1;
  pair[1].pan=1;
  SlotBlock same{};
  same[0].fill(.65f);
  same[1]=same[0];
  driveSweep.Render(same,pair,0,0,1,a);
  for(float target : {1.f,.25f,0.f}) {
    driveSweep.Render(same,pair,target,0,1,b);
    CHECK(b[0]==b[1] && b!=a,"shared drive slew");
    a=b;
  }
  Mixer sweep;
  sweep.Render(in,slots,0,0,1,a,0);
  sweep.Render(in,slots,0,0,1,b,1);
  CHECK(a[0][0]<b[0][0] && b[0][0]<-hot[0][0],"smooth saturation");
  for(int i=0;i<300;i++) sweep.Render(in,slots,0,0,1,b,0);
  CHECK(a==b,"saturate returns to exact bypass");
  auto instrument=std::make_unique<Instrument>();
  for(float squash:{0.f,1.f}) {
    instrument->squash=squash;
    instrument->kit.Hit(60,127);
    instrument->Render(a);
    auto first=a;
    int blocks=0;
    while(instrument->Active() && ++blocks<50000) instrument->Render(a);
    CHECK(blocks<50000,"sleep");
    instrument->Render(a);
    CHECK(a==Stereo{},"silent while idle");
    instrument->kit.Hit(60,127);
    instrument->Render(a);
    CHECK(a==first,"wake");
    instrument->Reset();
  }
  std::printf("FX: %d failures\n",g_failures);
  return g_failures!=0;
}
