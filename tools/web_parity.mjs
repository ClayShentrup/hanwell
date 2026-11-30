// Parity: the browser engine (WebAssembly) against the native renderer, sample for sample.
//   node tools/web_parity.mjs --cli build/hanwell_cli --wasm docs/play/hanwell.wasm --in guitar.wav [--bench] [--limit -100]
// Renders the input through both at each setting in web/parity.json (unset knobs at the plug-in's defaults, from
// docs/play/amp.js), and fails if any output sample differs by more than --limit dB relative to that output's peak.
// The input can be any mono or stereo WAV; CI uses the built-in recording, decoded. --bench also reports the realtime
// CPU fraction of the WebAssembly engine (seconds of processing per second of audio, one core, 128-sample blocks).
// --floor (the strict check, 2026-11-29, the coordinator's ruling): at every setting the limit is max(--limit, the native
// engine's own sensitivity floor + 6 dB), the floor being how far the native output moves when the input changes by 1 ppm.
// Where the circuit itself is chaotic (Gain, Clip, Feedback, Presence and the effects all at 10), last-bit differences between
// the builds grow the same way, so a fixed -135 dB would judge the circuit's sensitivity, not the build.
// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const cli = arg('--cli', join(root, 'build/hanwell_cli'));
const wasmPath = arg('--wasm', join(root, 'docs/play/hanwell.wasm'));
const input = arg('--in');
const limitDb = Number(arg('--limit', '-100'));
const useFloor = process.argv.includes('--floor');
const bench = process.argv.includes('--bench');
if (!input) { console.error('usage: web_parity.mjs --in guitar.wav [--cli path] [--wasm path] [--bench]'); process.exit(2); }

const { amp } = await import(pathToFileURL(join(root, 'docs/play/amp.js')));
const { loadAmp } = await import(pathToFileURL(join(root, 'docs/play/player/wasm-amp.js')));
const settings = JSON.parse(readFileSync(join(root, 'web/parity.json'), 'utf8')).settings;

// WAV reading as the native renderer does it: input 1 only (as the plug-in), rounded to float
function readWav(path) {
  const b = readFileSync(path); let o = 12, ch = 0, bits = 0, fmt = 0, sr = 0, data = null;
  while (o + 8 <= b.length) {
    const id = b.toString('latin1', o, o + 4), sz = b.readUInt32LE(o + 4);
    if (id === 'fmt ') {
      fmt = b.readUInt16LE(o + 8); ch = b.readUInt16LE(o + 10); sr = b.readUInt32LE(o + 12); bits = b.readUInt16LE(o + 22);
      if (fmt === 0xFFFE && sz >= 26) fmt = b.readUInt16LE(o + 32);
    } else if (id === 'data') { data = b.subarray(o + 8, o + 8 + sz); break; }
    o += 8 + sz + (sz & 1);
  }
  const bps = bits / 8, n = Math.floor(data.length / (bps * ch)), out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0;
    for (let c = 0; c < 1; c++) {
      const p = (i * ch + c) * bps;
      s += fmt === 3 && bits === 32 ? data.readFloatLE(p) : bits === 16 ? data.readInt16LE(p) / 32768
        : bits === 24 ? data.readIntLE(p, 3) / 8388608 : data.readInt32LE(p) / 2147483648;
    }
    out[i] = s;
  }
  return { x: out, sr };
}

const { x, sr } = readWav(input);
const tail = sr * 4, N = x.length + tail;   // the native renderer adds 4 s of tail
const engine = await loadAmp(readFileSync(wasmPath));
const tmp = mkdtempSync(join(tmpdir(), 'web-parity-'));
const db = v => 20 * Math.log10(Math.max(v, 1e-30));
let worst = -Infinity, fail = false;

