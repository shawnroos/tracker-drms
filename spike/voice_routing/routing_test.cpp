// Spike: does every note reach the single voice of a one-voice engine?
//
// Compiles the firmware's real InstrumentImpl.cpp (voice allocation, note-on/off
// routing) and the SDK's real CustomSynthVoice natively, and drives them with the
// event order the Tracker sequencer produces. Only the Patch and the type
// registry are fakes; neither takes part in routing.
//
// The firmware replaces findVoiceForNote() with `return voices[0]` under clang
// (a clang-tidy placeholder). The build passes -U__clang__ so the real allocator
// is compiled. Scenario "control" proves that: with 4 voices, notes must spread.

#include "InstrumentImpl.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"

#include <cstdio>
#include <string>
#include <vector>

using namespace polysynth;

// ---- fakes that take no part in routing -----------------------------------

class FakePatch final : public Patch
{
  public:
    Metadata meta;
    FakePatch() { meta.instrumentTypeId = 1; }
    optional_paramvalue_t getParamValue(int) const override { return {}; }
    tiny_optional<float> getParamValueEditMapped(int) const override { return {}; }
    void setParamValueEditMapped(int, tiny_optional<float>, ParamChangeSource) override {}
    optional_paramvalue_t getParamFinalValue(int) const override { return {}; }
    void setParamValue(int, optional_paramvalue_t, ParamChangeSource) override {}
    void subscribeParamUpdates(std::weak_ptr<ParamChangeListener>) override {}
    void unsubscribeParamUpdates(const ParamChangeListener&) override {}
    void startBatchUpdate() override {}
    void finishBatchUpdate() override {}
    optional_paramvalue_t getMacroValue(int) const override { return {}; }
    void setMacroValue(int, optional_paramvalue_t, tiny_optional<int>) override {}
    void setMacroModifier(int, int, tiny_optional<int>) override {}
    void setMacroModifierAmount(int, int, float) override {}
    tiny_optional<float> getMacroModifierAmount(int, int) override { return {}; }
    void clearMacroModifiers() override {}
    void changeMacroModifierAmount(int, int, paramvalue_t) override {}
    void setMacroBipolar(int, bool) override {}
    void setMacroDisplayName(int, std::string) override {}
    const Sample* getSample(int) const override { return nullptr; }
    LoadStatus loadSample(int, const std::string&) override { return {}; }
    const Metadata& getMetadata() const override { return meta; }
    const Sequencer& getSequencer() const override { std::abort(); }
    void setSequence(const Sequencer::Sequence&, int) override {}
    void setSequencerConfig(const Sequencer::Config&) override {}
};

std::shared_ptr<const InstrumentType> InstrumentTypeRegistry::getInstrumentType(int typeId) const
{
    auto it = instrumentTypes.find(typeId);
    return it == instrumentTypes.end() ? nullptr : it->second;
}
void InstrumentTypeRegistry::addInstrumentType(int typeId, std::unique_ptr<InstrumentType> t)
{
    instrumentTypes[typeId] = std::move(t);
}
int InstrumentTypeRegistry::getFallbackSynthTypeId() const { return 1; }

// ---- recorder voices -------------------------------------------------------

struct Hit
{
    int voiceIdx;
    int note;
    int velocity; // 0..127, -1 when the SDK re-fired the note itself
};
static std::vector<Hit> gHits;
static std::vector<int> gNoteOffs;

enum class P : int { kOnly = 0 };

// A: the SDK base class used as documented (onNoteOn / onNoteOff).
class StackVoice final : public sdk::CustomSynthVoice<StackVoice, P>
{
  public:
    explicit StackVoice(int idx) : idx(idx) {}
    bool isActive() override { return active; }
    void renderVoiceAudio(const InstrumentVoiceContext&, AudioBufferStereoRef) override {}
    bool active = false;

  protected:
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool) override
    {
        gHits.push_back({ idx, note, static_cast<int>(velocity * 127.0f + 0.5f) });
        active = true;
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t note) override { gNoteOffs.push_back(note); }

  private:
    int idx;
};

// B: the DRMS design. Takes note-ons straight from the MIDI event and keeps
// them out of the SDK's held-note stack.
class DirectVoice final : public sdk::CustomSynthVoice<DirectVoice, P>
{
  public:
    explicit DirectVoice(int idx) : idx(idx) {}
    void onMidiEvent(const InstrumentVoiceContext&, const MidiEvent& event) override
    {
        if (event.type == MidiEvent::Type::kNoteOn)
        {
            gHits.push_back({ idx, event.data.note.note, event.data.note.velocity });
            active = true;
        }
    }
    bool isActive() override { return active; }
    void renderVoiceAudio(const InstrumentVoiceContext&, AudioBufferStereoRef) override {}
    bool active = false;

  protected:
    void onNoteOn(const InstrumentVoiceContext&, note_t, float, bool) override {}
    void onNoteOff(const InstrumentVoiceContext&, note_t) override {}

  private:
    int idx;
};

// ---- driver ----------------------------------------------------------------

template<class V>
std::shared_ptr<InstrumentImpl> makeInstrument(int voiceCount, std::shared_ptr<FakePatch>& patch)
{
    auto registry = std::make_shared<InstrumentTypeRegistry>();
    auto type = std::make_unique<InstrumentType>();
    type->name = "TEST";
    type->createMetadata = [](Patch&, Patch::Metadata&) {};
    type->createVoice = [](int voiceIdx) -> std::unique_ptr<InstrumentVoice>
    { return std::make_unique<V>(voiceIdx); };
    registry->addInstrumentType(1, std::move(type));

    patch = std::make_shared<FakePatch>();
    auto inst = InstrumentImpl::create(1, registry);
    inst->assignPatch(patch);
    inst->setVoiceCount(voiceCount);
    return inst;
}

