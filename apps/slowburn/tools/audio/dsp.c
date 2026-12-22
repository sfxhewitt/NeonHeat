/*
 * NEON HEAT: SLOWBURN sound tools. The sample-by-sample half of the synthesiser: everything that carries state from one
 * sample to the next and would crawl in Python. nhdsp.py builds this with gcc -O3 and calls it on float64 arrays.
 * All original code; no samples anywhere.
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#if defined(__SSE__)
#include <xmmintrin.h>
#endif
#define PI 3.14159265358979323846
#define TAU 6.28318530717958647692
typedef double D;

static void ftz(void) {
#if defined(__SSE__)
  _mm_setcsr(_mm_getcsr() | 0x8040);
#endif
}

/* ---------------------------------------------------------------- random */
typedef struct { uint64_t s; } Rng;
static inline uint64_t rnext(Rng *r) {
  uint64_t x = r->s;
  x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
  r->s = x;
  return x * 2685821657736338717ULL;
}
static Rng rinit(uint64_t seed) {
  Rng r = { seed * 0x9E3779B97F4A7C15ULL + 0x1234567ULL };
  if (!r.s) r.s = 1;
  for (int i = 0; i < 4; i++) rnext(&r);
  return r;
}
static inline D ru(Rng *r) { return (rnext(r) >> 11) * (1.0 / 9007199254740992.0); }
static inline D rb(Rng *r) { return 2.0 * ru(r) - 1.0; }

/* ---------------------------------------------------------------- filters */
/* Trapezoidal state-variable filter with audio-rate cutoff and Q. mode 0 low, 1 band (unity peak), 2 high, 3 notch. */
void svf(const D *x, D *y, int n, const D *fc, const D *q, int mode, D sr) {
  ftz();
  D s1 = 0, s2 = 0, lf = -1, g = 0;
  for (int i = 0; i < n; i++) {
    D f = fc[i];
    if (f != lf) {
      D c = f < 5 ? 5 : (f > sr * 0.49 ? sr * 0.49 : f);
      g = tan(PI * c / sr);
      lf = f;
    }
    D k = 1.0 / q[i];
    D a1 = 1.0 / (1.0 + g * (g + k)), a2 = g * a1, a3 = g * a2;
    D v3 = x[i] - s2;
    D v1 = a1 * s1 + a2 * v3;
    D v2 = s2 + a2 * s1 + a3 * v3;
    s1 = 2 * v1 - s1;
    s2 = 2 * v2 - s2;
    switch (mode) {
      case 0: y[i] = v2; break;
      case 1: y[i] = k * v1; break;
      case 2: y[i] = x[i] - k * v1 - v2; break;
      default: y[i] = x[i] - k * v1; break;
    }
  }
}

/* Four-pole ladder, zero-delay feedback, tanh in the loop, run at twice the rate inside. res 0..1.1, drive >= 0.1 */
void ladder(const D *x, D *y, int n, const D *fc, const D *res, D drive, D sr) {
  ftz();
  D s[4] = { 0, 0, 0, 0 }, px = 0, lf = -1, G = 0, g1 = 0;
  D sr2 = sr * 2;
  for (int i = 0; i < n; i++) {
    D f = fc[i];
    if (f != lf) {
      D c = f < 8 ? 8 : (f > sr * 0.46 ? sr * 0.46 : f);
      D g = tan(PI * c / sr2);
      G = g / (1 + g);
      g1 = 1 / (1 + g);
      lf = f;
    }
    D k = 4.0 * res[i], out = 0;
    for (int o = 0; o < 2; o++) {
      D in = o ? x[i] : 0.5 * (px + x[i]);
      D S = G * G * G * s[0] * g1 + G * G * s[1] * g1 + G * s[2] * g1 + s[3] * g1;
      D G4 = G * G * G * G;
      D u = (in * drive - k * S) / (1 + k * G4);
      u = tanh(u);
      D v = u;
      for (int p = 0; p < 4; p++) {
        D w = (v - s[p]) * G;
        D z = w + s[p];
        s[p] = z + w;
        v = z;
      }
      out = v;
    }
    px = x[i];
    y[i] = out * (1 + 0.6 * k) / drive;
  }
}

