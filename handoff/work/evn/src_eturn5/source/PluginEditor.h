// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_gui_basics/juce_gui_basics.h>
#include "PluginProcessor.h"

namespace hui {

// palette: matte black, brushed graphite, champagne ink, one amber pilot light
const juce::Colour kBlack{0xff0a0a0b}, kGraphite{0xff161618}, kSteel{0xff2b2a28}, kChampagne{0xffe6d8b8}, kBrass{0xffa8885a},
                   kMute{0xff7b766d}, kAmber{0xffffb347};

juce::Font display(float h);   // Michroma
juce::Font text(float h, bool bold = false);

class KnobLook : public juce::LookAndFeel_V4 {
public:
    void drawRotarySlider(juce::Graphics&, int x, int y, int w, int h, float pos, float start, float end, juce::Slider&) override;
};

class Toggle : public juce::Component {
public:
    explicit Toggle(juce::String label) : label(std::move(label)) {}
    std::function<bool()> isOn;
    std::function<void()> onClick;
    void paint(juce::Graphics&) override;
    void mouseUp(const juce::MouseEvent& e) override { if (e.mouseWasClicked() && onClick) onClick(); }
    void mouseEnter(const juce::MouseEvent&) override { hover = true; repaint(); }
    void mouseExit(const juce::MouseEvent&) override { hover = false; repaint(); }
private:
    juce::String label; bool hover = false;
};

class Panel : public juce::Component, private juce::AudioProcessorValueTreeState::Listener, private juce::AsyncUpdater, private juce::Timer {
public:
    Panel(juce::AudioProcessorValueTreeState& state, std::atomic<float>* level);
    ~Panel() override;
    void paint(juce::Graphics&) override;
    void resized() override;
    void mouseEnter(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    static constexpr int W = 1120, H = 520;
    void setStill(bool s) { still = s; }
    void setGlow(double g) { glow = g; }
private:
    juce::AudioProcessorValueTreeState& apvts;
    std::atomic<float>* level;
    KnobLook look;
    struct Knob { juce::String id, label, help; std::unique_ptr<juce::Slider> s; std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment> a; int x = 0, y = 0, d = 60; };
    std::vector<Knob> knobs;
    std::vector<std::unique_ptr<Toggle>> toggles;
    juce::String help;
    juce::Image ground;
    double glow = 0; bool still = false;
    void buildGround();
    void parameterChanged(const juce::String&, float) override { triggerAsyncUpdate(); }
    void handleAsyncUpdate() override { for (auto& t : toggles) t->repaint(); }
    void timerCallback() override;
};

} // namespace hui

class HanwellEditor : public juce::AudioProcessorEditor {
public:
    explicit HanwellEditor(HanwellProcessor&);
    void resized() override;
    void paint(juce::Graphics& g) override { g.fillAll(hui::kBlack); }
    hui::Panel& getPanel() { return panel; }
private:
    hui::Panel panel;
};
