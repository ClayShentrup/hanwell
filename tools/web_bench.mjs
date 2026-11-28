// CPU of the browser engine (WebAssembly) in Node, on one core: seconds of processing per second of audio, in the
// worklet's 128-sample blocks, best of several passes, at the plug-in's defaults and at a few other settings.
//   node tools/web_bench.mjs --in guitar.wav [--wasm docs/play/hanwell.wasm] [--passes 3]
// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const wasmPath = arg('--wasm', join(root, 'docs/play/hanwell.wasm'));
const passes = Number(arg('--passes', '3'));
const input = arg('--in');
if (!input) { console.error('usage: web_bench.mjs --in guitar.wav [--wasm path] [--passes n]'); process.exit(2); }

const { amp } = await import(pathToFileURL(join(root, 'docs/play/amp.js')));
const { loadAmp } = await import(pathToFileURL(join(root, 'docs/play/player/wasm-amp.js')));

function readWav(path) {   // float32 or 16/24-bit PCM, channels averaged
  const b = readFileSync(path); let o = 12, ch = 0, bits = 0, fmt = 0, sr = 0, data = null;
  while (o + 8 <= b.length) {
    const id = b.toString('latin1', o, o + 4), sz = b.readUInt32LE(o + 4);
    if (id === 'fmt ') { fmt = b.readUInt16LE(o + 8); ch = b.readUInt16LE(o + 10); sr = b.readUInt32LE(o + 12); bits = b.readUInt16LE(o + 22); if (fmt === 0xFFFE) fmt = b.readUInt16LE(o + 32); }
    else if (id === 'data') { data = b.subarray(o + 8, o + 8 + sz); break; }
    o += 8 + sz + (sz & 1);
  }
  const bps = bits / 8, n = Math.floor(data.length / (bps * ch)), out = new Float32Array(n);
  for (let i = 0; i < n; i++) { let s = 0; for (let c = 0; c < ch; c++) { const p = (i * ch + c) * bps; s += fmt === 3 ? data.readFloatLE(p) : bits === 16 ? data.readInt16LE(p) / 32768 : data.readIntLE(p, 3) / 8388608; } out[i] = s / ch; }
  return { x: out, sr };
}

const { x, sr } = readWav(input);
const engine = await loadAmp(readFileSync(wasmPath));
const preset = name => amp.presets.find(p => p.name === name).values;
const settings = [['defaults', {}], ['preset Hanwell (reverb 2)', preset('Hanwell')], ['gain 10', { gain: 10 }], ['preset Full gain', preset('Full gain')]];
for (const [name, knobs] of settings) {
  const vals = Object.fromEntries(amp.params.map(p => [p.key, p.def])); Object.assign(vals, knobs);
  let best = Infinity;
  for (let k = 0; k < passes; k++) {
    const a = engine.create(sr); amp.params.forEach((p, id) => a.setParam(id, vals[p.key])); a.prepare();
    const B = 128, lb = new Float32Array(B), rb = new Float32Array(B);
    const t0 = performance.now();
    for (let i = 0; i + B <= x.length; i += B) a.process(x.subarray(i, i + B), lb, rb, B);
    best = Math.min(best, (performance.now() - t0) / 1000 / (x.length / sr));
    a.destroy();
  }
  console.log(`${name.padEnd(28)} realtime CPU ${(100 * best).toFixed(2)}% of one core`);
}
