// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <atomic>
#include "dsp/Hanwell.h"

class HanwellProcessor : public juce::AudioProcessor {
public:
    HanwellProcessor();
    ~HanwellProcessor() override = default;

    void prepareToPlay(double sampleRate, int samplesPerBlock) override;
    void releaseResources() override {}
    bool isBusesLayoutSupported(const BusesLayout& layouts) const override;
    void processBlock(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;
    // (1.4) a host's reset (VST3 setProcessing, AU Reset, CLAP reset) and the end of a bypass: the amp starts from rest at the next block.
    // Only marked here, since a host may call it off the audio thread. Until 1.4 neither cleared anything
    void reset() override { clear.store(true); }
    void processBlockBypassed(juce::AudioBuffer<float>& b, juce::MidiBuffer& m) override { clear.store(true); AudioProcessor::processBlockBypassed(b, m); }

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    const juce::String getName() const override { return "Hanwell"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override { return 6.0; }

    int getNumPrograms() override;
    int getCurrentProgram() override { return program; }
    void setCurrentProgram(int) override;
    const juce::String getProgramName(int) override;
    void changeProgramName(int, const juce::String&) override {}

    void getStateInformation(juce::MemoryBlock& destData) override;
    void setStateInformation(const void* data, int sizeInBytes) override;

    juce::AudioProcessorValueTreeState apvts;
    static juce::AudioProcessorValueTreeState::ParameterLayout createLayout();
    std::atomic<float> level{0.f};   // smoothed output level: the pilot jewel warms with it

private:
    hw::Engine engine;
    std::atomic<bool> clear{false};
    std::vector<float> mono, outR;
    int program = 0;
    double meter = 0, meterCoef = 0.001;
    hw::Params readParams() const;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(HanwellProcessor)
};
