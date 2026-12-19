// Tests for the sound sources: every recipe struck and rendered through one
// Engine. Built with AddressSanitizer and UBSan by `make test`.
// `test_sources --bench` prints the cost of one 12-sample block per recipe.

#include <chrono>
#include <cstring>
#include <memory>

#include "drms_sounds.h"
#include "drms_source.h"
#include "test_util.h"

namespace {

using drms::Engine;
using drms::Recipe;
using drms::StrikeInput;
constexpr int kBlock = 12;

const Recipe* Find(const char* name) {
  for (const Recipe& r : drms::kRecipes) {
    if (std::strcmp(r.name, name) == 0) return &r;
  }
  std::printf("  no recipe named %s\n", name);
  std::exit(2);
}

std::unique_ptr<Engine> NewEngine() { return std::make_unique<Engine>(); }

// Renders `blocks` blocks and appends them to `out`.
void Render(Engine& e, int blocks, std::vector<float>& out) {
  Buffer b(kBlock);
  for (int i = 0; i < blocks; ++i) {
    e.RenderBlock(b.get());
    out.insert(out.end(), b.get(), b.get() + kBlock);
  }
}

std::vector<float> RenderSeconds(Engine& e, double seconds) {
  std::vector<float> out;
  Render(e, static_cast<int>(seconds * kSampleRate / kBlock), out);
  return out;
}

double Peak(const std::vector<float>& x, size_t from = 0, size_t to = ~size_t{0}) {
  to = std::min(to, x.size());
  double p = 0.0;
  for (size_t i = from; i < to; ++i) p = std::max(p, static_cast<double>(std::fabs(x[i])));
  return p;
}

bool AllFinite(const std::vector<float>& x) {
  for (float v : x) {
    if (!std::isfinite(v)) return false;
  }
  return true;
}

// Index just past the last sample whose magnitude exceeds `level`.
size_t RingEnd(const std::vector<float>& x, double level) {
  for (size_t i = x.size(); i > 0; --i) {
    if (std::fabs(x[i - 1]) > level) return i;
  }
  return 0;
}

double Db(double x) { return 20.0 * std::log10(std::max(x, 1e-12)); }

StrikeInput Hit() {
  StrikeInput in;
  in.gain = 1.0f;
  in.decay = 0.5f;
  in.knob_a = 0.5f;
  in.knob_b = 0.5f;
  return in;
}

// --- each recipe renders audibly, then reports silence ---------------------
void TestEveryRecipeSoundsThenSilences() {
  std::printf("[every recipe sounds, then reports silence]\n");
  for (const Recipe& r : drms::kRecipes) {
    auto e = NewEngine();
    CHECK(e->Silent(), "%s: a new engine starts silent", r.name);
    e->Strike(r, Hit());
    CHECK(!e->Silent(), "%s: not silent right after a strike", r.name);
    std::vector<float> x;
    int blocks = 0;
    while (!e->Silent() && blocks < 10 * 44100 / kBlock) {
      Render(*e, 1, x);
      ++blocks;
    }
    CHECK(AllFinite(x), "%s: non-finite output", r.name);
    CHECK(Peak(x) > 0.05, "%s: peak %.4f is not audible", r.name, Peak(x));
    CHECK(Peak(x) < 4.0, "%s: peak %.4f is too hot", r.name, Peak(x));
    CHECK(e->Silent(), "%s: still sounding after 10 s", r.name);
    std::vector<float> tail = RenderSeconds(*e, 0.1);
    CHECK(Peak(tail) == 0.0, "%s: a silent engine must write zeros", r.name);
    std::printf("  %-12s peak %.3f, silent after %.2f s\n", r.name, Peak(x),
                x.size() / kSampleRate);
  }
}

// --- two strikes of one recipe, 2 s apart, are identical -------------------
void TestStrikesAreIdentical() {
  std::printf("[two strikes 2 s apart are identical]\n");
  for (const char* name : {"Analog Kick", "Closed Hat", "Floor Tom", "Clap", "Cowbell",
                           "Tea Towel", "Seed Pod", "Bell & Bow", "Latch", "Palm Bass", "Dub Chord"}) {
    const Recipe& r = *Find(name);
    auto e = NewEngine();
    e->Strike(r, Hit());
    std::vector<float> first = RenderSeconds(*e, 2.0);
    // Disturb the global generator in between: a render must not depend on it.
    for (int i = 0; i < 1000; ++i) stmlib::Random::GetWord();
    e->Strike(r, Hit());
    std::vector<float> second = RenderSeconds(*e, 2.0);
    CHECK(Peak(first) > 0.05, "%s: first strike silent", name);
    CHECK(first.size() == second.size() &&
              std::memcmp(first.data(), second.data(), first.size() * sizeof(float)) == 0,
          "%s: the two strikes differ", name);
  }
}

// --- Decay: 20 % rings for less time than 80 % -----------------------------
void TestDecayShortensRinging() {
  std::printf("[Decay 20 %% rings shorter than 80 %%]\n");
  for (const char* name : {"Analog Kick", "Closed Hat", "Floor Tom", "Wood Block", "FM Zap",
                           "Clap", "Cowbell"}) {
    const Recipe& r = *Find(name);
    double ring[2];
    int k = 0;
    for (float decay : {0.2f, 0.8f}) {
      auto e = NewEngine();
      StrikeInput in = Hit();
      in.decay = decay;
      e->Strike(r, in);
      ring[k++] = RingEnd(RenderSeconds(*e, 4.0), 0.003) / kSampleRate;
    }
    std::printf("  %-12s rings %.3f s at 20 %%, %.3f s at 80 %%\n", name, ring[0], ring[1]);
    CHECK(ring[0] > 0.0 && ring[0] < ring[1], "%s: %.3f s at 20%% vs %.3f s at 80%%", name,
          ring[0], ring[1]);
  }
}

// --- Decay Scale multiplies the decay --------------------------------------
void TestDecayScale() {
  std::printf("[Decay Scale]\n");
  for (const char* name : {"Analog Kick", "FM Zap", "Clap"}) {
    const Recipe& r = *Find(name);
    double ring[2];
    int k = 0;
    for (float scale : {0.5f, 2.0f}) {
      auto e = NewEngine();
      StrikeInput in = Hit();
      in.decay = 0.4f;
      in.decay_scale = scale;
      e->Strike(r, in);
      ring[k++] = RingEnd(RenderSeconds(*e, 4.0), 0.003) / kSampleRate;
    }
    CHECK(ring[0] < ring[1], "%s: scale 0.5 rings %.3f s, scale 2 rings %.3f s", name, ring[0],
          ring[1]);
  }
}

// --- a voice source struck twice a few samples apart gives two attacks -----
// Block RMS of a short noise burst: two separate bursts leave a dip between
// two peaks. The strikes are 36 samples apart: engines are struck between
// 12-sample blocks.
std::vector<double> BlockRms(const std::vector<float>& x) {
  std::vector<double> r;
  for (size_t i = 0; i + kBlock <= x.size(); i += kBlock) {
    r.push_back(Rms(x, i, i + kBlock));
  }
  return r;
}

void TestVoiceRetrigger() {
  std::printf("[voice source struck twice 36 samples apart]\n");
  // A short, loud blip: Decay at its minimum on the FM recipe.
  const Recipe& r = *Find("FM Zap");
  StrikeInput in = Hit();
  in.decay = 0.0f;  // 40 ms to -60 dB
  in.gain = 1.0f;

  auto count = [&](bool twice, int gap_blocks) {
    auto e = NewEngine();
    std::vector<float> x;
    e->Strike(r, in);
    Render(*e, gap_blocks, x);
    if (twice) e->Strike(r, in);
    Render(*e, 60, x);
    // Count onset events: a jump in block RMS by more than 6 dB.
    std::vector<double> rms = BlockRms(x);
    int onsets = 0;
    double floor_level = 0.002;
    for (size_t i = 1; i < rms.size(); ++i) {
      if (rms[i] > floor_level && rms[i] > 2.0 * rms[i - 1]) ++onsets;
    }
    return onsets;
  };
  const int single = count(false, 3);
  const int twice = count(true, 3);
  std::printf("  onsets: single %d, struck twice %d\n", single, twice);
  CHECK(single >= 1, "no attack from a single strike");
  CHECK(twice > single, "second strike produced no new attack (%d vs %d)", twice, single);
}

// --- Tune: tom at +12 is one octave above Tune 0 ---------------------------
// Frequency from interpolated positive-going zero crossings.
double CrossingFrequency(const std::vector<float>& x, size_t from, size_t to) {
  double first = -1.0, last = -1.0;
  int n = 0;
  for (size_t i = std::max<size_t>(from, 1); i < to && i < x.size(); ++i) {
    if (x[i - 1] < 0.0f && x[i] >= 0.0f) {
      const double t = (i - 1) + (0.0 - x[i - 1]) / (static_cast<double>(x[i]) - x[i - 1]);
      if (first < 0.0) first = t;
      last = t;
      ++n;
    }
  }
  return n > 2 ? (n - 1) * kSampleRate / (last - first) : 0.0;
}

void TestTuning() {
  std::printf("[Tune +12 on the tom is one octave up]\n");
  const Recipe& r = *Find("Floor Tom");
  double f[3];
  int k = 0;
  for (float tune : {-1.0f, 0.0f, 1.0f}) {
    auto e = NewEngine();
    StrikeInput in = Hit();
    in.tune = tune;
    in.knob_a = 0.0f;  // no pitch punch
    e->Strike(r, in);
    std::vector<float> x = RenderSeconds(*e, 0.4);
    f[k++] = CrossingFrequency(x, static_cast<size_t>(0.05 * kSampleRate),
                               static_cast<size_t>(0.3 * kSampleRate));
  }
  const double up = 1200.0 * std::log2(f[2] / f[1]);
  const double down = 1200.0 * std::log2(f[0] / f[1]);
  std::printf("  %.1f Hz at -12, %.1f Hz at 0, %.1f Hz at +12 (%.1f and %.1f cents)\n", f[0],
              f[1], f[2], down, up);
  CHECK(std::fabs(up - 1200.0) < 20.0, "+12 is %.1f cents above Tune 0", up);
  CHECK(std::fabs(down + 1200.0) < 20.0, "-12 is %.1f cents below Tune 0", down);
}

// --- clap: at least three envelope peaks in the first 40 ms ----------------
void TestClapBursts() {
  std::printf("[clap envelope shows three or more peaks in 40 ms]\n");
  const Recipe& r = *Find("Clap");
  auto e = NewEngine();
  StrikeInput in = Hit();
  e->Strike(r, in);
  std::vector<float> x = RenderSeconds(*e, 0.04);
  // Envelope follower: rectify, then a one-pole low-pass of about 1 ms.
  std::vector<double> env(x.size());
  double s = 0.0;
  for (size_t i = 0; i < x.size(); ++i) {
    s += (std::fabs(x[i]) - s) * 0.04;
    env[i] = s;
  }
  const double top = *std::max_element(env.begin(), env.end());
  // A peak counts when it is above 30 % of the top and the dip since the last
  // counted peak fell below 70 % of the lower of the two.
  int peaks = 0;
  double last_peak = 0.0, valley = 1e9;
  for (size_t i = 1; i + 1 < env.size(); ++i) {
    valley = std::min(valley, env[i]);
    const bool local_max = env[i] > env[i - 1] && env[i] >= env[i + 1];
    if (local_max && env[i] > 0.3 * top &&
        (peaks == 0 || valley < 0.7 * std::min(last_peak, env[i]))) {
      ++peaks;
      last_peak = env[i];
      valley = 1e9;
    }
  }
  std::printf("  %d peaks in 40 ms\n", peaks);
  CHECK(peaks >= 3, "only %d envelope peaks in the first 40 ms", peaks);
}

// --- cowbell: strongest partials sit on the two square frequencies ---------
double ToneLevel(const std::vector<float>& x, double hz) {
  double re = 0.0, im = 0.0;
  const size_t n = x.size();
  for (size_t i = 0; i < n; ++i) {
    const double w = 0.5 - 0.5 * std::cos(2.0 * M_PI * i / (n - 1));
    const double ph = 2.0 * M_PI * hz * i / kSampleRate;
    re += w * x[i] * std::cos(ph);
    im += w * x[i] * std::sin(ph);
  }
  return std::sqrt(re * re + im * im);
}

void TestCowbellSpectrum() {
  std::printf("[cowbell partials at the two square frequencies]\n");
  const Recipe& r = *Find("Cowbell");
  auto e = NewEngine();
  StrikeInput in = Hit();
  in.knob_a = 0.5f;
  in.knob_b = 0.0f;  // no detune: the squares sit at their base frequencies
  e->Strike(r, in);
  std::vector<float> x = RenderSeconds(*e, 0.1);
  std::vector<double> level;
  const int lo = 200, hi = 6000;
  for (int hz = lo; hz <= hi; ++hz) level.push_back(ToneLevel(x, hz));
  std::vector<std::pair<double, int>> peaks;
  for (size_t i = 1; i + 1 < level.size(); ++i) {
    if (level[i] > level[i - 1] && level[i] >= level[i + 1]) {
      peaks.push_back({level[i], lo + static_cast<int>(i)});
    }
  }
  std::sort(peaks.begin(), peaks.end(), std::greater<>());
  CHECK(peaks.size() >= 2, "fewer than two spectral peaks");
  if (peaks.size() >= 2) {
    const int a = std::min(peaks[0].second, peaks[1].second);
    const int b = std::max(peaks[0].second, peaks[1].second);
    std::printf("  strongest partials at %d Hz and %d Hz (squares at 540 and 800)\n", a, b);
    CHECK(std::fabs(a - 540.0) / 540.0 < 0.03, "lower partial %d Hz is not within 3%% of 540", a);
    CHECK(std::fabs(b - 800.0) / 800.0 < 0.03, "upper partial %d Hz is not within 3%% of 800", b);
  }
}

// --- the floor velocity still sounds: above -60 dB -------------------------
void TestVelocityFloor() {
  std::printf("[velocity at the floor stays above -60 dB]\n");
  const float floor_gain = std::pow(10.0f, -30.0f / 20.0f);
  for (const Recipe& r : drms::kRecipes) {
    auto e = NewEngine();
    StrikeInput in = Hit();
    in.gain = floor_gain;
    e->Strike(r, in);
    std::vector<float> x;
    while (!e->Silent() && x.size() < 10 * 44100) Render(*e, 1, x);
    std::printf("  %-12s peak %.1f dB\n", r.name, Db(Peak(x)));
    CHECK(Db(Peak(x)) > -60.0, "%s: peak %.1f dB at the floor velocity", r.name, Db(Peak(x)));
  }
}

// --- attack fades in; knobs move live; one engine plays any kind -----------
void TestAttackFade() {
  std::printf("[Attack fades the sound in]\n");
  for (const char* name : {"Analog Kick", "Clap", "FM Zap", "Wood Block"}) {
    const Recipe& r = *Find(name);
    double early[2];
    int k = 0;
    for (float attack : {0.0f, 1.0f}) {
      auto e = NewEngine();
      StrikeInput in = Hit();
      in.attack = attack;
      e->Strike(r, in);
      std::vector<float> x = RenderSeconds(*e, 0.1);
      // First 3 ms after the strike has landed.
      early[k++] = Peak(x, 0, static_cast<size_t>(0.003 * kSampleRate));
    }
    CHECK(early[1] < 0.3 * early[0], "%s: first 3 ms peak %.4f with attack vs %.4f without", name,
          early[1], early[0]);
  }
}

void TestMorphPaths() {
  for(const auto& r:drms::kRecipes) {
    auto strike=[&](bool morph,float a,float b,float c=.5f) {
      auto engine=NewEngine();
      auto in=Hit();
      in.morph=morph;
      in.knob_a=a;
      in.knob_b=b;
      in.knob_c=c;
      engine->Strike(r,in);
      return RenderSeconds(*engine,.08);
    };
    CHECK(strike(false,.5f,.5f)==strike(true,.5f,.5f),"%s: Morph centre",r.name);
    for(bool morph:{false,true}) {
      float prior[drms::kNumValues];
      drms::MapKnobs(r,.2f,.8f,prior);
      if (morph) drms::Morph(r,.2f,.8f,prior);
      float centre[drms::kNumValues];
      std::copy_n(prior,drms::kNumValues,centre);
      drms::Characterize(r,.5f,morph,centre);
      CHECK(std::equal(prior,prior+drms::kNumValues,centre),"%s: neutral third knob",r.name);
    }
    for(float c:{.25f,.75f})
      CHECK(strike(false,.5f,.5f,c)!=strike(true,.5f,.5f,c),"%s: third Morph path",r.name);
    for(bool first:{false,true}) {
      int changes=0;
      for(float x:{0.f,.25f,.75f,1.f}) {
        float a=first?x:.5f, b=first?.5f:x;
        if(strike(false,a,b)!=strike(true,a,b)) ++changes;
      }
      CHECK(changes>=2,"%s: Morph knob %c needs a second path",r.name,first?'A':'B');
    }
  }
}

void TestKnobsAreLive() {
  std::printf("[Knob A/B change a ringing sound]\n");
  for (const char* name : {"Analog Kick", "Closed Hat", "Wood Block", "Clap", "Cowbell",
                           "Heel Toe", "Seed Pod", "Cencerro", "Tss Kah", "Palm Bass", "Dub Chord"}) {
    const Recipe& r = *Find(name);
    std::vector<float> plain, moved;
    for (int variant = 0; variant < 2; ++variant) {
      auto e = NewEngine();
      StrikeInput in = Hit();
      in.knob_a = 0.0f;
      in.knob_b = 0.0f;
      e->Strike(r, in);
      std::vector<float>& x = variant ? moved : plain;
      Render(*e, 20, x);
      if (variant) e->SetKnobs(1.0f, 1.0f);
      Render(*e, 60, x);
    }
    double diff = 0.0;
    for (size_t i = 0; i < plain.size(); ++i) diff += std::fabs(plain[i] - moved[i]);
    CHECK(std::equal(plain.begin(), plain.begin() + 20 * kBlock, moved.begin()),
          "%s: output changed before the knobs moved", name);
    CHECK(diff > 0.5, "%s: moving the knobs changed nothing (%.4f)", name, diff);
  }
}

void TestOneEngineAnyKind() {
  std::printf("[one engine plays every kind in turn, and matches a fresh engine]\n");
  auto shared = NewEngine();
  for (int round = 0; round < 2; ++round) {
    for (const Recipe& r : drms::kRecipes) {
      shared->Strike(r, Hit());
      std::vector<float> a = RenderSeconds(*shared, 1.0);
      CHECK(AllFinite(a) && Peak(a) > 0.05, "%s: shared engine silent or non-finite", r.name);
      {
        auto fresh = NewEngine();
        fresh->Strike(r, Hit());
        std::vector<float> b = RenderSeconds(*fresh, 1.0);
        CHECK(std::memcmp(a.data(), b.data(), a.size() * sizeof(float)) == 0,
              "%s: output depends on what the engine played before", r.name);
      }
    }
  }
}

void TestLiveSpacingAndSingleDecay() {
  auto a = NewEngine();
  auto b = NewEngine();
  StrikeInput p = Hit();
  p.knob_a = 0;
  p.knob_b = .5f;
  a->Strike(*Find("Clap"), p);
  b->Strike(*Find("Clap"), p);
  RenderSeconds(*a, .004);
  RenderSeconds(*b, .004);
  a->SetKnobs(1, .5f);
  CHECK(RenderSeconds(*a,.04) != RenderSeconds(*b,.04), "live clap spacing");

  // With fixed FM settings, changing only the amp time must not change
  // the oscillator or gate. Remove the expected exponential to compare.
  a = NewEngine();
  b = NewEngine();
  p.decay = 0;
  a->Strike(*Find("FM Zap"),p);
  p.decay = 1;
  b->Strike(*Find("FM Zap"),p);
  auto fast=RenderSeconds(*a,.03);
  auto slow=RenderSeconds(*b,.03);
  double error=0;
  for (size_t i=0;i<fast.size();++i) {
    double expected=slow[i]*std::pow(.001, double(i)/44100*(1/.04-1/.6));
    error=std::max(error,std::abs(fast[i]-expected));
  }
  CHECK(error < .0001, "single FM amplitude decay, max error %.6g",error);
}

void TestNewOwner() {
  for (const char* name : {"Wood Block","FM Zap","Yah","Oh"}) {
    auto used=NewEngine();
    auto fresh=NewEngine();
    auto prior=Hit();
    prior.tune=-1;
    prior.decay=1;
    const Recipe& r=*Find(name);
    used->Strike(r,prior);
    RenderSeconds(*used,.052);
    used->Stop();
    auto next=Hit();
    next.tune=1;
    used->Strike(r,next);
    fresh->Strike(r,next);
    CHECK(RenderSeconds(*used,.12)==RenderSeconds(*fresh,.12),"%s inherited prior owner",name);
  }
}

void TestPitchDrop() {
  for (float ms : {1.f,12.f,100.f}) {
    drms::PitchDrop drop;
    drop.Start(48,ms);
    const float blocks = ms * kSampleRate / (1000.f * kBlock);
    for (int i=0; i<=std::ceil(blocks)+1; ++i) {
      float x = std::max(0.f,1.f-i/blocks);
      float actual = drop.Next();
      CHECK(std::abs(actual-48*x*x*x)<.001f && (i<blocks || actual==0),
            "pitch contour %g ms block %d: %.5f st",ms,i,actual);
    }
  }
  auto engine = NewEngine();
  for (const auto& r : drms::kRecipes) {
    auto render = [&](float depth, float ms, float tune=0.f) {
      auto in = Hit();
      in.pitch_env = depth;
      in.pitch_decay_ms = ms;
      in.tune = tune;
      engine->Stop();
      engine->Strike(r,in);
      return RenderSeconds(*engine,.18);
    };
    auto dry = render(0,1);
    auto snap = render(24,3);
    auto fall = render(24,60);
    CHECK(dry == render(0,100), "%s: pitch bypass", r.name);
    CHECK(snap != dry && fall != snap, "%s: depth and time audible", r.name);
    CHECK(snap == render(24,3), "%s: pitch restarts", r.name);
    for (float tune : {-1.f,1.f}) {
      for (float ms : {1.f,100.f}) {
        auto x = render(48,ms,tune);
        CHECK(AllFinite(x) && Peak(x)<1, "%s: bounded pitch extremes",r.name);
      }
    }
  }
  // A pitched tom has enough cycles to measure the descent independently
  // of the pitch control math. Disable its built-in Punch for this probe.
  auto in = Hit();
  in.knob_a = 0;
  in.pitch_env = 36;
  in.pitch_decay_ms = 100;
  engine->Strike(*Find("Floor Tom"),in);
  auto x = RenderSeconds(*engine,.35);
  const double early = CrossingFrequency(x,0,1000);
  const double late = CrossingFrequency(x,5100,13000);
  CHECK(early>2*late && std::fabs(late-110)<2,"tom pitch %.1f -> %.1f Hz",early,late);
}

void TestKickBody() {
  // Compare the same resonator with and without kick-specific weighting.
  for (const auto& r : drms::kRecipes) {
    if (r.type != drms::SoundType::kKick || r.kind != drms::SourceKind::kDrum) continue;
    auto plain = r;
    plain.type = drms::SoundType::kTom;
    auto e = NewEngine();
    e->Strike(plain, Hit());
    auto before = RenderSeconds(*e, .25);
    e->Strike(r, Hit());
    auto after = RenderSeconds(*e, .25);
    const double db = Db(Rms(after,265,2426) / Rms(before,265,2426));
    CHECK(db > 1 && db < 4.5,"%s: body lift %.2f dB",r.name,db);
    CHECK(std::equal(before.begin(),before.begin()+264,after.begin()),"%s: click changed",r.name);
    CHECK(std::equal(before.begin()+4410,before.end(),after.begin()+4410),"%s: tail changed",r.name);
  }
}

void TestRecipeTable() {
  std::printf("[recipe table]\n");
  CHECK(drms::kNumRecipes == 142, "142 recipes expected, found %d", drms::kNumRecipes);
  bool kinds[4] = {};
  for (const Recipe& r : drms::kRecipes) kinds[static_cast<int>(r.kind)] = true;
  CHECK(kinds[0] && kinds[1] && kinds[2] && kinds[3], "a source kind has no recipe");
  CHECK(std::strlen(Find("Clap")->knob_a.axis) <= 8, "axis name too long");
}

// --- cost of one block, per recipe ------------------------------------------
void Bench() {
  std::printf("sizeof(Engine) = %zu bytes, sizeof(plaits::Voice) = %zu bytes\n", sizeof(Engine),
              sizeof(plaits::Voice));
  for (const Recipe& r : drms::kRecipes) {
    auto e = NewEngine();
    Buffer b(kBlock);
    double best = 1e9;
    for (int trial = 0; trial < 5; ++trial) {
      e->Strike(r, Hit());
      // Warm up past the strike, then time blocks while the sound is playing.
      for (int i = 0; i < 40; ++i) e->RenderBlock(b.get());
      const int blocks = 2000;
      const auto t0 = std::chrono::steady_clock::now();
      int n = 0;
      for (; n < blocks && !e->Silent(); ++n) e->RenderBlock(b.get());
      const auto t1 = std::chrono::steady_clock::now();
      if (n > 100) {
        best = std::min(best, std::chrono::duration<double, std::micro>(t1 - t0).count() / n);
      }
    }
    std::printf("  %-12s %.3f us/block\n", r.name, best);
  }
}

}  // namespace

int main(int argc, char** argv) {
  if (argc > 1 && std::strcmp(argv[1], "--bench") == 0) {
    Bench();
    return 0;
  }
  TestRecipeTable();
  TestNewOwner();
  TestKickBody();
  TestPitchDrop();
  TestLiveSpacingAndSingleDecay();
  TestEveryRecipeSoundsThenSilences();
  TestStrikesAreIdentical();
  TestDecayShortensRinging();
  TestDecayScale();
  TestVoiceRetrigger();
  TestTuning();
  TestClapBursts();
  TestCowbellSpectrum();
  TestVelocityFloor();
  TestAttackFade();
  TestKnobsAreLive();
  TestMorphPaths();
  TestOneEngineAnyKind();
  return Finish("SOURCE TESTS");
}