/* ---------------------------------------------------------------- oscillators */
/* Band-limited wavetable: tab holds `levels` tables of size+1 points; level l keeps harmonics up to (size/4) >> l. */
static inline D wtread(const D *tab, int size, int lev, D ph) {
  D p = ph * size;
  int i = (int)p;
  D f = p - i;
  const D *t = tab + (size_t)lev * (size + 1);
  return t[i] + (t[i + 1] - t[i]) * f;
}
static inline int wtlevel(D hz, D sr, int levels, int size) {
  D l = log2((size / 4) * hz * 2.0 / sr);
  int i = l <= 0 ? 0 : (int)ceil(l);
  return i >= levels ? levels - 1 : i;
}
void wt(D *y, int n, const D *hz, const D *tab, int levels, int size, D ph0, D sr) {
  D ph = ph0 - floor(ph0), lf = -1;
  int lev = 0;
  for (int i = 0; i < n; i++) {
    if (hz[i] != lf) { lf = hz[i]; lev = wtlevel(lf, sr, levels, size); }
    y[i] += wtread(tab, size, lev, ph);
    ph += hz[i] / sr;
    ph -= (int)ph;
  }
}
/* Unison stack: `voices` copies detuned over +-cents, spread over the stereo field, each with its own slow drift. */
void uni(D *L, D *R, int n, const D *hz, const D *tab, int levels, int size, int voices, D cents, D width, D drift, uint64_t seed, D sr) {
  Rng r = rinit(seed);
  for (int v = 0; v < voices; v++) {
    D pos = voices > 1 ? 2.0 * v / (voices - 1) - 1.0 : 0.0;
    D shape = pos * (0.6 + 0.4 * fabs(pos));
    D det = cents * shape + rb(&r) * cents * 0.08;
    D pan = voices > 1 ? ((v & 1) ? 1 : -1) * (0.25 + 0.75 * fabs(pos)) * width : 0;
    D gl = cos((pan + 1) * PI / 4), gr = sin((pan + 1) * PI / 4);
    D g = 1.0 / sqrt((D)voices) * 1.4142;
    D ph = ru(&r), lp = ru(&r) * TAU, lp2 = ru(&r) * TAU;
    D lr = 0.13 + 0.35 * ru(&r), lr2 = 0.9 + 1.7 * ru(&r);
    D ratio = 1, lf = -1;
    int lev = 0;
    for (int i = 0; i < n; i++) {
      if ((i & 31) == 0) {
        D t = i / sr;
        D c = det + drift * (sin(lp + TAU * lr * t) + 0.35 * sin(lp2 + TAU * lr2 * t));
        ratio = exp2(c / 1200.0);
        lf = -1;
      }
      D f = hz[i] * ratio;
      if (lf < 0 || fabs(f - lf) > 0.02 * lf) { lf = f; lev = wtlevel(f, sr, levels, size); }
      D s = wtread(tab, size, lev, ph) * g;
      L[i] += s * gl;
      R[i] += s * gr;
      ph += f / sr;
      ph -= (int)ph;
    }
  }
}

