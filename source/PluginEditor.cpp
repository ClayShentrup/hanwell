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
    struct Def { const char* id; const char* label; const char* help; };
    const Def defs[] = {
        {"gain", "gain", "Gain: the preamp's 1M volume control, ahead of a cold-biased clipper stage. Low, it cleans up and sings; in the middle it's Plexi and Page; up high it's an Astoria cranked, then Friedman."},
        {"bass", "bass", "Bass: the low end of the Marshall tone stack (1M, .022 uF). It shapes the preamp, so turned up with high gain it thickens and loosens."},
        {"middle", "middle", "Middle: the stack's 25k mid control. Pull it back for scooped heavy rhythm; push it for the voice of a classic lead."},
        {"treble", "treble", "Treble: the 250k treble control with its 470 pF cap. Like every Marshall stack, the three tone controls lean on each other."},
        {"presence", "presence", "Presence: shunts the treble out of the speaker feedback, so the top end opens up. Works with Feedback; with Feedback at 0 it has nothing to act on."},
        {"feedback", "feedback", "Feedback: how much of the speaker signal returns to the phase inverter. At 0 the EL34s bloom and chime like a no-feedback British combo; turned up, the amp tightens into a barking Marshall."},
        {"sag", "sag", "Sag: resistance in the power supply. At 0 the supply is stiff and punchy; turned up it gives way under a hard chord and swells back, like a valve rectifier and then some."},
        {"jubilee", "jubilee", "Jubilee: the 1987 Silver Jubilee's red-LED clipper, asymmetric, before the tone stack. 0 switches it out; turned up it rounds the top of each note into a smooth, singing edge."},
        {"master", "master", "Master: how hard the phase inverter and the two EL34s are driven. Push it for power-amp compression and sag."},
        {"output", "output", "Output: the final level, in decibels. It doesn't change the tone."},
    };
    // groups: gain | bass middle treble presence | feedback sag jubilee | master output
    const int xs[] = {116, 262, 352, 442, 532, 672, 762, 852, 978, 1058};
    for (int i = 0; i < 10; ++i) {
        const auto& d = defs[i];
        Knob k; k.id = d.id; k.label = d.label; k.help = d.help; k.x = xs[i]; k.d = i == 0 ? 100 : (i == 9 ? 54 : 66);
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
        {"bright", "bright", "Bright: a 1 nF cap across the top of the gain control. Adds sparkle at low gain, where a Plexi's bright channel lives."},
        {"tight", "tight", "Tight: shrinks the first stage's cathode bypass, so less low end is amplified before the distortion. For drop tunings and fast palm-muting."},
        {"saturation", "saturation", "Saturation: an extra 12AX7 gain stage and a pair of 5.1 V Zener diodes, after the Pink Taco's. Turns the top of the gain knob into Friedman territory and past it."},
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
    buildGround();
    setSize(W, H);
    startTimerHz(24);
}

Panel::~Panel() {
    for (auto id : {"bright", "tight", "saturation"}) apvts.removeParameterListener(id, this);
    for (auto& k : knobs) k.s->setLookAndFeel(nullptr);
}

void Panel::timerCallback() {
    if (still) return;
    const double target = juce::jlimit(0.0, 1.0, (double)(level ? level->load() : 0.f) * 9.0);
    glow += (target > glow ? 0.3 : 0.05) * (target - glow);
    repaint(30, 40, 40, 40);
}

void Panel::resized() {
    for (auto& k : knobs) k.s->setBounds(k.x - k.d / 2 - 10, 208 - k.d / 2 - 10, k.d + 20, k.d + 20);
    int x = W - 50;
    for (int i = (int)toggles.size() - 1; i >= 0; --i) { const int w = i == 2 ? 132 : 92; x -= w; toggles[(size_t)i]->setBounds(x, 42, w, 30); x -= 10; }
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
    spaced(g, kBrass, "FIFTY WATTS  /  TWO EL34", juce::Rectangle<float>(76, 84, 360, 14), juce::Justification::left, 2.6f);

    // hairline under the head, group rules
    g.setColour(kChampagne.withAlpha(0.16f)); g.drawHorizontalLine(122, 40, (float)W - 40);
    g.setFont(display(7.5f));
    auto group = [&](const juce::String& s, float x0, float x1) {
        spaced(g, kMute, s, juce::Rectangle<float>(x0, 134, x1 - x0, 12), juce::Justification::horizontallyCentred, 2.6f);
    };
    group("DRIVE", 66, 166); group("TONE", 217, 577); group("POWER", 627, 897); group("LEVEL", 943, 1093);

    // knob labels and values
    for (auto& k : knobs) {
        const float y = 278;
        g.setFont(display(8.f));
        spaced(g, kChampagne.withAlpha(0.88f), k.label.toUpperCase(), juce::Rectangle<float>((float)k.x - 70, y, 140, 14), juce::Justification::horizontallyCentred, 2.2f);
        g.setFont(text(11.f)); g.setColour(kMute);
        const double v = k.s->getValue();
        juce::String val = k.id == "output" ? juce::String(v, 1) + " dB" : (k.id == "jubilee" && v < 0.05 ? "off" : (k.id == "feedback" && v < 0.2 ? "none" : juce::String(v, 1)));
        g.drawText(val, juce::Rectangle<float>((float)k.x - 60, y + 16, 120, 14), juce::Justification::centred);
    }

    // footer: the help line, and the address the line comes from
    g.setColour(kChampagne.withAlpha(0.12f)); g.drawHorizontalLine(H - 70, 40, (float)W - 40);
    g.setFont(text(12.5f)); g.setColour(kChampagne.withAlpha(0.72f));
    g.drawFittedText(help, juce::Rectangle<int>(42, H - 62, W - 360, 40), juce::Justification::centredLeft, 2);
    g.setFont(display(7.5f));
    spaced(g, kMute, "76 UXBRIDGE ROAD  /  HANWELL  /  1960", juce::Rectangle<float>((float)W - 330, (float)H - 49, 290, 14), juce::Justification::right, 2.4f);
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
