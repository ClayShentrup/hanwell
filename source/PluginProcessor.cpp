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
    knob("jubilee", "Clip", 0.f);   // ID kept "jubilee" so saved sessions and presets load
    knob("master", "Master", 5.f);
    l.add(std::make_unique<AudioParameterFloat>(ParameterID{"output", 1}, "Output (dB)", NormalisableRange<float>(-24.f, 12.f, 0.1f), 0.f));
    l.add(std::make_unique<AudioParameterBool>(ParameterID{"bright", 1}, "Bright", false));
    knob("echo", "Echo", 0.f);
    l.add(std::make_unique<AudioParameterFloat>(ParameterID{"time", 1}, "Echo time (ms)", NormalisableRange<float>(60.f, 1000.f, 1.f, 0.6f), 350.f));
    knob("reverb", "Reverb", 0.f);
    l.add(std::make_unique<AudioParameterFloat>(ParameterID{"involts", 1}, "Input: volts at 0 dBFS", NormalisableRange<float>(0.1f, 4.f, 0.01f), 1.6f));
    return l;
}

hw::Params HanwellProcessor::readParams() const {
    auto v = [&](const char* id) { return (double)apvts.getRawParameterValue(id)->load(); };
    hw::Params p;
    p.gain = v("gain"); p.bass = v("bass"); p.middle = v("middle"); p.treble = v("treble"); p.presence = v("presence");
    p.feedback = v("feedback"); p.sag = v("sag"); p.jubilee = v("jubilee"); p.master = v("master");
    p.bright = v("bright") > 0.5; p.echo = v("echo"); p.echoMs = v("time"); p.reverb = v("reverb");
    p.trimDb = v("output"); p.inputVolts = v("involts");
    return p;
}

void HanwellProcessor::prepareToPlay(double sampleRate, int samplesPerBlock) {
    engine.setParams(readParams());
    engine.prepare(sampleRate);
    mono.assign((size_t)juce::jmax(1, samplesPerBlock), 0.f); outR.assign(mono.size(), 0.f);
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
    if ((int)outR.size() < n) outR.resize((size_t)n);
    engine.setParams(readParams());
    engine.process(mono.data(), mono.data(), outR.data(), n);   // left written over the input buffer
    for (int i = 0; i < n; ++i) meter += meterCoef * (std::abs((double)mono[(size_t)i]) - meter);
    level.store((float)meter);
    if (nout == 1) { for (int i = 0; i < n; ++i) buffer.getWritePointer(0)[i] = 0.5f * (mono[(size_t)i] + outR[(size_t)i]); }
    else { buffer.copyFrom(0, 0, mono.data(), n); buffer.copyFrom(1, 0, outR.data(), n); for (int c = 2; c < nout; ++c) buffer.clear(c, 0, n); }
}

// ------------------------------------------------------------------ presets: the stations on the gain knob
namespace {
struct Preset { const char* name; std::vector<std::pair<const char*, float>> v; };
const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        {"Hanwell", {{"gain", 4}, {"jubilee", 0}, {"bass", 5}, {"middle", 6}, {"treble", 6}, {"presence", 5}, {"master", 5}, {"sag", 2}, {"feedback", 5}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Clean, blooming", {{"gain", 1.5f}, {"jubilee", 0}, {"bass", 5}, {"middle", 6}, {"treble", 6}, {"presence", 5}, {"master", 4}, {"sag", 3}, {"feedback", 0}, {"bright", 1}, {"echo", 2}, {"time", 420}, {"reverb", 3}}},
        {"Edge of breakup", {{"gain", 3.5f}, {"jubilee", 0}, {"bass", 5}, {"middle", 7}, {"treble", 6}, {"presence", 6}, {"master", 4.5f}, {"sag", 4}, {"feedback", 3}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Crunch", {{"gain", 5}, {"jubilee", 0}, {"bass", 4}, {"middle", 6}, {"treble", 7}, {"presence", 6}, {"master", 5}, {"sag", 3}, {"feedback", 5}, {"bright", 1}, {"echo", 0}, {"reverb", 1}}},
        {"Singing lead", {{"gain", 7}, {"jubilee", 6}, {"bass", 5}, {"middle", 8}, {"treble", 6}, {"presence", 6}, {"master", 6}, {"sag", 3}, {"feedback", 5}, {"bright", 0}, {"echo", 3}, {"time", 380}, {"reverb", 3}}},
        {"Full gain", {{"gain", 9.5f}, {"jubilee", 0}, {"bass", 6}, {"middle", 4}, {"treble", 6}, {"presence", 6}, {"master", 6}, {"sag", 2}, {"feedback", 6}, {"bright", 0}, {"echo", 0}, {"reverb", 1}}},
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
