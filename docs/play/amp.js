// hanwell in the browser: everything amp-specific the shared player (player/) needs. The engine binding is
// web/hanwell_web.cpp; this file names its parameters (in the binding's id order), their ranges, defaults, tapers and
// labels exactly as the plug-in has them (source/PluginProcessor.cpp, source/PluginEditor.cpp), the panel layout, the
// wordmark and the colours.
// SPDX-License-Identifier: AGPL-3.0-or-later

const one = v => v.toFixed(1);
const offBelow = v => (v < 0.05 ? 'off' : one(v));

export const amp = {
  name: 'hanwell',
  wasm: 'hanwell.wasm',
  tagline: 'JFET  /  CLASS AB  /  TWO SPEAKERS',
  footer: 'LONDON',
  site: '../',
  source: 'https://github.com/ClayShentrup/hanwell',
  // the plug-in's palette (source/PluginEditor.h)
  colours: { black: '#0a0a0b', graphite: '#161618', steel: '#2b2a28', ink: '#e6d8b8', brass: '#a8885a', mute: '#7b766d', glow: '#ffb347' },
  fonts: { display: 'Michroma', css: 'https://fonts.googleapis.com/css2?family=Michroma&family=Inter:wght@400;500&display=swap' },

  // In the binding's id order. key: the plug-in's name for it; cli: tools/hanwell_cli's; def: the plug-in's default.
  // skew: JUCE's NormalisableRange skew (knob position = ((v - min) / (max - min)) ^ skew). kind: knob, toggle, or
  // input (not on the panel: set by the recording or the live-input calibration).
  params: [
    { key: 'gain', cli: 'gain', label: 'gain', min: 0, max: 10, step: 0.1, def: 6.78, size: 'big', fmt: one,
      help: 'Gain: a 100k pot on its own smooth law between the first JFET stage and a second one biased to clip early. One continuous sweep: clean at 0-1, the edge of breakup at 3, Plexi / Astoria crunch at 5-6, BE-100 HG at 8, Recto saturation at 9-10.' },
    { key: 'clip', cli: 'clip', label: 'clip', min: 0, max: 11, step: 1, def: 0, fmt: v => (v < 0.5 ? 'off' : String(Math.round(v))),
      help: "Clip: what kind of distortion, while Gain sets how much. A 12-position switch. At 0 the JFET stages do all of it, soft and round; from 1 to 11 more of it comes from strings of red LEDs and silicon diodes, a hard, lopsided edge at the same loudness. Clip acts once the amp is distorting; at clean settings it does little by design." },
    { key: 'bass', cli: 'bass', label: 'bass', min: 0, max: 10, step: 0.1, def: 7.11, fmt: one,
      help: 'Bass: the low end of the tone stack (100k, 220 nF), on a log law tuned so every quarter counts. It sits after the distortion, so it shapes the sound without muddying the gain.' },
    { key: 'middle', cli: 'middle', label: 'middle', min: 0, max: 10, step: 0.1, def: 8.32, fmt: one,
      help: "Middle: the tone stack's 2.5k mid control on a 10:1 log law. Pull it back for a scooped rhythm; push it for a voice that cuts." },
    { key: 'treble', cli: 'treble', label: 'treble', min: 0, max: 10, step: 0.1, def: 7.66, fmt: one,
      help: "Treble: the tone stack's 25k treble control with its 4.7 nF cap. The three tone controls lean on each other." },
    { key: 'presence', cli: 'presence', label: 'presence', min: 0, max: 10, step: 0.1, def: 5.11, fmt: one,
      help: 'Presence: 100 nF and a 50k reverse-log pot shunt treble out of the speaker feedback, so the top end opens up, as on a 2203. It acts through the feedback: strongest with Feedback high, nothing to act on at 0.' },
    { key: 'master', cli: 'master', label: 'master', min: 0, max: 10, step: 0.1, def: 4.3, fmt: one,
      help: 'Master: a 100k pot on its own smooth law after the tone stack: how hard the phase inverter, the power JFETs and the LM3886 are driven. Up to about 7 it is mostly volume (the power section stays clean); from about 7.5 to 10 the power section compresses and Sag comes in.' },
    { key: 'sag', cli: 'sag', label: 'sag', min: 0, max: 10, step: 0.1, def: 0.71, fmt: one,
      help: "Sag: the supply's give. At 0 the power amp's rails are stiff; turned up, they droop with the load like a valve rectifier's: earlier breakup when you dig in, dirtier soft picking, a spongier feel, longer notes and some brown-out, with no swell. It works with Master high (about 8 to 10, where the power section is driven); below about 7.5 the supply barely moves and Sag does little." },
    { key: 'feedback', cli: 'feedback', label: 'feedback', min: 0, max: 10, step: 0.1, def: 5.69, fmt: v => (v < 0.2 ? 'none' : one(v)),
      help: 'Feedback: a 100k pot sets how much of the speaker signal (through 62k) returns to the phase inverter, up to about 13 dB. At 0 the power stage blooms and chimes; turned up, the amp tightens and barks.' },
    { key: 'bright', cli: 'bright', label: 'bright', kind: 'toggle', min: 0, max: 1, step: 1, def: 0,
      help: 'Bright: Like a real 2203, Bright is a big lift at low Gain and fades as Gain rises. A 3.3 nF cap across the top of the gain pot (a 2203\'s 500 pF bright cap, impedance-scaled), switched by a vactrol that fades in over 100 ms, so it never clicks.' },
    { key: 'echo', cli: 'echo', label: 'echo', min: 0, max: 10, step: 0.1, def: 0, fmt: offBelow,
      help: 'Echo: a tape-style echo in the effects loop, after the master. One knob raises its level and its repeats together.' },
    { key: 'time', cli: 'time', label: 'time', min: 60, max: 1000, step: 1, def: 350, skew: 0.6, fmt: v => `${Math.round(v)} ms`,
      help: "Time: the echo's delay, 60 ms (slapback) to one second." },
    { key: 'reverb', cli: 'reverb', label: 'reverb', min: 0, max: 10, step: 0.1, def: 0, fmt: offBelow,
      help: 'Reverb: a plate after the echo, in the effects loop; with either effect up, each speaker gets its own power stage. One knob raises its level and its length together.' },
    { key: 'output', cli: 'trim', label: 'output', min: -24, max: 12, step: 0.1, def: 0, fmt: v => `${one(v)} dB`,
      help: "Output: the final level, in decibels. It doesn't change the tone." },
    { key: 'involts', cli: 'involts', label: 'input volts', kind: 'input', min: 0.1, max: 4, step: 0.01, def: 1.6 },
  ],

  // the plug-in's panel: groups of knobs in two rows (the toggles sit in the header)
  layout: [
    [ { title: 'drive', keys: ['gain', 'clip'] }, { title: 'tone', keys: ['bass', 'middle', 'treble', 'presence'] }, { title: 'power', keys: ['master', 'sag', 'feedback'], align: 'end' } ],
    [ { title: 'air', keys: ['echo', 'time', 'reverb'], col: 2 }, { title: 'level', keys: ['output'], col: 3, align: 'end' } ],
  ],
  // the plug-in's presets (source/PluginProcessor.cpp); knobs a preset doesn't name stay where they are
  presets: [
    { name: 'Hanwell', values: { gain: 6.78, clip: 0, bass: 7.11, middle: 8.32, treble: 7.66, presence: 5.11, master: 4.46, sag: 0.67, feedback: 5.69, bright: 0, echo: 0, reverb: 2 } },
    { name: 'Clean, blooming', values: { gain: 0.07, clip: 0, bass: 7.11, middle: 8.32, treble: 7.66, presence: 5.11, master: 6.2, sag: 0.95, feedback: 0, bright: 1, echo: 2, time: 420, reverb: 3 } },
    { name: 'Edge of breakup', values: { gain: 1, clip: 0, bass: 7.11, middle: 8.73, treble: 7.66, presence: 7.19, master: 6, sag: 1.23, feedback: 3.29, bright: 0, echo: 0, reverb: 2 } },
    { name: 'Crunch', values: { gain: 2.5, clip: 0, bass: 6.5, middle: 8.32, treble: 8.38, presence: 7.19, master: 4.52, sag: 0.95, feedback: 5.69, bright: 1, echo: 0, reverb: 1 } },
    { name: 'Singing lead', values: { gain: 7.4, clip: 5, bass: 7.11, middle: 9.23, treble: 7.66, presence: 7.19, master: 4.2, sag: 0.95, feedback: 5.69, bright: 0, echo: 3, time: 380, reverb: 3 } },
    { name: 'Full gain', values: { gain: 9.62, clip: 0, bass: 8.31, middle: 6.77, treble: 7.66, presence: 7.19, master: 4.58, sag: 0.67, feedback: 6.79, bright: 0, echo: 0, reverb: 1 } },
    { name: 'Heavy crunch', values: { gain: 6.53, clip: 0, bass: 6.5, middle: 8.32, treble: 8.38, presence: 7.19, master: 4.3, sag: 0.95, feedback: 5.69, bright: 1, echo: 0, reverb: 1 } }
  ],
  idleHelp: 'Hover over or focus any control to read what it does.',

  // live input: the engine reads 0 dBFS as this many volts at the guitar jack (the plug-in's default calibration)
  input: {
    volts: 1.6,
    aimDb: -6,
    note: 'Hanwell reads full scale (0 dBFS) as 1.6 volts from the guitar, as the plug-in does by default. A passive guitar played hard peaks at roughly 0.5 to 1 volt, about -6 dBFS here, so set the input trim until your hardest playing peaks near -6 on the input meter (the built-in recording peaks at -5.5). Much hotter and the amp hears a hotter guitar than yours; much quieter and it cleans up.',
  },
};
