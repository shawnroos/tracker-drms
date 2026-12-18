"""Firmware audio operations and signal measurements.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import math
import struct
import wave
from psyn_abi import MIDI_NOTE_ON, MIDI_NOTE_OFF, SAMPLE_RATE, BLOCK_SIZE, PluginFault


class AudioApi:
    def create_voice(self, index):
        voice = self.plugin("create_voice", [index])
        if voice == 0:
            raise PluginFault("create_voice(%d) returned NULL" % index)
        self.plugin("voice_set_patch", [voice, self.host_patch])
        return voice

    def destroy_voice(self, voice):
        self.plugin("destroy_voice", [voice])

    def audio(self, name, ints=(), floats=(), stack=()):
        """A call the firmware makes from (or with) the audio interrupt."""
        self.audio_context = True
        self.audio_call = name
        try:
            return self.plugin(name, ints, floats, stack)
        finally:
            self.audio_context = False

    def midi(self, voice, kind, data1=0, data2=0, pitch_bend=0):
        self.uc.mem_write(self.event, struct.pack(
            "<BBBBhH", kind, 0, data1, data2, pitch_bend, 0))
        self.audio("voice_on_midi_event", [voice, self.ctx, self.event])

    def note_on(self, voice, note, velocity=100):
        self.midi(voice, MIDI_NOTE_ON, note, velocity)

    def note_off(self, voice, note):
        self.midi(voice, MIDI_NOTE_OFF, note, 0)

    def is_active(self, voice):
        return bool(self.audio("voice_is_active", [voice]) & 0xFF)

    def render(self, voice):
        """PsynVoiceWrapper::renderVoiceAudio(): one 128-sample block."""
        self.uc.mem_write(self.out_l, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.uc.mem_write(self.out_r, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.audio("voice_render_audio",
                   [voice, self.ctx, self.out_l, self.out_r], stack=[0, 0])
        left = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_l, 4 * BLOCK_SIZE))
        right = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_r, 4 * BLOCK_SIZE))
        return left, right

    def tick_idle(self, voice):
        """PsynVoiceWrapper::tickIdle(): what the firmware calls instead of a
        render for an idle voice when the patch's Voice Sleep is Off."""
        self.audio("voice_tick_idle", [voice, self.ctx])

    def set_tempo(self, bpm, bend_range=2.0):
        self.uc.mem_write(self.ctx, struct.pack("<ff", bpm, bend_range))

    def render_graph(self, voice, count=64):
        buf = self.host_alloc(4 * count)
        self.plugin("voice_render_graph", [voice, buf, count])
        return struct.unpack("<%df" % count, self.uc.mem_read(buf, 4 * count))


def stats(blocks, mono=False):
    peak = 0.0
    energy = 0.0
    n = 0
    finite = True
    for left, right in blocks:
        for v in (left if mono else left + right):
            if not math.isfinite(v):
                finite = False
                continue
            peak = max(peak, abs(v))
            energy += v * v
            n += 1
    return {"peak": peak, "rms": math.sqrt(energy / n) if n else 0.0, "finite": finite}


def read_wav_pcm(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("%s: need 16-bit PCM" % path)
        return w.readframes(w.getnframes()), w.getnchannels(), w.getframerate()


def flatten(blocks):
    return [v for left, right in blocks for v in left + right]


def relative_difference(a, b):
    energy = sum(v * v for v in a) or 1.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy)


def estimate_frequency(samples, lo_hz, hi_hz):
    """Fundamental by autocorrelation peak, like host/test_util.h."""
    best, best_lag = -1.0, 1
    n = len(samples)
    for lag in range(int(SAMPLE_RATE / hi_hz), int(SAMPLE_RATE / lo_hz) + 1):
        acc = sum(samples[i] * samples[i + lag] for i in range(n - lag)) / (n - lag)
        if acc > best:
            best, best_lag = acc, lag
    return SAMPLE_RATE / best_lag
