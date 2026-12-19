// Listen for each model's defining behaviour before the mixer and envelope.
#include "test_util.h"
#include "drms_original.h"

namespace {
using Hit=std::vector<float>;
Hit Render(const char* name,float a,float b,bool grace=false,float c=.5f) {
  for (const auto& r : drms::kRecipes) {
    if (std::strcmp(r.name,name)) continue;
    drms::OriginalSource source;
    float v[drms::kNumValues];
    drms::MapKnobs(r,a,b,v);
    drms::Characterize(r,c,false,v);
    source.Strike(r,r.home_pitch,grace);
    Hit hit(13230+6); // 300 ms, rounded up to a 12-sample boundary.
    for (size_t i=0;i<hit.size();i+=12) source.Render(v,0,hit.data()+i,12);
    return hit;
  }
  std::abort();
}

// Project onto a single frequency with a Hann window. Measure the notes
// actually heard, independently of the model's ratio constants.
double Tone(const Hit& hit,double hz) {
  double x=0,y=0;
  constexpr double tau=6.283185307179586;
  for (size_t i=0;i<hit.size();++i) {
    const double sample=hit[i]*(1-std::cos(tau*i/hit.size()));
    x+=sample*std::cos(tau*i*hz/kSampleRate);
    y+=sample*std::sin(tau*i*hz/kSampleRate);
  }
  return std::hypot(x,y)/hit.size();
}
}

int main() {
  auto dry=Render("Tea Towel",1,0), open=Render("Tea Towel",0,0);
  CHECK(Rms(open,2000,4000)>2*Rms(dry,2000,4000),"Cloth damps the head");
  CHECK(Brightness(Render("Tea Towel",1,1))>4*Brightness(dry),"wire buzz survives damping");

  auto tight=Render("Seed Pod",.5f,0), loose=Render("Seed Pod",.5f,1);
  CHECK(Rms(tight,0,12)>.025 && Rms(loose,0,12)>.025 &&
        Rms(tight,1000)>1.3*Rms(loose,1000),
        "Throw separates collisions without moving the downbeat");
  auto dome=Render("Bell & Bow",0,.5f), edge=Render("Bell & Bow",1,.5f);
  CHECK(Tone(dome,987.77)>2*Tone(edge,987.77) && Brightness(edge)>Brightness(dome),
        "ride dome has a clearer fundamental");

  auto latch=Render("Latch",1,1);
  CHECK(Rms(latch,1544,1620)>5*Rms(latch,1200,1400),"second latch contact");
  auto flam=Render("Finger Snap",.5f,.5f,true);
  CHECK(Rms(flam,0,100)>.05 && Rms(flam,1235,1320)>5*Rms(flam,900,1100),
        "snap has a separate main contact after grace");

  auto bass=Render("Palm Bass",.5f,0);
  CHECK(Tone(bass,82.41)>.1 && Tone(bass,164.81)>.02 &&
        Rms(bass,4400)>2*Rms(Render("Palm Bass",.5f,1),4400),"tuned string with palm damping");
  auto triad=Render("Dub Chord",0,1), ninth=Render("Dub Chord",1,1);
  CHECK(Tone(triad,164.81)>.09 && Tone(triad,196)>.05 && Tone(triad,246.94)>.05,
        "Dub Chord plays an E minor triad");
  CHECK(Tone(triad,370)<.005 && Tone(ninth,370)>.05 && Tone(ninth,293.66)>.05 &&
        Tone(ninth,164.81)>.09,"ninth opens over a stable root");
  auto up=Render("Dub Chord",1,1,false,1),down=Render("Dub Chord",1,1,false,0);
  auto attack=[](const Hit& x){return Hit(x.begin(),x.begin()+440);};
  CHECK(Tone(attack(up),164.81)>3*Tone(attack(up),370) &&
        Tone(attack(down),370)>3*Tone(attack(down),164.81),"strum direction");
  CHECK(Tone(up,164.81)>.09 && Tone(down,164.81)>.09,"strum preserves root");
  return Finish("ORIGINAL MODELS");
}
