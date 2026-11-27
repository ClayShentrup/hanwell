// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginProcessor.h"
#include "PluginEditor.h"

HanwellProcessor::HanwellProcessor()
    : AudioProcessor(BusesProperties()
                         .withInput("Input", juce::AudioChannelSet::stereo(), true)
                         .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      apvts(*this, nullptr, "Hanwell", createLayout()) {}

juce::AudioProcessorValueTreeState::ParameterLayout HanwellProcessor::createLayout() {
    using namespace juce;
    AudioProcessorValueTreeState::ParameterLayout l;
    auto knob = [&](const char* id, const char* name, float def) {
        l.add(std::make_unique<AudioParameterFloat>(ParameterID{id, 1}, name, NormalisableRange<float>(0.f, 10.f, 0.1f), def));
    };
    knob("gain", "Gain", 4.f);
    knob("bass", "Bass", 5.f);
    knob("middle", "Middle", 6.f);
    knob("treble", "Treble", 6.f);
    knob("presence", "Presence", 5.f);
    knob("feedback", "Feedback", 5.f);
    knob("sag", "Sag", 2.f);
    knob("jubilee", "Jubilee", 0.f);
    knob("master", "Master", 5.f);
    l.add(std::make_unique<AudioParameterFloat>(ParameterID{"output", 1}, "Output (dB)", NormalisableRange<float>(-24.f, 12.f, 0.1f), 0.f));
    l.add(std::make_unique<AudioParameterBool>(ParameterID{"bright", 1}, "Bright", false));
    l.add(std::make_unique<AudioParameterBool>(ParameterID{"tight", 1}, "Tight", false));
    l.add(std::make_unique<AudioParameterBool>(ParameterID{"saturation", 1}, "Saturation", false));
    l.add(std::make_unique<AudioParameterFloat>(ParameterID{"involts", 1}, "Input: volts at 0 dBFS", NormalisableRange<float>(0.1f, 4.f, 0.01f), 1.6f));
    return l;
}

hw::Params HanwellProcessor::readParams() const {
    auto v = [&](const char* id) { return (double)apvts.getRawParameterValue(id)->load(); };
    hw::Params p;
    p.gain = v("gain"); p.bass = v("bass"); p.middle = v("middle"); p.treble = v("treble"); p.presence = v("presence");
    p.feedback = v("feedback"); p.sag = v("sag"); p.jubilee = v("jubilee"); p.master = v("master");
    p.bright = v("bright") > 0.5; p.tight = v("tight") > 0.5; p.saturation = v("saturation") > 0.5;
    p.trimDb = v("output"); p.inputVolts = v("involts");
    return p;
}

void HanwellProcessor::prepareToPlay(double sampleRate, int samplesPerBlock) {
    engine.setParams(readParams());
    engine.prepare(sampleRate);
    mono.assign((size_t)juce::jmax(1, samplesPerBlock), 0.f);
    meterCoef = 1.0 - std::exp(-1.0 / (0.3 * sampleRate));
}

bool HanwellProcessor::isBusesLayoutSupported(const BusesLayout& layouts) const {
    const auto out = layouts.getMainOutputChannelSet(), in = layouts.getMainInputChannelSet();
    if (out != juce::AudioChannelSet::mono() && out != juce::AudioChannelSet::stereo()) return false;
    return in == juce::AudioChannelSet::mono() || in == juce::AudioChannelSet::stereo();
}

void HanwellProcessor::processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    juce::ScopedNoDenormals noDenormals;
    const int n = buffer.getNumSamples();
    const int nin = getTotalNumInputChannels(), nout = getTotalNumOutputChannels();
    if ((int)mono.size() < n) mono.resize((size_t)n);
    for (int i = 0; i < n; ++i) {
        float s = 0;
        for (int c = 0; c < nin; ++c) s += buffer.getReadPointer(c)[i];
        mono[(size_t)i] = nin > 0 ? s / (float)nin : 0.f;
    }
    engine.setParams(readParams());
    engine.process(mono.data(), n);
    for (int i = 0; i < n; ++i) meter += meterCoef * (std::abs((double)mono[(size_t)i]) - meter);
    level.store((float)meter);
    for (int c = 0; c < nout; ++c) buffer.copyFrom(c, 0, mono.data(), n);
}

