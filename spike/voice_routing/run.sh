#!/bin/sh
# Builds and runs the voice-routing spike against the firmware's own InstrumentImpl.cpp.
# CE = a tracker-ce checkout (default: the one the macro synth vendors, tag v1.1.1).
set -eu
CE="${CE:-$HOME/projects/tracker-macro-osc/vendor/tracker-ce}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${TMPDIR:-/tmp}/drms_spike"
mkdir -p "$OUT"
SRC="$CE/synth/source/instrument/InstrumentImpl.cpp"

# The firmware swaps two functions for placeholders under clang (clang-tidy workaround).
# Compile the real bodies instead. Exactly two places must change.
sed 's|^#ifdef __clang__$|#if 0 // spike: real code, not the clang-tidy placeholder|' "$SRC" > "$OUT/InstrumentImpl_real.cpp"
changed=$(diff "$SRC" "$OUT/InstrumentImpl_real.cpp" | grep -c '^>' || true)
[ "$changed" = 2 ] || { echo "expected 2 placeholder blocks in InstrumentImpl.cpp, found $changed" >&2; exit 2; }

clang++ -std=gnu++20 -O1 -fsanitize=address,undefined -Wno-everything \
  -DPRODUCT=WAVE -DPRODUCT_WAVE -DTINY_OPTIONAL_x64 '-D_GLIBCXX_THROW_OR_ABORT(x)=abort()' \
  -I"$CE/synth/include" -I"$CE/synth/config" -I"$CE/synth/source" -I"$CE/synth/source/instrument" \
  -I"$CE/util/include" -I"$CE/util/3rdparty" -I"$CE/util/3rdparty/boost" -I"$CE/synth-plugin-sdk/include" \
  "$HERE/routing_test.cpp" "$OUT/InstrumentImpl_real.cpp" -o "$OUT/routing_test"
"$OUT/routing_test"
