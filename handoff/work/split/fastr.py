"""R against a fixed reference, its filter bank kept (the same numbers as PM.rnonlin; checked in __main__)."""
from base import *
class Ref:
    def __init__(s, a):
        s.a = np.asarray(a, float); s.fc = PM.rnonlin_fcs(40, 50., 19739.); L = s.L = 1440; s.lag = 480; n = len(s.a); s.nf = nf = n // L
        X = PM.gammatone_bank(PM.zero_phase_eq(s.a, SR, PM.peaq_weight_db), SR, s.fc); lv = 10 * np.log10(np.mean(s.a[:nf * L].reshape(nf, L) ** 2, 1) + 1e-30)
        u = np.flatnonzero(lv > lv.max() - 40); s.u = u = u[(u >= 1) & (u < nf - 1)]; s.N = 1 << int(np.ceil(np.log2(4 * L))); e = np.arange(-s.lag, s.lag + 1); s.F = []; s.E = []
        for x in X:
            g = np.stack([x[(i - 1) * L:(i + 2) * L] for i in u]); s.F.append(np.fft.rfft(g, s.N, axis=1).astype(np.complex64)); c = np.concatenate([np.zeros((len(u), 1)), np.cumsum(g ** 2, 1)], 1); s.E.append(c[:, L + e + L] - c[:, L + e])
    def R(s, y, detail=False):
        L = s.L; Y = PM.gammatone_bank(PM.zero_phase_eq(np.asarray(y, float), SR, PM.peaq_weight_db), SR, s.fc); e = np.arange(-s.lag, s.lag + 1); M, V = [], []
        for F, E, y_ in zip(s.F, s.E, Y):
            g = np.stack([y_[i * L:(i + 1) * L] for i in s.u]); C = np.fft.irfft(F * np.conj(np.fft.rfft(g, s.N, axis=1)), s.N, axis=1)[:, L + e]; ey = np.sum(g ** 2, 1, keepdims=True)
            M.append(np.max(C / np.sqrt(E * ey + 1e-300), 1)); V.append(10 * np.log10(ey[:, 0] / L + 1e-30))
        M, V = np.array(M), np.array(V); w = np.clip((V - V.max(0, keepdims=True) + 80) / 40, 0, 1); p = np.sum(w * np.clip(M, 0, 1), 0) / np.maximum(np.sum(w, 0), 1e-12); r = float(p.mean()); return (r, M, w) if detail else r