/* ---------------------------------------------------------------- modal bank */
/* Adds m decaying partials. t0 in seconds, d60 = time to fall 60 dB, att = attack seconds (0 = instant). */
void modes(D *L, D *R, int n, int m, const D *t0, const D *f, const D *d60, const D *a, const D *ph, const D *pan, D att, D sr) {
  ftz();
  for (int j = 0; j < m; j++) {
    if (f[j] >= sr * 0.48 || f[j] <= 0) continue;
    int i0 = (int)(t0[j] * sr);
    if (i0 < 0) i0 = 0;
    D k = pow(10.0, -3.0 / (d60[j] * sr));
    D w = TAU * f[j] / sr, cr = k * cos(w), ci = k * sin(w);
    D zr = a[j] * sin(ph[j]), zi = a[j] * cos(ph[j]);
    int len = (int)(d60[j] * sr * 1.6);
    if (i0 + len > n) len = n - i0;
    D gl = cos((pan[j] + 1) * PI / 4) * 1.4142, gr = sin((pan[j] + 1) * PI / 4) * 1.4142;
    D ak = att > 0 ? exp(-1.0 / (att * sr)) : 0, ae = att > 0 ? 1 : 0;
    D *l = L + i0, *r = R + i0;
    for (int i = 0; i < len; i++) {
      D s = zr * (1 - ae);
      ae *= ak;
      l[i] += s * gl;
      r[i] += s * gr;
      D t = zr * cr + zi * ci;
      zi = zi * cr - zr * ci;
      zr = t;
    }
  }
}

/* ---------------------------------------------------------------- strings */
/* Plucked string: noise burst into a fractional delay loop with one-pole loss, stiffness allpasses and a pick comb.
 * hz per sample (bends, vibrato). damp = loop brightness 0..1 (1 bright), t60 seconds at the fundamental. */
void pluck(D *y, int n, const D *hz, D bright, D t60, D pick, D pickup, D stiff, D hard, uint64_t seed, D sr) {
  ftz();
  Rng r = rinit(seed);
  int N = 1 << 13, M = N - 1;
  D *d = calloc(N, sizeof(D));
  D *ex = calloc(n + N, sizeof(D));
  D P0 = sr / hz[0];
  int bl = (int)(P0 + 0.5);
  D lp = 0, c = exp(-TAU * (300 + 9000 * hard) / sr);
  for (int i = 0; i < bl; i++) {
    D w = (0.35 * (2.0 * i / bl - 1) + 0.65 * rb(&r)) * sin(PI * (i + 0.5) / bl);
    lp = w + (lp - w) * c;
    ex[i] += lp;
    int k = i + (int)(pick * P0);
    if (k < n) ex[k] -= lp * 0.92;
  }
  D z = 0, a1 = 0, a2 = 0, x1 = 0, x2 = 0, dc = 0, dx = 0;
  int w = 0;
  D s = 0.5 * (1 - bright);
  for (int i = 0; i < n; i++) {
    D P = sr / hz[i];
    D g = pow(10.0, -3.0 * P / (t60 * sr));
    D dl = P - (s / (1 - s + 1e-9)) * 1.0 - 2.0 * (1 - stiff) / (1 + stiff);
    D rp = w - dl + 2.0 * N;
    int ip = (int)rp;
    D fr = rp - ip;
    /* four-point Lagrange read keeps the top end alive */
    D ym = d[(ip - 1) & M], y0 = d[ip & M], y1 = d[(ip + 1) & M], y2 = d[(ip + 2) & M];
    D c0 = y0, c1 = y1 - ym / 3 - y0 / 2 - y2 / 6, c2 = 0.5 * (ym + y1) - y0, c3 = (y2 - ym) / 6 + 0.5 * (y0 - y1);
    D v = ((c3 * fr + c2) * fr + c1) * fr + c0;
    z = (1 - s) * v + s * z;
    D ap = -stiff * z + x1 + stiff * a1; x1 = z; a1 = ap;
    D aq = -stiff * ap + x2 + stiff * a2; x2 = ap; a2 = aq;
    D in = ex[i] + g * aq;
    d[w & M] = in;
    D tap = d[(w - (int)(pickup * P)) & M];
    D o = in - 0.45 * tap;
    dc = o - dx + 0.9985 * dc; dx = o;
    y[i] += dc;
    w = (w + 1) & M;
  }
  free(d);
  free(ex);
}

/* ---------------------------------------------------------------- voices */
/* One singer: wavetable glottis -> cascade of five formant resonators whose targets glide (nk frames of 5 F, 5 BW).
 * breath adds aspiration gated by the glottal phase. */