for (const s of settings) {
  const vals = Object.fromEntries(amp.params.map(p => [p.key, p.def]));
  Object.assign(vals, s.knobs);
  // native
  const out = join(tmp, 'native.wav');
  execFileSync(cli, [input, out, ...amp.params.map(p => `${p.cli}=${vals[p.key]}`)]);
  const nat = readFileSync(out), nOff = nat.indexOf('data') + 8, nN = (nat.length - nOff) / 8;
  let lim = limitDb, floorTxt = '';
  if (useFloor) {   // the native engine's own sensitivity: the same render with the input 1 ppm louder
    const pin = join(tmp, 'p.wav'), pout = join(tmp, 'p_out.wav'); const w = Buffer.from(readFileSync(input));
    let o2 = 12; while (o2 + 8 <= w.length) { const id = w.toString('latin1', o2, o2 + 4), sz = w.readUInt32LE(o2 + 4); if (id === 'data') { for (let i = o2 + 8; i + 4 <= o2 + 8 + sz; i += 4) w.writeFloatLE(w.readFloatLE(i) * (1 + 1e-6), i); break; } o2 += 8 + sz + (sz & 1); }
    writeFileSync(pin, w); execFileSync(cli, [pin, pout, ...amp.params.map(p => `${p.cli}=${vals[p.key]}`)]);
    const q = readFileSync(pout), qOff = q.indexOf('data') + 8; let pk = 0, dd = 0;
    for (let i = 0; i < nN; i++) for (let c = 0; c < 2; c++) { const a = nat.readFloatLE(nOff + 8 * i + 4 * c), b = q.readFloatLE(qOff + 8 * i + 4 * c); pk = Math.max(pk, Math.abs(a)); dd = Math.max(dd, Math.abs(a - b)); }
    const floor = db(dd / pk); lim = Math.max(limitDb, floor + 6); floorTxt = `, native 1 ppm floor ${floor.toFixed(1)} dB -> limit ${lim.toFixed(1)}`;
  }
  // WebAssembly, in the worklet's 128-sample blocks
  const a = engine.create(sr);
  amp.params.forEach((p, id) => a.setParam(id, vals[p.key]));
  a.prepare();
  const L = new Float32Array(N), R = new Float32Array(N), B = 128, inb = new Float32Array(B), lb = new Float32Array(B), rb = new Float32Array(B);
  const t0 = performance.now();
  for (let i = 0; i < N; i += B) {
    const n = Math.min(B, N - i); inb.fill(0);
    if (i < x.length) inb.set(x.subarray(i, Math.min(i + n, x.length)));
    a.process(inb, lb, rb, n); L.set(lb.subarray(0, n), i); R.set(rb.subarray(0, n), i);
  }
  const secs = (performance.now() - t0) / 1000;
  a.destroy();
  if (nN !== N) { console.log(`${s.name}: length ${N} (wasm) vs ${nN} (native)`); fail = true; continue; }
  let peak = 0, diff = 0, same = 0;
  for (let i = 0; i < N; i++) {
    const l = nat.readFloatLE(nOff + 8 * i), r = nat.readFloatLE(nOff + 8 * i + 4);
    peak = Math.max(peak, Math.abs(l), Math.abs(r));
    const d = Math.max(Math.abs(l - L[i]), Math.abs(r - R[i])); diff = Math.max(diff, d); if (d === 0) same++;
  }
  const rel = db(diff / peak);
  worst = Math.max(worst, rel);
  const ok = rel <= lim;
  if (!ok) fail = true;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${s.name.padEnd(34)} max diff ${diff === 0 ? 'none (bit-identical)' : `${db(diff).toFixed(1)} dBFS = ${rel.toFixed(1)} dB re peak`}`
    + `, ${(100 * same / N).toFixed(1)}% of samples identical` + floorTxt + (bench ? `, realtime CPU ${(secs / (N / sr)).toFixed(3)}` : ''));
}
rmSync(tmp, { recursive: true, force: true });
console.log(`worst: ${worst === -Infinity ? 'bit-identical' : worst.toFixed(1) + ' dB re peak'} (limit ${limitDb} dB)`);
process.exit(fail ? 1 : 0);
