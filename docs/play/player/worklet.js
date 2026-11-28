// The audio thread of the browser amp player: the amp engine (WebAssembly, wasm-amp.js) in an AudioWorkletProcessor.
// Source: a built-in recording (held here, so the transport is sample-accurate) or the live input (one chosen channel).
// Then the input trim, the engine, a bypass crossfade to the dry signal, the listening volume, meters and an analysis
// tap. Amp-agnostic: the amp's parameters arrive as numbered values.
// SPDX-License-Identifier: AGPL-3.0-or-later
import { loadAmp } from './wasm-amp.js';

const now = globalThis.performance ? () => performance.now() : () => Date.now();
const QUANTUM = 128;

class AmpPlayer extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const o = options.processorOptions;
    this.values = o.values.slice();            // every parameter, by id
    this.pending = new Map();                  // changes not yet handed to the engine
    this.amp = null;
    // source and transport
    this.source = o.source || 'recording';
    this.rec = o.recording || null; this.pos = 0; this.playing = !!o.playing; this.loop = o.loop !== false;
    this.channel = 0; this.channels = 0;
    // gains, smoothed per sample (one pole, ~8 ms): no steps, so no zipper noise
    this.k = 1 - Math.exp(-1 / (0.008 * sampleRate));
    this.trim = 1; this.trimT = 1; this.vol = 1; this.volT = 1; this.bypass = !!o.bypass; this.wet = this.bypass ? 0 : 1;
    // meters, analysis tap, load
    this.inPk = 0; this.outPk = 0; this.meterN = 0; this.meterEvery = Math.round(0.033 * sampleRate / QUANTUM);
    this.stats = { n: 0, in: 0, l: 0, r: 0, pk: 0 };
    this.busy = 0; this.span = 0; this.debt = 0; this.load = 0;
    this.mono = new Float32Array(QUANTUM); this.L = new Float32Array(QUANTUM); this.R = new Float32Array(QUANTUM);
    this.port.onmessage = e => this.message(e.data);
    loadAmp(o.wasm).then(engine => {
      const t0 = now();
      this.amp = engine.create(sampleRate);
      this.values.forEach((v, id) => this.amp.setParam(id, v));
      this.amp.prepare();
      this.port.postMessage({ type: 'ready', ms: now() - t0, sampleRate });
    }).catch(err => this.port.postMessage({ type: 'error', message: String(err && err.message || err) }));
  }

  message(m) {
    switch (m.type) {
      case 'param': this.values[m.id] = m.value; this.pending.set(m.id, m.value); break;
      case 'recording': this.rec = m.data; this.pos = 0; break;
      case 'source': this.source = m.source; break;
      case 'transport':
        if ('loop' in m) this.loop = m.loop;
        if ('pos' in m) this.pos = Math.max(0, Math.min(m.pos, this.rec ? this.rec.length : 0));
        if ('playing' in m) this.playing = m.playing;
        this.port.postMessage({ type: 'pos', pos: this.pos, playing: this.playing });
        break;
      case 'channel': this.channel = m.channel; break;
      case 'trim': this.trimT = Math.pow(10, m.db / 20); break;
      case 'volume': this.volT = m.db <= -60 ? 0 : Math.pow(10, m.db / 20); break;
      case 'bypass': this.bypass = m.on; break;
      case 'stats':   // RMS and peak since the last reset (the analysis tap)
        { const s = this.stats, rms = x => Math.sqrt(x / Math.max(s.n, 1));
          this.port.postMessage({ type: 'stats', id: m.id, n: s.n, inRms: rms(s.in), outRmsL: rms(s.l), outRmsR: rms(s.r), outPeak: s.pk }); }
        if (m.reset) this.stats = { n: 0, in: 0, l: 0, r: 0, pk: 0 };
        break;
    }
  }

  process(inputs, outputs) {
    const out = outputs[0], oL = out[0], oR = out[1] || out[0], n = oL.length, x = this.mono;
    // 1. the source, mono
    x.fill(0);
    if (this.source === 'live') {
      const inp = inputs[0] || [];
      if (inp.length !== this.channels) { this.channels = inp.length; this.port.postMessage({ type: 'channels', count: inp.length }); }
      const c = inp[Math.min(this.channel, inp.length - 1)];
      if (c) x.set(c);
    } else if (this.rec && this.playing && this.amp) {   // the transport waits for the engine
      const r = this.rec;
      for (let i = 0; i < n; i++) {
        if (this.pos >= r.length) {
          if (this.loop) this.pos = 0;
          else { this.playing = false; this.port.postMessage({ type: 'ended' }); break; }
        }
        x[i] = r[this.pos++];
      }
    }
    // 2. input trim (live input only; the recordings are calibrated), input meter
    const live = this.source === 'live';
    let pk = this.inPk;
    for (let i = 0; i < n; i++) {
      if (live) { this.trim += this.k * (this.trimT - this.trim); x[i] *= this.trim; }
      const a = Math.abs(x[i]); if (a > pk) pk = a;
    }
    this.inPk = pk;
    // 3. the amp: parameter changes go in once per block, as a plug-in host applies them. A change that makes the
    // engine rebuild a large table can take longer than a block; after one, further changes wait until the time is
    // made up, so knob drags never hold the audio thread for longer than it has
    const t0 = now();
    if (this.amp) {
      if (this.pending.size && this.debt <= 0) {
        for (const [id, v] of this.pending) this.amp.setParam(id, v);
        this.pending.clear();
      }
      this.amp.process(x, this.L, this.R, n);
    } else { this.L.fill(0); this.R.fill(0); }
    const dt = now() - t0, budget = 1000 * n / sampleRate;
    this.debt = Math.max(0, this.debt + dt - 0.5 * budget);
    this.busy += dt; this.span += budget;
    if (this.span >= 1000) { this.load = this.busy / this.span; this.busy = 0; this.span = 0; }   // over the last second
    // 4. bypass crossfade, volume, output meter, analysis tap
    const wetT = this.bypass ? 0 : 1, s = this.stats;
    let opk = this.outPk;
    for (let i = 0; i < n; i++) {
      this.wet += 2 * this.k * (wetT - this.wet);
      this.vol += this.k * (this.volT - this.vol);
      const dry = x[i] * (1 - this.wet);
      const l = (this.L[i] * this.wet + dry) * this.vol, r = (this.R[i] * this.wet + dry) * this.vol;
      oL[i] = l; if (oR !== oL) oR[i] = r;
      const a = Math.max(Math.abs(l), Math.abs(r)); if (a > opk) opk = a;
      s.in += x[i] * x[i]; s.l += l * l; s.r += r * r; if (a > s.pk) s.pk = a;
    }
    s.n += n; this.outPk = opk;
    for (let c = 2; c < out.length; c++) out[c].fill(0);
    // 5. reports, ~30 times a second
    if (++this.meterN >= this.meterEvery) {
      this.port.postMessage({ type: 'meter', in: this.inPk, out: this.outPk, pos: this.pos, playing: this.playing,
        load: this.load, ready: !!this.amp });
      this.meterN = 0; this.inPk = 0; this.outPk = 0;
    }
    return true;
  }
}

registerProcessor('amp-player', AmpPlayer);
