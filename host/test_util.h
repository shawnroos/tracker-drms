// Shared helpers for the DRMS host tests.
// Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
//
// Each test program includes this once. Build with
// -fsanitize=address,undefined (see `make test`). Every sample buffer handed
// to the engine is an exactly-sized heap allocation, so a read one word
// before or after it trips AddressSanitizer.

#ifndef DRMS_HOST_TEST_UTIL_H_
#define DRMS_HOST_TEST_UTIL_H_

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

constexpr double kSampleRate = 44100.0;

int g_failures = 0;

#define CHECK(cond, ...)                              \
  do {                                                \
    if (!(cond)) {                                    \
      ++g_failures;                                   \
      std::printf("  FAIL %s:%d: ", __FILE__, __LINE__); \
      std::printf(__VA_ARGS__);                       \
      std::printf("\n");                              \
    }                                                 \
  } while (0)

struct Lcg {
  uint32_t s;
  explicit Lcg(uint32_t seed) : s(seed) {}
  uint32_t word() { s = s * 1664525u + 1013904223u; return s; }
  float unit() { return static_cast<float>(word() >> 8) * (1.0f / 16777216.0f); }
  float range(float lo, float hi) { return lo + (hi - lo) * unit(); }
};

// Exactly-sized heap buffer: AddressSanitizer guards both ends, so a read or
// write one float outside it fails the test.
struct Buffer {
  std::unique_ptr<float[]> data;
  size_t size = 0;
  explicit Buffer(size_t n) : data(new float[n]()), size(n) {}
  float* get() { return data.get(); }
};

struct BlockStats {
  double peak = 0.0;
  double energy = 0.0;
  bool finite = true;
  long samples = 0;
  void Add(const float* l, const float* r, int n) {
    for (int i = 0; i < n; ++i) {
      for (float v : {l[i], r[i]}) {
        if (!std::isfinite(v)) {
          finite = false;
          continue;
        }
        peak = std::max(peak, static_cast<double>(std::fabs(v)));
        energy += static_cast<double>(v) * v;
      }
    }
    samples += n;
  }
  double rms() const { return samples ? std::sqrt(energy / (2.0 * samples)) : 0.0; }
};

// Fundamental estimate by autocorrelation peak search.
[[maybe_unused]] double EstimateFrequency(const std::vector<float>& x, double lo_hz, double hi_hz) {
  const int n = static_cast<int>(x.size());
  const int lag_min = static_cast<int>(kSampleRate / hi_hz);
  const int lag_max = static_cast<int>(kSampleRate / lo_hz);
  double best = -1.0;
  int best_lag = lag_min;
  for (int lag = lag_min; lag <= lag_max && lag < n / 2; ++lag) {
    double acc = 0.0;
    for (int i = 0; i + lag < n; ++i) {
      acc += static_cast<double>(x[i]) * x[i + lag];
    }
    acc /= (n - lag);
    if (acc > best) {
      best = acc;
      best_lag = lag;
    }
  }
  return kSampleRate / best_lag;
}

// High-frequency content: energy of the first difference over the energy
// of the signal. Rises with brightness; 0 for DC, 4 at the Nyquist frequency.
[[maybe_unused]] double Brightness(const std::vector<float>& x) {
  double d = 0.0, e = 0.0;
  for (size_t i = 1; i < x.size(); ++i) {
    const double step = static_cast<double>(x[i]) - x[i - 1];
    d += step * step;
    e += static_cast<double>(x[i]) * x[i];
  }
  return e > 0.0 ? d / e : 0.0;
}

[[maybe_unused]] double Rms(const std::vector<float>& x, size_t from = 0, size_t to = ~size_t{0}) {
  to = std::min(to, x.size());
  double e = 0.0;
  for (size_t i = from; i < to; ++i) {
    e += static_cast<double>(x[i]) * x[i];
  }
  return to > from ? std::sqrt(e / static_cast<double>(to - from)) : 0.0;
}

[[maybe_unused]] int Finish(const char* what) {
  std::printf("\n%s %s (%d failure%s)\n", what, g_failures ? "FAILED" : "PASSED",
              g_failures, g_failures == 1 ? "" : "s");
  return g_failures ? 1 : 0;
}

}  // namespace

#endif  // DRMS_HOST_TEST_UTIL_H_