// ------------------------------------------------------------------ presets: the stations on the gain knob
namespace {
struct Preset { const char* name; std::vector<std::pair<const char*, float>> v; };
const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        {"Hanwell", {{"gain", 4}, {"bass", 5}, {"middle", 6}, {"treble", 6}, {"presence", 5}, {"feedback", 5}, {"sag", 2}, {"jubilee", 0}, {"master", 5}, {"bright", 0}, {"tight", 0}, {"saturation", 0}}},
        {"Singing Clean", {{"gain", 1.5f}, {"bass", 5}, {"middle", 6}, {"treble", 6}, {"presence", 5}, {"feedback", 0}, {"sag", 3}, {"jubilee", 0}, {"master", 6}, {"bright", 1}, {"tight", 0}, {"saturation", 0}}},
        {"Page", {{"gain", 5}, {"bass", 5}, {"middle", 7}, {"treble", 6}, {"presence", 6}, {"feedback", 3}, {"sag", 4}, {"jubilee", 0}, {"master", 7}, {"bright", 0}, {"tight", 0}, {"saturation", 0}}},
        {"Plexi", {{"gain", 6}, {"bass", 4}, {"middle", 6}, {"treble", 7}, {"presence", 6}, {"feedback", 5}, {"sag", 3}, {"jubilee", 0}, {"master", 6}, {"bright", 1}, {"tight", 0}, {"saturation", 0}}},
        {"Astoria", {{"gain", 6.5f}, {"bass", 5}, {"middle", 7}, {"treble", 6}, {"presence", 5}, {"feedback", 4}, {"sag", 3}, {"jubilee", 3}, {"master", 7}, {"bright", 0}, {"tight", 0}, {"saturation", 0}}},
        {"Friedman", {{"gain", 7}, {"bass", 5}, {"middle", 6}, {"treble", 6}, {"presence", 6}, {"feedback", 6}, {"sag", 2}, {"jubilee", 0}, {"master", 6}, {"bright", 0}, {"tight", 1}, {"saturation", 0}}},
        {"Soundgarden", {{"gain", 9}, {"bass", 6}, {"middle", 4}, {"treble", 6}, {"presence", 6}, {"feedback", 6}, {"sag", 2}, {"jubilee", 0}, {"master", 6}, {"bright", 0}, {"tight", 1}, {"saturation", 1}}},
    };
    return p;
}
}
int HanwellProcessor::getNumPrograms() { return (int)presets().size(); }
const juce::String HanwellProcessor::getProgramName(int i) { return juce::isPositiveAndBelow(i, (int)presets().size()) ? presets()[(size_t)i].name : ""; }
void HanwellProcessor::setCurrentProgram(int i) {
    if (!juce::isPositiveAndBelow(i, (int)presets().size())) return;
    program = i;
    for (auto& [id, val] : presets()[(size_t)i].v)
        if (auto* prm = apvts.getParameter(id)) prm->setValueNotifyingHost(prm->convertTo0to1(val));
}

juce::AudioProcessorEditor* HanwellProcessor::createEditor() { return new HanwellEditor(*this); }

void HanwellProcessor::getStateInformation(juce::MemoryBlock& destData) {
    if (auto xml = apvts.copyState().createXml()) copyXmlToBinary(*xml, destData);
}
void HanwellProcessor::setStateInformation(const void* data, int sizeInBytes) {
    if (auto xml = getXmlFromBinary(data, sizeInBytes))
        if (xml->hasTagName(apvts.state.getType())) {
            apvts.replaceState(juce::ValueTree::fromXml(*xml));
            // replaceState skips a parameter whose rounded value already matches (a switch left at 0.48 reads as "off"),
            // so write every stored value back explicitly
            for (auto* p : getParameters())
                if (auto* rp = dynamic_cast<juce::RangedAudioParameter*>(p))
                    if (auto* v = apvts.getRawParameterValue(rp->getParameterID()))
                        rp->setValueNotifyingHost(rp->convertTo0to1(v->load()));
        }
}

#ifndef HANWELL_NO_PLUGIN_ENTRY
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new HanwellProcessor(); }
#endif
