// Exercise the same header used by the ARM callback, including the SDK RNG.
#include "test_util.h"
#include "drms_random.h"

int main() {
  using namespace drms;
  using params::Field;
  constexpr int kick = params::Id(Field::Sound, 0);
  constexpr int snare = params::Id(Field::Sound, 1);
  constexpr int kickDrop = params::Id(Field::PitchEnv, 0);
  constexpr int snareDrop = params::Id(Field::PitchEnv, 1);
  bool pairs[kNumRecipes][kNumRecipes]{};
  int unique = 0;
  for (uint32_t seed = 0; seed < 65536 && !g_failures; ++seed) {
    std::array<float, params::count> values;
    values.fill(-100);
    random_kit::Roll(seed, [&](int id, float value) {
      const auto& spec = params::table.at(id);
      CHECK(value >= spec.low && value <= spec.high, "seed %u: parameter %d out of bounds", seed, id);
      values.at(id) = value;
    });
    const int a = int(values[kick]), b = int(values[snare]);
    CHECK(a >= 0 && a < kNumRecipes && kRecipes[a].type == SoundType::kKick,
          "seed %u: missing kick on C5", seed);
    CHECK(b >= 0 && b < kNumRecipes && kRecipes[b].type == SoundType::kSnare,
          "seed %u: missing snare on D5", seed);
    CHECK(values[kickDrop] > 1 && values[snareDrop] > 1, "seed %u: missing anchor pitch drop", seed);
    CHECK(values[params::previewId] == 1, "seed %u: Preview intercepts C5", seed);
    if (!g_failures && !pairs[a][b]) {
      pairs[a][b] = true;
      ++unique;
    }
  }
  int kicks = 0, snares = 0;
  for (const auto& recipe : kRecipes) {
    kicks += recipe.type == SoundType::kKick;
    snares += recipe.type == SoundType::kSnare;
  }
  std::printf("Random kits reached %d of %d kick/snare pairs\n", unique, kicks * snares);
  CHECK(unique == kicks * snares, "kick/snare pair coverage: %d of %d", unique, kicks * snares);
  return Finish("Random kits: 65,536 seeds");
}
