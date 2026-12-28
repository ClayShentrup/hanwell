// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginEditor.h"
#include "BinaryData.h"

namespace hui {

juce::Font display(float h) {
    static juce::Typeface::Ptr tf = juce::Typeface::createSystemTypefaceFor(BinaryData::MichromaRegular_ttf, BinaryData::MichromaRegular_ttfSize);
    return juce::Font(juce::FontOptions(tf).withHeight(h));
}
juce::Font text(float h, bool bold) { return juce::Font(juce::FontOptions(h, bold ? juce::Font::bold : juce::Font::plain)); }

// letter-spaced text, drawn glyph by glyph
static void spaced(juce::Graphics& g, juce::Colour col, const juce::String& s, juce::Rectangle<float> r, juce::Justification j, float extra) {
    float w = 0; for (auto c : s) w += juce::GlyphArrangement::getStringWidth(g.getCurrentFont(), juce::String::charToString(c)) + extra;
    w -= extra;
    float x = j.testFlags(juce::Justification::horizontallyCentred) ? r.getCentreX() - w / 2 : (j.testFlags(juce::Justification::right) ? r.getRight() - w : r.getX());
    g.setColour(col);
    for (auto c : s) {
        const auto t = juce::String::charToString(c);
        g.drawText(t, juce::Rectangle<float>(x, r.getY(), 60, r.getHeight()), juce::Justification::centredLeft, false);
        x += juce::GlyphArrangement::getStringWidth(g.getCurrentFont(), t) + extra;
    }
}

// ------------------------------------------------------------------ knobs: black glass, a champagne rim, a thin lit arc
void KnobLook::drawRotarySlider(juce::Graphics& g, int x, int y, int w, int h, float pos, float start, float end, juce::Slider&) {
    const auto b = juce::Rectangle<float>((float)x, (float)y, (float)w, (float)h).reduced(10);
    const float r = juce::jmin(b.getWidth(), b.getHeight()) / 2, cx = b.getCentreX(), cy = b.getCentreY();
    const float ang = start + pos * (end - start);
    // arc track and value
    juce::Path track; track.addCentredArc(cx, cy, r + 7, r + 7, 0, start, end, true);
    g.setColour(kSteel); g.strokePath(track, juce::PathStrokeType(1.5f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
    if (pos > 0.002f) {
        juce::Path arc; arc.addCentredArc(cx, cy, r + 7, r + 7, 0, start, ang, true);
        g.setColour(kAmber.withAlpha(0.13f)); g.strokePath(arc, juce::PathStrokeType(6.f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
        g.setColour(kChampagne); g.strokePath(arc, juce::PathStrokeType(1.6f, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
    }
    // shadow and body
    g.setColour(juce::Colours::black.withAlpha(0.7f)); g.fillEllipse(cx - r + 1, cy - r + 3, 2 * r, 2 * r);
    juce::ColourGradient body(juce::Colour(0xff2c2c2f), cx - r * 0.4f, cy - r * 0.7f, juce::Colour(0xff050506), cx + r * 0.5f, cy + r * 0.9f, true);
    g.setGradientFill(body); g.fillEllipse(cx - r, cy - r, 2 * r, 2 * r);
    // fine knurl around the edge
    g.setColour(juce::Colours::white.withAlpha(0.035f));
    for (int i = 0; i < 48; ++i) { const float a = (float)i / 48 * juce::MathConstants<float>::twoPi; g.drawLine(cx + std::sin(a) * r * 0.86f, cy - std::cos(a) * r * 0.86f, cx + std::sin(a) * r * 0.98f, cy - std::cos(a) * r * 0.98f, 1.f); }
    // rim and top highlight
    g.setColour(kChampagne.withAlpha(0.32f)); g.drawEllipse(cx - r, cy - r, 2 * r, 2 * r, 1.f);
    g.setColour(juce::Colours::white.withAlpha(0.05f)); g.fillEllipse(cx - r * 0.55f, cy - r * 0.8f, r * 1.1f, r * 0.55f);
    // pointer
    const float s0 = r * 0.42f, s1 = r * 0.86f, sn = std::sin(ang), cs = -std::cos(ang);
    g.setColour(kChampagne); g.drawLine(cx + s0 * sn, cy + s0 * cs, cx + s1 * sn, cy + s1 * cs, 2.f);
}

void Toggle::paint(juce::Graphics& g) {
    const bool on = isOn && isOn();
    auto b = getLocalBounds().toFloat().reduced(1);
    g.setColour(on ? kChampagne.withAlpha(0.10f) : juce::Colours::transparentBlack); g.fillRoundedRectangle(b, 3);
    g.setColour(on ? kChampagne.withAlpha(0.75f) : kChampagne.withAlpha(hover ? 0.45f : 0.22f)); g.drawRoundedRectangle(b, 3, 1.f);
    const float dx = b.getX() + 14, dy = b.getCentreY();
    if (on) { juce::ColourGradient glow(kAmber.withAlpha(0.55f), dx, dy, kAmber.withAlpha(0.f), dx + 10, dy, true); g.setGradientFill(glow); g.fillEllipse(dx - 10, dy - 10, 20, 20); }
    g.setColour(on ? kAmber : kSteel); g.fillEllipse(dx - 3, dy - 3, 6, 6);
    g.setFont(display(8.5f));
    spaced(g, on ? kChampagne : kMute, label.toUpperCase(), b.withTrimmedLeft(26), juce::Justification::left, 2.2f);
}

// ------------------------------------------------------------------ panel
static const char* kIdle = "Hover over any control to read what it does.";

Panel::Panel(juce::AudioProcessorValueTreeState& state, std::atomic<float>* lvl) : apvts(state), level(lvl) {
    help = kIdle;
    struct Def { const char* id; const char* label; int x, y, d; const char* help; };
    const Def defs[] = {
        {"gain", "gain", 118, 214, 92, "Gain: a 100k pot between the first JFET stage and a second one biased to clip early. One continuous sweep: clean at the very bottom, the edge of breakup at about 0.5 to 1, crunch from 1.5 to 3, and heavier from there: a Plexi or Astoria turned up at 6-7, a BE-100 HG at 8, a Recto at 9-10."},
        {"jubilee", "clip", 250, 214, 60, "Clip: what kind of distortion, while Gain sets how much. An 11-position switch. At 0 the JFET stages do all of it, soft and round; from 1 to 10 more of it comes from strings of LEDs and silicon diodes: a harder, lopsided edge, at about the same loudness. At clean settings it does little."},
        {"bass", "bass", 400, 214, 60, "Bass: the low end of the tone stack (100k, 220 nF). It sits after the distortion, so it shapes the sound without muddying the gain."},
        {"middle", "middle", 500, 214, 60, "Middle: the tone stack's 2.5k mid control. Pull it back for a scooped rhythm; push it for a voice that cuts."},
        {"treble", "treble", 600, 214, 60, "Treble: the tone stack's 25k treble control with its 4.7 nF cap. The three tone controls lean on each other."},
        {"presence", "presence", 700, 214, 60, "Presence: 100 nF and a 50k pot shunt treble out of the speaker feedback, as on a 2203, so the top end opens up. It works through Feedback: strongest with Feedback high, gentle at the default, nothing to act on at 0."},
        {"master", "master", 850, 214, 60, "Master: a 100k pot after the tone stack: how hard the phase inverter, the power JFETs and the LM3886 are driven. Up to about 7 it is mostly volume (the power section stays clean); from about 7.5 to 10 the power section compresses."},
        {"sag", "sag", 950, 214, 60, "Sag: the supply's give. At 0 the power amp's rails are stiff; turned up, they droop with the load like a valve rectifier's reservoir: earlier breakup when you dig in, a spongier feel, longer notes and some brown-out, with no swell. It acts from about Master 8 up; below that the supply barely moves."},
        {"feedback", "feedback", 1050, 214, 60, "Feedback: a 100k pot sets how much of the speaker signal (through 62k) returns to the phase inverter: up to about 13 dB of feedback. At 0 the power stage blooms and chimes; turned up, the amp tightens and barks."},
        {"echo", "echo", 400, 370, 60, "Echo: a tape-style echo in the effects loop, after the master. One knob raises its level and its repeats together."},
        {"time", "time", 500, 370, 60, "Time: the echo's delay, 60 ms (slapback) to one second."},
        {"reverb", "reverb", 600, 370, 60, "Reverb: a plate after the echo, in the effects loop; with either effect up, each speaker gets its own power stage. One knob raises its level and its length together."},
        {"output", "output", 1050, 370, 60, "Output: the final level, in decibels. It doesn't change the tone."},
    };
    for (const auto& d : defs) {
        Knob k; k.id = d.id; k.label = d.label; k.help = d.help; k.x = d.x; k.y = d.y; k.d = d.d;
        k.s = std::make_unique<juce::Slider>(juce::Slider::RotaryHorizontalVerticalDrag, juce::Slider::NoTextBox);
        k.s->setLookAndFeel(&look);
        k.s->setRotaryParameters(juce::MathConstants<float>::pi * 1.25f, juce::MathConstants<float>::pi * 2.75f, true);
        k.s->setPopupDisplayEnabled(true, true, this);
        k.s->addMouseListener(this, false);
        addAndMakeVisible(*k.s);
        k.a = std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment>(apvts, d.id, *k.s);
        if (auto* prm = apvts.getParameter(d.id)) k.s->setDoubleClickReturnValue(true, prm->convertFrom0to1(prm->getDefaultValue()));
        knobs.push_back(std::move(k));
    }
    struct T { const char* id; const char* label; const char* help; };
    const T ts[] = {
        {"bright", "bright", "Bright: Like a real 2203, Bright is a big lift at low Gain and fades as Gain rises. A 3.3 nF cap across the top of the gain pot (a 2203's 500 pF bright cap, impedance-scaled), switched by a vactrol that fades in over 100 ms, so it never clicks."},
    };
    for (auto& t : ts) {
        auto tg = std::make_unique<Toggle>(t.label);
        const juce::String id = t.id;
        tg->isOn = [this, id] { return apvts.getRawParameterValue(id)->load() > 0.5f; };
        tg->onClick = [this, id] { if (auto* prm = apvts.getParameter(id)) prm->setValueNotifyingHost(prm->getValue() > 0.5f ? 0.f : 1.f); };
        tg->setHelpText(t.help);
        tg->addMouseListener(this, false);
        addAndMakeVisible(*tg);
        apvts.addParameterListener(id, this);
        toggles.push_back(std::move(tg));
    }
    // (1.4) Speaker out: one of four, each its own button
    struct S { const char* label; const char* help; };
    const S so[] = {
        {"line", "Speaker out, Line: the voltage at the speaker's terminals, with no cabinet or microphone. For your own cabinet and mic simulation, or a real guitar speaker."},
        {"cab", "Speaker out, Cab: the cabinet as heard in front of it, with no microphone."},
        {"mic classic", "Speaker out, Mic (classic): the cabinet through the close microphone Hanwell has always had. The default."},
        {"mic sm57", "Speaker out, Mic (SM57): the cabinet with a model of an SM57, on axis, 2.5 cm from the middle of the cone."},
    };
    for (int i = 0; i < 4; ++i) {
        auto tg = std::make_unique<Toggle>(so[i].label);
        tg->isOn = [this, i] { return (int)(apvts.getRawParameterValue("cabmode")->load() + 0.5f) == i; };
        tg->onClick = [this, i] { if (auto* prm = apvts.getParameter("cabmode")) { prm->beginChangeGesture(); prm->setValueNotifyingHost(prm->convertTo0to1((float)i)); prm->endChangeGesture(); } };
        tg->setHelpText(so[i].help);
        tg->addMouseListener(this, false);
        addAndMakeVisible(*tg);
        toggles.push_back(std::move(tg));
    }
    apvts.addParameterListener("cabmode", this);
    buildGround();
    setSize(W, H);
    startTimerHz(24);
}

Panel::~Panel() {
    apvts.removeParameterListener("bright", this);
    apvts.removeParameterListener("cabmode", this);
    for (auto& k : knobs) k.s->setLookAndFeel(nullptr);
}

void Panel::timerCallback() {
    if (still) return;
    const double target = juce::jlimit(0.0, 1.0, (double)(level ? level->load() : 0.f) * 9.0);
    glow += (target > glow ? 0.3 : 0.05) * (target - glow);
    repaint(30, 40, 40, 40);
}

void Panel::resized() {
    for (auto& k : knobs) k.s->setBounds(k.x - k.d / 2 - 10, k.y - k.d / 2 - 10, k.d + 20, k.d + 20);
    toggles[0]->setBounds(W - 50 - 100, 42, 100, 30);
    for (int i = 0; i < 4; ++i) toggles[(size_t)(1 + i)]->setBounds(697 + 138 * (i % 2), 338 + 38 * (i / 2), 130, 30);
}

// brushed graphite: a matte black ground with fine horizontal grain, drawn once
void Panel::buildGround() {
    ground = juce::Image(juce::Image::ARGB, W * 2, H * 2, true);
    juce::Graphics g(ground); g.addTransform(juce::AffineTransform::scale(2.f));
    juce::ColourGradient base(kGraphite, 0, 0, kBlack, 0, (float)H, false);
    g.setGradientFill(base); g.fillAll();
    juce::Random r(1960);
    for (int i = 0; i < 2600; ++i) {
        const float y = r.nextFloat() * H, x0 = r.nextFloat() * W, len = 40 + r.nextFloat() * 260;
        g.setColour((r.nextBool() ? juce::Colours::white : juce::Colours::black).withAlpha(0.012f + r.nextFloat() * 0.02f));
        g.drawHorizontalLine((int)y, x0, x0 + len);
    }
    // a soft sheen across the top
    juce::ColourGradient sheen(juce::Colours::white.withAlpha(0.035f), W * 0.3f, 0, juce::Colours::transparentWhite, W * 0.3f, 160, false);
    g.setGradientFill(sheen); g.fillRect(0, 0, W, 160);
}

void Panel::paint(juce::Graphics& g) {
    g.drawImage(ground, juce::Rectangle<float>(0, 0, (float)W, (float)H));
    // hairline frame
    g.setColour(kChampagne.withAlpha(0.14f)); g.drawRect(juce::Rectangle<float>(12, 12, (float)W - 24, (float)H - 24), 1.f);

    // pilot jewel: warms with the output
    const float jx = 50, jy = 57, gl = (float)(0.45 + 0.55 * glow);
    juce::ColourGradient halo(kAmber.withAlpha(0.28f * gl), jx, jy, kAmber.withAlpha(0.f), jx + 22, jy, true);
    g.setGradientFill(halo); g.fillEllipse(jx - 22, jy - 22, 44, 44);
    juce::ColourGradient jewel(juce::Colour(0xffffe2a8).withAlpha(0.6f + 0.4f * gl), jx - 2, jy - 2, juce::Colour(0xff7a3a08), jx + 5, jy + 5, true);
    g.setGradientFill(jewel); g.fillEllipse(jx - 6, jy - 6, 12, 12);
    g.setColour(kChampagne.withAlpha(0.35f)); g.drawEllipse(jx - 7, jy - 7, 14, 14, 1.f);

    // wordmark
    g.setFont(display(38.f)); g.setColour(kChampagne);
    g.drawText("hanwell", juce::Rectangle<float>(74, 30, 360, 54), juce::Justification::centredLeft);
    g.setFont(display(8.f));
    spaced(g, kBrass, "JFET  /  CLASS AB  /  TWO SPEAKERS", juce::Rectangle<float>(76, 84, 400, 14), juce::Justification::left, 2.6f);

    // hairline under the head, group rules
    g.setColour(kChampagne.withAlpha(0.16f)); g.drawHorizontalLine(122, 40, (float)W - 40);
    g.setFont(display(7.5f));
    auto group = [&](const juce::String& s, float x0, float x1) {
        spaced(g, kMute, s, juce::Rectangle<float>(x0, 140, x1 - x0, 12), juce::Justification::horizontallyCentred, 2.6f);
    };
    auto group2 = [&](const juce::String& s, float x0, float x1) {
        spaced(g, kMute, s, juce::Rectangle<float>(x0, 304, x1 - x0, 12), juce::Justification::horizontallyCentred, 2.6f);
    };
    group("DRIVE", 70, 300); group("TONE", 350, 750); group("POWER", 800, 1100);
    group2("AIR", 350, 650); group2("SPEAKER OUT", 697, 965); group2("LEVEL", 1000, 1100);

    // knob labels and values
    for (auto& k : knobs) {
        const float y = (float)k.y + (k.id == "gain" ? 60.f : 44.f);
        g.setFont(display(8.f));
        spaced(g, kChampagne.withAlpha(0.88f), k.label.toUpperCase(), juce::Rectangle<float>((float)k.x - 70, y, 140, 14), juce::Justification::horizontallyCentred, 2.2f);
        g.setFont(text(11.f)); g.setColour(kMute);
        const double v = k.s->getValue();
        juce::String val = k.id == "output" ? juce::String(v, 1) + " dB" : k.id == "time" ? juce::String((int)v) + " ms"
                         : k.id == "jubilee" && v >= 0.5 ? juce::String((int)(v + 0.5))
                         : ((k.id == "jubilee" || k.id == "echo" || k.id == "reverb") && v < 0.05 ? "off" : (k.id == "feedback" && v < 0.2 ? "none" : juce::String(v, 1)));
        g.drawText(val, juce::Rectangle<float>((float)k.x - 60, y + 16, 120, 14), juce::Justification::centred);
    }

    // footer: the help line, and the address the line comes from
    g.setColour(kChampagne.withAlpha(0.12f)); g.drawHorizontalLine(H - 70, 40, (float)W - 40);
    g.setFont(text(12.5f)); g.setColour(kChampagne.withAlpha(0.72f));
    g.drawFittedText(help, juce::Rectangle<int>(42, H - 62, W - 360, 40), juce::Justification::centredLeft, 2);
    g.setFont(display(7.5f));
    spaced(g, kMute, "LONDON", juce::Rectangle<float>((float)W - 330, (float)H - 49, 290, 14), juce::Justification::right, 2.4f);
}

void Panel::mouseEnter(const juce::MouseEvent& e) {
    for (auto& k : knobs) if (e.eventComponent == k.s.get()) { help = k.help; repaint(); return; }
    for (auto& t : toggles) if (e.eventComponent == t.get()) { help = t->getHelpText(); repaint(); return; }
}
void Panel::mouseExit(const juce::MouseEvent&) { help = kIdle; repaint(); }

} // namespace hui

HanwellEditor::HanwellEditor(HanwellProcessor& p) : AudioProcessorEditor(&p), panel(p.apvts, &p.level) {
    addAndMakeVisible(panel);
    setSize(hui::Panel::W, hui::Panel::H);
}
void HanwellEditor::resized() { panel.setBounds(getLocalBounds()); }