static void send(InstrumentImpl& inst, MidiEvent::Type type, int note, int velocity)
{
    MidiEvent e = { .type = type, .channel = 1, .data = {} };
    e.data.note.note = static_cast<uint8_t>(note);
    e.data.note.velocity = static_cast<uint8_t>(velocity);
    // The Tracker's MidiAdapter always passes sourceId 0 (core/synth/MidiAdapter.cpp).
    inst.onMidiEvent(e, MidiSource::Type::kExternalPort, 0);
}
static void on(InstrumentImpl& i, int note, int vel) { send(i, MidiEvent::Type::kNoteOn, note, vel); }
static void off(InstrumentImpl& i, int note) { send(i, MidiEvent::Type::kNoteOff, note, 0); }

// A two-bar drum pattern on three tracks: kick, snare, hats. Several steps have
// two or three tracks firing at once, and tracks release notes in every order.
// Returns the number of note-ons sent.
static int playPattern(InstrumentImpl& inst)
{
    const int kick = 48, snare = 50, hatC = 52, hatO = 53;
    int sent = 0;
    for (int step = 0; step < 32; step++)
    {
        const int hat = (step % 8 == 6) ? hatO : hatC;
        // Each track releases its previous note before a new one, as the sequencer does.
        if (step % 4 == 0) { if (step) off(inst, kick); on(inst, kick, 127); sent++; }
        if (step % 8 == 4) { if (step > 4) off(inst, snare); on(inst, snare, 100); sent++; }
        if (step % 2 == 0)
        {
            if (step) off(inst, (step - 2) % 8 == 6 ? hatO : hatC);
            on(inst, hat, 60 + step);
            sent++;
        }
    }
    off(inst, kick);
    off(inst, snare);
    off(inst, hatC);
    return sent;
}

static int failures = 0;
static void check(bool ok, const std::string& what)
{
    std::printf("  %s  %s\n", ok ? "PASS" : "FAIL", what.c_str());
    if (!ok) failures++;
}

static int countOnVoice(int idx)
{
    int n = 0;
    for (const auto& h : gHits) n += (h.voiceIdx == idx);
    return n;
}

int main()
{
    std::shared_ptr<FakePatch> patch;

    std::printf("control: 4 voices, SDK note stack (the allocator must spread notes)\n");
    {
        gHits.clear();
        auto inst = makeInstrument<StackVoice>(4, patch);
        on(*inst, 48, 100);
        on(*inst, 50, 100);
        on(*inst, 52, 100);
        on(*inst, 53, 100);
        std::printf("  voices used: %d %d %d %d\n", gHits[0].voiceIdx, gHits[1].voiceIdx, gHits[2].voiceIdx, gHits[3].voiceIdx);
        check(gHits.size() == 4 && countOnVoice(0) == 1 && countOnVoice(1) == 1 &&
                countOnVoice(2) == 1 && countOnVoice(3) == 1,
              "4 held notes land on 4 different voices (real allocator is compiled in)");
    }

    std::printf("one voice, DRMS design (note-ons taken from the MIDI event)\n");
    {
        gHits.clear();
        auto inst = makeInstrument<DirectVoice>(1, patch);
        const int sent = playPattern(*inst);
        std::printf("  note-ons sent: %d, hits received: %zu, on voice 0: %d\n", sent, gHits.size(), countOnVoice(0));
        check(static_cast<int>(gHits.size()) == sent, "one hit per note-on, none lost, none extra");
        check(countOnVoice(0) == sent, "every hit reached voice 0");

        gHits.clear();
        on(*inst, 48, 127);
        on(*inst, 52, 33);
        on(*inst, 50, 90); // three tracks on one step, no render in between
        check(gHits.size() == 3 && gHits[0].note == 48 && gHits[1].note == 52 && gHits[2].note == 50,
              "three notes on one step arrive in order");
        check(gHits.size() == 3 && gHits[0].velocity == 127 && gHits[1].velocity == 33 && gHits[2].velocity == 90,
              "each hit carries its own velocity");
    }

    std::printf("one voice, SDK note stack as documented (onNoteOn / onNoteOff)\n");
    {
        gHits.clear();
        gNoteOffs.clear();
        auto inst = makeInstrument<StackVoice>(1, patch);
        const int sent = playPattern(*inst);
        const int extra = static_cast<int>(gHits.size()) - sent;
        std::printf("  note-ons sent: %d, onNoteOn calls: %zu (extra: %d)\n", sent, gHits.size(), extra);
        check(countOnVoice(0) == static_cast<int>(gHits.size()), "every call reached voice 0");
        // Expected to be non-zero: this is the trap the DRMS design avoids.
        std::printf("  NOTE  the SDK note stack re-fired %d note(s) on note-off: ghost drum hits\n", extra);

        gHits.clear();
        on(*inst, 48, 127); // kick held
        on(*inst, 52, 60);  // hat on top
        off(*inst, 52);     // hat released -> SDK re-fires the kick
        std::printf("  kick on, hat on, hat off -> onNoteOn calls: %zu", gHits.size());
        for (const auto& h : gHits) std::printf(" [%d]", h.note);
        std::printf("\n");
        check(gHits.size() == 3 && gHits[2].note == 48,
              "confirmed: releasing the hat re-fires the held kick (so DRMS must not use the stack)");
    }

    std::printf(failures ? "\nFAILED: %d check(s)\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}