void singer(D *y, int n, const D *hz, const D *amp, const D *F, const D *B, int nk, D kstep, D breath, const D *tab, int levels, int size, uint64_t seed, D sr) {
  ftz();
  Rng r = rinit(seed);
  D ph = ru(&r), lf = -1;
  int lev = 0;
  D z1[5] = { 0 }, z2[5] = { 0 }, a[5] = { 0 }, b[5] = { 0 }, g[5] = { 0 };
  D hp = 0, hx = 0, shim = 1, st = 1;
  D fs[5];
  for (int k = 0; k < 5; k++) fs[k] = 1 + 0.045 * rb(&r);
  for (int i = 0; i < n; i++) {
    if ((i & 31) == 0) {
      D kp = i / kstep;
      int k0 = (int)kp;
      D fr = kp - k0;
      if (k0 >= nk - 1) { k0 = nk - 1; fr = 0; }
      int k1 = k0 + 1 < nk ? k0 + 1 : k0;
      for (int k = 0; k < 5; k++) {
        D ff = (F[k0 * 5 + k] * (1 - fr) + F[k1 * 5 + k] * fr) * fs[k];
        D bw = B[k0 * 5 + k] * (1 - fr) + B[k1 * 5 + k] * fr;
        D rr = exp(-PI * bw / sr);
        a[k] = 2 * rr * cos(TAU * ff / sr);
        b[k] = -rr * rr;
        g[k] = 1 - a[k] - b[k];
      }
      st = 1 + 0.10 * rb(&r);
    }
    shim += (st - shim) * 0.0025;
    if (fabs(hz[i] - lf) > 0.02 * lf || lf < 0) { lf = hz[i]; lev = wtlevel(lf, sr, levels, size); }
    D s = wtread(tab, size, lev, ph);
    D nz = rb(&r);
    D nh = nz - hx + 0.86 * hp; hx = nz; hp = nh;
    s = s * shim + breath * nh * (0.45 + 0.55 * (ph < 0.6 ? sin(PI * ph / 0.6) : 0));
    s *= amp[i];
    for (int k = 0; k < 5; k++) {
      D o = g[k] * s + a[k] * z1[k] + b[k] * z2[k];
      z2[k] = z1[k];
      z1[k] = o;
      s = o;
    }
    y[i] += s;
    ph += hz[i] / sr;
    ph -= (int)ph;
  }
}

/* ---------------------------------------------------------------- dynamics */
/* Stereo-linked compressor with an outside key. Attack/release in seconds, thr/knee in dB. Returns gain in g. */
void comp(const D *key, D *g, int n, D thr, D ratio, D att, D rel, D knee, D sr) {
  D e = 0, ka = 1 - exp(-1.0 / (att * sr)), kr = 1 - exp(-1.0 / (rel * sr));
  for (int i = 0; i < n; i++) {
    D x = fabs(key[i]);
    D l = x > 1e-7 ? 20 * log10(x) : -140;
    D o = l - thr, c;
    if (o <= -knee / 2) c = 0;
    else if (o >= knee / 2) c = o * (1 - 1 / ratio);
    else { D t = o + knee / 2; c = (1 - 1 / ratio) * t * t / (2 * knee + 1e-9); }
    e += (c - e) * (c > e ? ka : kr);
    g[i] = pow(10.0, -e / 20);
  }
}
/* Look-ahead peak limiter: pk = per-sample peak (any oversampling), g = gain curve, already time-aligned with pk. */
void limgain(const D *pk, D *g, int n, D ceil_, D look, D rel, D sr) {
  int L = (int)(look * sr) + 1;
  D *t = malloc(sizeof(D) * n);
  for (int i = 0; i < n; i++) t[i] = pk[i] > ceil_ ? ceil_ / pk[i] : 1.0;
  /* sliding minimum over the next L samples */
  int *q = malloc(sizeof(int) * (n + 1)), h = 0, tl = 0;
  D *mn = malloc(sizeof(D) * n);
  for (int i = n - 1; i >= 0; i--) {
    while (tl > h && t[q[tl - 1]] >= t[i]) tl--;
    q[tl++] = i;
    while (q[h] > i + L) h++;
    mn[i] = t[q[h]];
  }
  /* release: exponential recovery; attack: moving average over L (reaches the minimum exactly on time) */
  D e = 1, kr = 1 - exp(-1.0 / (rel * sr));
  for (int i = 0; i < n; i++) {
    if (mn[i] < e) e = mn[i]; else e += (mn[i] - e) * kr;
    t[i] = e;
  }
  /* history before the first sample = the first value, so a one-shot that starts on its transient is held too */
  D first = t[0], sum = first * L;
  for (int i = 0; i < n; i++) {
    sum += t[i] - (i >= L ? t[i - L] : first);
    g[i] = sum / L;
  }
  free(t); free(q); free(mn);
}

