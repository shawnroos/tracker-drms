// DRMS: percussion kit engine for Polyend Tracker Community Edition (.psyn).
//
// This file is the SDK glue. At this stage the engine is an empty shell: one
// voice, one Volume parameter in the "Voice" section, and silent output. It
// exists to prove the build, the pinned sources and the loader checks.
//
// Notes are read from the MIDI event itself. The voice overrides onMidiEvent
// and never fills the SDK's held-note stack: that stack re-fires a held note
// when a higher note is released, which a kit with nine slots cannot allow.
//
// Plaits (third_party/mi) is built with the sample rate fixed at 44.1 kHz.

#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"

#include <algorithm>

#include "plaits/dsp/dsp.h"

#include "drms_source.h"

#ifndef PLAITS_SAMPLE_RATE_IS_EXACT
#error "build with -DPLAITS_SAMPLE_RATE=44100.0f -DPLAITS_SAMPLE_RATE_IS_EXACT"
#endif
static_assert(PLAITS_SAMPLE_RATE == 44100.0f, "Tracker renders at exactly 44.1 kHz");

// Keeps the sound sources compiled under the ARM flags (warnings included)
// until the kit calls them. The linker drops it while nothing does.
void drmsCompileCheck(drms::Engine& engine, float* block)
{
    engine.Strike(drms::kRecipes[0], drms::StrikeInput{});
    engine.SetKnobs(0.5f, 0.5f);
    engine.RenderBlock(block);
}

namespace polysynth
{

// A named namespace: enumutil::EnumMax reflects enum names, and clang spells
// anonymous-namespace enums differently.
namespace drms
{
// Append-only: ids are stored in saved patches.
enum class ParamId : int
{
    kVolume = 0,
};
} // namespace drms

class DrmsVoice : public sdk::CustomSynthVoice<DrmsVoice, drms::ParamId>
{
  public:
    using Id = drms::ParamId;

    bool isActive() override { return false; }

    void reset() final {}

    // The firmware calls the three-argument overload, which the SDK base class
    // forwards to this one; the using-declaration keeps it visible.
    using CustomSynthVoice::renderVoiceAudio;
    void renderVoiceAudio(const InstrumentVoiceContext& /*ctx*/, AudioBufferStereoRef outputBuffer) final
    {
        std::fill(outputBuffer[0].begin(), outputBuffer[0].end(), 0.0f);
        std::fill(outputBuffer[1].begin(), outputBuffer[1].end(), 0.0f);
    }

    // Notes never reach the SDK's held-note stack. The kit will start its
    // sounds here; for now every event is ignored.
    void onMidiEvent(const InstrumentVoiceContext& /*ctx*/, const MidiEvent& /*event*/) override {}

    static void createMetadata(const Patch& /*patch*/, Patch::Metadata& metadata)
    {
        metadata.params.resize(1);
        if (paramHandlers.empty())
        {
            paramHandlers.resize(1);
        }
        sdk::ParamHelper<DrmsVoice> helper(metadata, paramHandlers);
        Patch::Metadata::Param volume;
        volume.displayName = "Volume";
        volume.defaultValue = 0.8f;
        volume.minValue = 0;
        volume.maxValue = 1;
        volume.macroOperation = Patch::Metadata::Param::MacroOperation::kMult;
        volume.valueFormatter = sdk::createPercentFormatter();
        helper.addParam(*Id::kVolume,
                        std::move(volume),
                        [](DrmsVoice& voice, Patch::optional_paramvalue_t value) { voice.volume = *value; });

        using Layout = Patch::Metadata::EditorLayout;
        Layout::EditorSection voiceSection{ .name = "Voice", .shortName = "Voice" };
        voiceSection.elements.push_back(
          { .type = Layout::EditorElement::Type::kParam, .id = *Id::kVolume });
        Layout flat;
        flat.sections.push_back(std::move(voiceSection));
        metadata.layoutFlat = flat;
        metadata.layout23 = flat;
        metadata.layout33 = std::move(flat);
        metadata.outputChannels = Patch::Metadata::OutputChannels::kStereo;
    }

  private:
    // The SDK base class declares these pure virtual; a kit has no held notes.
    void onNoteOn(const InstrumentVoiceContext& /*ctx*/,
                  note_t /*note*/,
                  float /*velocity*/,
                  bool /*isLegatoStep*/) final
    {
    }
    void onNoteOff(const InstrumentVoiceContext& /*ctx*/, note_t /*note*/) final {}

    float volume = 0.8f;
};

} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::DrmsVoice)
