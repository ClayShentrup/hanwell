// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginProcessor.h"
#include "PluginEditor.h"
#include "Presets.h"

HanwellProcessor::HanwellProcessor()
    : AudioProcessor(BusesProperties()
                         .withInput("Input", juce::AudioChannelSet::stereo(), true)
                         .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      apvts(*this, nullptr, "Hanwell", createLayout()) {}

juce::AudioProcessorValueTreeState::ParameterLayout HanwellProcessor::createLayout() {
    using namespace juce;
    AudioProcessorValueTreeState::ParameterLayout l;
    const hw::Params d;   // the defaults: the engine's own (one place for the plug-in, the renderer, the tests and the suite)
    auto knob = [&](const char* id, const char* name, float def) {
        l.add(std::make_unique<AudioParameterFloat>(ParameterID{id, 1}, name, NormalisableRange<float>(0.f, 10.f, 0.1f), def));
    };
    knob("gain", "Gain", (float)d.gain);
    knob("bass", "Bass", (float)d.bass);
    knob("middle", "Middle", (float)d.middle);
    knob("treble", "Treble", (float)d.treble);
    knob("presence", "Presence", (float)d.presence);
    knob("feedback", "Feedback", (float)d.feedback);
    knob("sag", "Sag", (float)d.sag);
    knob("jubilee", "Clip", (float)d.jubilee);   // ID kept "jubilee" so saved sessions and presets load
    knob("master", "Master", (float)d.master);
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
    setLatencySamples(engine.latencySamples());   // (1.3) the converters' delay, so a host keeps Hanwell aligned with a dry or parallel track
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
    // a guitar is one signal: input 1 only (a guitar on input 1 of a stereo track must not arrive 6 dB down, nor input 2
    // be mixed in; a mono signal copied to both inputs gives the same thing)
    if (nin > 0) std::copy(buffer.getReadPointer(0), buffer.getReadPointer(0) + n, mono.begin());
    else std::fill(mono.begin(), mono.begin() + n, 0.f);
    if ((int)outR.size() < n) outR.resize((size_t)n);
    engine.setParams(readParams());
    engine.process(mono.data(), mono.data(), outR.data(), n);   // left written over the input buffer
    for (int i = 0; i < n; ++i) meter += meterCoef * (std::abs((double)mono[(size_t)i]) - meter);
    level.store((float)meter);
    if (nout == 1) { for (int i = 0; i < n; ++i) buffer.getWritePointer(0)[i] = 0.5f * (mono[(size_t)i] + outR[(size_t)i]); }
    else { buffer.copyFrom(0, 0, mono.data(), n); buffer.copyFrom(1, 0, outR.data(), n); for (int c = 2; c < nout; ++c) buffer.clear(c, 0, n); }
}

// ------------------------------------------------------------------ presets: the stations on the gain knob (source/Presets.h)
using hw::presets;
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