/* ---------------------------------------------------------------- space */
/* Sixteen-line feedback network with gentle modulation: smooth, slightly alive tails. t60 low/high with a crossover. */
void fdn(const D *xl, const D *xr, D *yl, D *yr, int n, D size, D t60, D hfratio, D xover, D mod, uint64_t seed, D sr) {
  ftz();
  enum { K = 16 };
  static const D base[K] = { 0.0297, 0.0371, 0.0411, 0.0437, 0.0491, 0.0533, 0.0571, 0.0617, 0.0671, 0.0719, 0.0763, 0.0811, 0.0877, 0.0929, 0.0983, 0.1049 };
  Rng r = rinit(seed);
  int N = 1 << 14, M = N - 1;
  D *buf = calloc((size_t)K * N, sizeof(D));
  D len[K], gl[K], gh[K], lp[K] = { 0 }, ph[K], rate[K];
  D c = 1 - exp(-TAU * xover / sr);
  for (int k = 0; k < K; k++) {
    len[k] = base[k] * size * sr * (1 + 0.02 * rb(&r));
    if (len[k] > N - 64) len[k] = N - 64;
    gl[k] = pow(10.0, -3.0 * len[k] / (t60 * sr));
    gh[k] = pow(10.0, -3.0 * len[k] / (t60 * hfratio * sr));
    ph[k] = ru(&r) * TAU;
    rate[k] = TAU * (0.2 + 0.7 * ru(&r)) / sr;
  }
  int w = 0;
  for (int i = 0; i < n; i++) {
    D v[K], sum = 0;
    for (int k = 0; k < K; k++) {
      D dl = len[k] + mod * sin(ph[k]);
      ph[k] += rate[k];
      D rp = w - dl + 2.0 * N;
      int ip = (int)rp;
      D fr = rp - ip;
      D *b = buf + (size_t)k * N;
      D o = b[ip & M] + (b[(ip + 1) & M] - b[ip & M]) * fr;
      lp[k] += (o - lp[k]) * c;
      v[k] = lp[k] * gl[k] + (o - lp[k]) * gh[k];
      sum += v[k];
    }
    sum *= 2.0 / K;
    D ol = 0, or_ = 0;
    for (int k = 0; k < K; k++) {
      D in = v[(k + 5) & 15] - sum + ((k & 1) ? xr[i] : xl[i]) * ((k & 2) ? 0.5 : -0.5);
      buf[(size_t)k * N + (w & M)] = in;
      if (k & 1) or_ += (k & 4) ? v[k] : -v[k];
      else ol += (k & 4) ? v[k] : -v[k];
    }
    yl[i] = ol * 0.5;
    yr[i] = or_ * 0.5;
    w = (w + 1) & M;
  }
  free(buf);
}
/* Feedback delay, stereo cross-fed, with a low-pass and a high-pass in the loop. times in samples. */
void echo(const D *xl, const D *xr, D *yl, D *yr, int n, int dl, int dr, D fb, D cross, D lpf, D hpf, D sr) {
  ftz();
  D *a = calloc(n + 1, sizeof(D)), *b = calloc(n + 1, sizeof(D));
  D cl = 1 - exp(-TAU * lpf / sr), ch = 1 - exp(-TAU * hpf / sr);
  D l1 = 0, l2 = 0, h1 = 0, h2 = 0;
  for (int i = 0; i < n; i++) {
    D l = i >= dl ? a[i - dl] : 0, r = i >= dr ? b[i - dr] : 0;
    l1 += (l - l1) * cl; h1 += (l1 - h1) * ch; l = l1 - h1;
    l2 += (r - l2) * cl; h2 += (l2 - h2) * ch; r = l2 - h2;
    yl[i] = l;
    yr[i] = r;
    a[i] = xl[i] + fb * (l * (1 - cross) + r * cross);
    b[i] = xr[i] + fb * (r * (1 - cross) + l * cross);
  }
  free(a); free(b);
}
/* Fractional read of x at positions p (samples): tape speed, doppler, chorus. Cubic. */
void warp(const D *x, int nx, const D *p, D *y, int n) {
  for (int i = 0; i < n; i++) {
    D q = p[i];
    int k = (int)floor(q);
    if (k < 1 || k + 2 >= nx) { y[i] = (k >= 0 && k < nx) ? x[k] : 0; continue; }
    D f = q - k, ym = x[k - 1], y0 = x[k], y1 = x[k + 1], y2 = x[k + 2];
    D c1 = 0.5 * (y1 - ym), c2 = ym - 2.5 * y0 + 2 * y1 - 0.5 * y2, c3 = 0.5 * (y2 - ym) + 1.5 * (y0 - y1);
    y[i] = ((c3 * f + c2) * f + c1) * f + y0;
  }
}

/* ---------------------------------------------------------------- the mixing desk (mirrors src/audio/assemble.ts) */
typedef float F;
/* One event into L/R of length n, wrapping round the loop. a, b: clip channels. */
void lay(F *L, F *R, int n, const D *a, const D *b, int size, int pos, D gl, D gr, int len, D semis, int off, int rel) {
  D rate = semis != 0 ? exp2(semis / 12) : 1;
  int m = (int)floor((size - off) / rate) - 2, cut = 0;
  if (len > 0 && len < m) { cut = rel < m - len ? rel : m - len; m = len + cut; }
  int from = m - cut, fin = off > 0 ? (m < 1440 ? m : 1440) : 0, w = pos % n;
  for (int i = 0; i < m; i++) {
    D x, y;
    if (rate == 1) { x = a[off + i]; y = b[off + i]; }
    else {
      D q = off + i * rate;
      int k = (int)q;
      D f = q - k;
      if (k < 1 || k + 2 >= size) { x = k < size ? a[k] : 0; y = k < size ? b[k] : 0; }
      else {
        D w0 = f * (-0.5 + f * (1 - 0.5 * f)), w1 = 1 + f * f * (1.5 * f - 2.5), w2 = f * (0.5 + f * (2 - 1.5 * f)), w3 = f * f * (0.5 * f - 0.5);
        x = a[k - 1] * w0 + a[k] * w1 + a[k + 1] * w2 + a[k + 2] * w3;
        y = b == a ? x : b[k - 1] * w0 + b[k] * w1 + b[k + 1] * w2 + b[k + 2] * w3;
      }
    }
    D e = 1;
    if (cut && i >= from) e = 0.5 + 0.5 * cos(PI * (i - from) / cut);
    if (i < fin) e *= 0.5 - 0.5 * cos(PI * i / fin);
    L[w] += x * gl * e;
    R[w] += y * gr * e;
    if (++w == n) w = 0;
  }
}
/* Filter (lp: Hz per 32-sample block, or NULL), then gain per block, in place. */
void strip(F *L, F *R, int n, const D *lp, const D *g, D sr) {
  ftz();
  D s1 = 0, s2 = 0, r1 = 0, r2 = 0, k = 1 / 0.72;
  int nb = (n + 31) / 32;
  for (int b = 0; b < nb; b++) {
    int i0 = b * 32, i1 = i0 + 32 < n ? i0 + 32 : n;
    D v = g[b], dv = (g[b + 1] - g[b]) / 32;
    if (lp) {
      D w = tan(PI * (lp[b] < sr * 0.49 ? lp[b] : sr * 0.49) / sr), a1 = 1 / (1 + w * (w + k)), a2 = w * a1, a3 = w * a2;
      for (int i = i0; i < i1; i++, v += dv) {
        D v3 = L[i] - s2, v1 = a1 * s1 + a2 * v3, v2 = s2 + a2 * s1 + a3 * v3;
        s1 = 2 * v1 - s1; s2 = 2 * v2 - s2;
        L[i] = v2 * v;
        v3 = R[i] - r2; v1 = a1 * r1 + a2 * v3; v2 = r2 + a2 * r1 + a3 * v3;
        r1 = 2 * v1 - r1; r2 = 2 * v2 - r2;
        R[i] = v2 * v;
      }
    } else for (int i = i0; i < i1; i++, v += dv) { L[i] *= v; R[i] *= v; }
  }
}
/* K-weighted energy per hop (both channels summed), for BS.1770 loudness in one pass. R may be NULL. */
void kenergy(const F *L, const F *R, int n, int hop, D *out, int nout) {
  ftz();
  const D b0 = 1.53512485958697, b1 = -2.69169618940638, b2 = 1.19839281085285, a1 = -1.69065929318241, a2 = 0.73248077421585;
  const D c1 = -1.99004745483398, c2 = 0.99007225036621;
  for (int j = 0; j < nout; j++) out[j] = 0;
  for (int ch = 0; ch < 2; ch++) {
    const F *x = ch ? R : L;
    if (!x) continue;
    D p1 = 0, p2 = 0, q1 = 0, q2 = 0;
    for (int i = 0; i < n; i++) {
      D v = x[i];
      D y = b0 * v + p1; p1 = b1 * v - a1 * y + p2; p2 = b2 * v - a2 * y;
      D z = y + q1; q1 = -2 * y - c1 * z + q2; q2 = y - c2 * z;
      int j = i / hop;
      if (j < nout) out[j] += z * z;
    }
  }
}
/* The shared limiter, 64-sample blocks. chs: nch channel pointers (L, R pairs that sum to the master). Returns deepest gain. */
D limit_together(F **ch, int nch, int n, D ceiling, D *gr) {
  int B = 64, nb = (n + B - 1) / B;
  D *need = malloc(nb * sizeof(D)), *e = malloc(nb * sizeof(D)), *g = malloc(nb * sizeof(D)), worst = 1;
  for (int b = 0; b < nb; b++) {
    D pk = 0;
    int i1 = (b + 1) * B < n ? (b + 1) * B : n;
    for (int i = b * B; i < i1; i++) {
      D l = 0, r = 0;  /* every step of the build has to fit: bed, bed + drive, everything */
      for (int c = 0; c < nch; c += 2) {
        l += ch[c][i]; r += ch[c + 1][i];
        if (fabs(l) > pk) pk = fabs(l);
        if (fabs(r) > pk) pk = fabs(r);
      }
    }
    need[b] = pk > ceiling ? ceiling / pk : 1;
    if (need[b] < worst) worst = need[b];
  }
  D env = 1;
  for (int round = 0; round < 2; round++)
    for (int b = 0; b < nb; b++) {
      D m = 1;
      for (int k = -1; k <= 3; k++) { D v = need[(b + k + nb) % nb]; if (v < m) m = v; }
      env = m < env ? m : env + (m - env) * 0.022;
      e[b] = env;
    }
  for (int b = 0; b < nb; b++) g[b] = (e[b] + e[(b - 1 + nb) % nb] + e[(b - 2 + nb) % nb]) / 3;
  for (int b = 0; b < nb; b++) {
    D a = g[b], z = g[(b + 1) % nb];
    if (gr) gr[b] = a;
    int i0 = b * B + B / 2;
    for (int j = 0; j < B; j++) {
      int i = (i0 + j) % n;
      D v = a + (z - a) * j / B;
      for (int c = 0; c < nch; c++) ch[c][i] *= v;
    }
  }
  free(need); free(e); free(g);
  return worst;
}
