// Small hot loops for the armoury pipeline: UV rasteriser, noise, atlas packer. Compiled on demand by native.py.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// ---- rasteriser. uv in pixels, y up. grow > 0 only fills texels nobody owns yet (barycentrics extrapolate).
void raster(const float *uv, int nt, int S, float grow, int32_t *id, float *b1, float *b2) {
  for (int t = 0; t < nt; t++) {
    const float *p = uv + t * 6;
    float ax = p[0], ay = p[1], bx = p[2], by = p[3], cx = p[4], cy = p[5];
    float d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (fabsf(d) < 1e-9f) continue;
    float s = d > 0 ? 1.f : -1.f, inv = 1.f / d;
    float x0 = fminf(ax, fminf(bx, cx)) - grow, x1 = fmaxf(ax, fmaxf(bx, cx)) + grow;
    float y0 = fminf(ay, fminf(by, cy)) - grow, y1 = fmaxf(ay, fmaxf(by, cy)) + grow;
    int ix0 = (int)floorf(x0 - .5f), ix1 = (int)ceilf(x1), iy0 = (int)floorf(y0 - .5f), iy1 = (int)ceilf(y1);
    if (ix0 < 0) ix0 = 0;
    if (iy0 < 0) iy0 = 0;
    if (ix1 > S - 1) ix1 = S - 1;
    if (iy1 > S - 1) iy1 = S - 1;
    float la = hypotf(cx - bx, cy - by) + 1e-9f, lb = hypotf(ax - cx, ay - cy) + 1e-9f, lc = hypotf(bx - ax, by - ay) + 1e-9f;
    float g = grow > 0 ? -grow : -1e-4f;
    for (int y = iy0; y <= iy1; y++)
      for (int x = ix0; x <= ix1; x++) {
        int k = y * S + x;
        if (id[k] >= 0) continue;
        float px = x + .5f, py = y + .5f;
        float wa = ((bx - px) * (cy - py) - (by - py) * (cx - px)), wb = ((cx - px) * (ay - py) - (cy - py) * (ax - px)), wc = d - wa - wb;
        if (wa * s / la < g || wb * s / lb < g || wc * s / lc < g) continue;
        if (grow > 0) {  // keep away from long needle tips
          float qx = fminf(fmaxf(px, x0 + grow), x1 - grow), qy = fminf(fmaxf(py, y0 + grow), y1 - grow);
          if (hypotf(qx - px, qy - py) > grow) continue;
        }
        id[k] = t; b1[k] = wb * inv; b2[k] = wc * inv;
      }
  }
}

// ---- noise
static inline uint32_t hsh(int32_t x, int32_t y, int32_t z, uint32_t s) {
  uint32_t h = s * 0x9E3779B1u ^ (uint32_t)x * 0x85EBCA77u ^ (uint32_t)y * 0xC2B2AE3Du ^ (uint32_t)z * 0x27D4EB2Fu;
  h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; h ^= h >> 15;
  return h;
}
static inline float grad(uint32_t h, float x, float y, float z) {
  h &= 15; float u = h < 8 ? x : y, v = h < 4 ? y : (h == 12 || h == 14 ? x : z);
  return ((h & 1) ? -u : u) + ((h & 2) ? -v : v);
}
static float gn(float x, float y, float z, uint32_t s) {
  float fx = floorf(x), fy = floorf(y), fz = floorf(z); int X = (int)fx, Y = (int)fy, Z = (int)fz;
  x -= fx; y -= fy; z -= fz;
  float u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10), w = z * z * z * (z * (z * 6 - 15) + 10);
#define G(i, j, k) grad(hsh(X + i, Y + j, Z + k, s), x - i, y - j, z - k)
  float a = G(0,0,0), b = G(1,0,0), c = G(0,1,0), d = G(1,1,0), e = G(0,0,1), f = G(1,0,1), g = G(0,1,1), h = G(1,1,1);
  a += u * (b - a); c += u * (d - c); e += u * (f - e); g += u * (h - g); a += v * (c - a); e += v * (g - e);
  return a + w * (e - a);
}
// mode 0 fbm (about -1..1), 1 ridged 0..1, 2 billow 0..1
void fbm(const float *P, int64_t n, const float *f, int oct, float gain, uint32_t seed, int mode, float *out) {
  for (int64_t i = 0; i < n; i++) {
    float x = P[i * 3] * f[0], y = P[i * 3 + 1] * f[1], z = P[i * 3 + 2] * f[2], a = 1, s = 0, t = 0;
    for (int o = 0; o < oct; o++) {
      float v = gn(x + o * 17.3f, y - o * 9.1f, z + o * 5.7f, seed + o * 101u);
      if (mode == 1) { v = 1 - fabsf(v) * 1.6f; if (v < 0) v = 0; v *= v; } else if (mode == 2) v = fabsf(v) * 1.6f;
      s += a * v; t += a; a *= gain; x *= 2.03f; y *= 2.03f; z *= 2.03f;
    }
    out[i] = mode ? s / t : 1.5f * s / t;
  }
}
void worley(const float *P, int64_t n, const float *f, uint32_t seed, float jit, float *f1, float *f2, float *id) {
  for (int64_t i = 0; i < n; i++) {
    float x = P[i * 3] * f[0], y = P[i * 3 + 1] * f[1], z = P[i * 3 + 2] * f[2];
    int X = (int)floorf(x), Y = (int)floorf(y), Z = (int)floorf(z);
    float a = 1e9f, b = 1e9f; uint32_t best = 0;
    for (int k = -1; k < 2; k++) for (int j = -1; j < 2; j++) for (int q = -1; q < 2; q++) {
      uint32_t h = hsh(X + q, Y + j, Z + k, seed);
      float dx = X + q + .5f + jit * ((h & 1023) / 1023.f - .5f) - x, dy = Y + j + .5f + jit * (((h >> 10) & 1023) / 1023.f - .5f) - y,
            dz = Z + k + .5f + jit * (((h >> 20) & 1023) / 1023.f - .5f) - z;
      float d = dx * dx + dy * dy + dz * dz;
      if (d < a) { b = a; a = d; best = h; } else if (d < b) b = d;
    }
    f1[i] = sqrtf(a); f2[i] = sqrtf(b); if (id) id[i] = (hsh(best, 1, 2, 3) & 0xffff) / 65535.f;
  }
}

// ---- packer. Masks are bit rows (64-bit words) on a G x G grid; islands come sorted. Returns how many fitted.
// m: concatenated byte masks (h*w each, already grown by the margin); dims: w,h per island; out: x,y,rot per island.
int packmasks(const uint8_t *m, const int64_t *off, const int32_t *dims, int n, int G, int rots, int32_t *out) {
  int W = (G + 63) / 64 + 1;
  uint64_t *occ = calloc((size_t)W * G, 8);
  int *low = calloc(G, sizeof(int));  // per row: first word that is not full (cheap skip)
  int done = 0;
  for (int i = 0; i < n; i++) {
    int w0 = dims[i * 2], h0 = dims[i * 2 + 1]; int bx = -1, by = 1 << 30, br = 0; uint64_t *bestrow = 0; int bestw = 0, besth = 0; int bestScore = 1 << 30;
    for (int r = 0; r < rots; r++) {
      int w = r ? h0 : w0, h = r ? w0 : h0;
      if (w > G || h > G) continue;
      int nw = (w + 63) / 64;
      uint64_t *rows = calloc((size_t)nw * h, 8);
      const uint8_t *src = m + off[i];
      for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        uint8_t v = r ? src[x * w0 + (w0 - 1 - y)] : src[y * w0 + x];   // 90 degrees
        if (v) rows[(size_t)y * nw + (x >> 6)] |= 1ull << (x & 63);
      }
      // check order: middle rows collide first
      int found = 0;
      for (int y = 0; y + h <= G && !found; y++) {
        if (y + h >= bestScore) break;
        for (int x = 0; x + w <= G; x++) {
          int sh = x & 63, wd = x >> 6, hit = 0;
          for (int q = 0; q < h && !hit; q++) {
            int yy = (q & 1) ? h - 1 - q / 2 : q / 2;
            const uint64_t *a = rows + (size_t)yy * nw, *o = occ + (size_t)(y + yy) * W + wd;
            for (int k = 0; k < nw; k++) {
              if (o[k] & (a[k] << sh)) { hit = 1; break; }
              if (sh && (o[k + 1] & (a[k] >> (64 - sh)))) { hit = 1; break; }
            }
          }
          if (!hit) { bx = x; by = y; br = r; bestScore = y + h; if (bestrow) free(bestrow); bestrow = rows; bestw = nw; besth = h; found = 1; break; }
        }
      }
      if (!found) free(rows);
    }
    if (bx < 0) break;
    int sh = bx & 63, wd = bx >> 6;
    for (int q = 0; q < besth; q++) {
      uint64_t *a = bestrow + (size_t)q * bestw, *o = occ + (size_t)(by + q) * W + wd;
      for (int k = 0; k < bestw; k++) { o[k] |= a[k] << sh; if (sh) o[k + 1] |= a[k] >> (64 - sh); }
    }
    free(bestrow);
    out[i * 3] = bx; out[i * 3 + 1] = by; out[i * 3 + 2] = br; done++;
  }
  free(occ); free(low);
  return done;
}

// fill bytes: mark texels of triangles grown by g px into a w*h mask (y up), used for packing
void trimask(const float *uv, int nt, int w, int h, float grow, uint8_t *m) {
  for (int t = 0; t < nt; t++) {
    const float *p = uv + t * 6;
    float ax = p[0], ay = p[1], bx = p[2], by = p[3], cx = p[4], cy = p[5];
    float d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (d < 0) { float q = bx; bx = cx; cx = q; q = by; by = cy; cy = q; d = -d; }
    float x0 = fminf(ax, fminf(bx, cx)) - grow, x1 = fmaxf(ax, fmaxf(bx, cx)) + grow, y0 = fminf(ay, fminf(by, cy)) - grow, y1 = fmaxf(ay, fmaxf(by, cy)) + grow;
    float la = hypotf(cx - bx, cy - by) + 1e-9f, lb = hypotf(ax - cx, ay - cy) + 1e-9f, lc = hypotf(bx - ax, by - ay) + 1e-9f;
    for (int y = (int)fmaxf(0, floorf(y0)); y < h && y <= y1; y++) for (int x = (int)fmaxf(0, floorf(x0)); x < w && x <= x1; x++) {
      float px = x + .5f, py = y + .5f;
      float qx = fminf(fmaxf(px, x0 + grow), x1 - grow), qy = fminf(fmaxf(py, y0 + grow), y1 - grow);
      if (hypotf(qx - px, qy - py) > grow + .71f) continue;
      if (d < 1e-7f) { m[y * w + x] = 1; continue; }
      float wa = ((bx - px) * (cy - py) - (by - py) * (cx - px)), wb = ((cx - px) * (ay - py) - (cy - py) * (ax - px)), wc = d - wa - wb, g = -(grow + .71f);
      if (wa / la >= g && wb / lb >= g && wc / lc >= g) m[y * w + x] = 1;
    }
  }
}

// vertex cache friendly triangle order (simple greedy tipsify), idx in place
void tipsify(int32_t *idx, int nt, int nv, int cache) {
  int *live = calloc(nv, sizeof(int)), *st = calloc(nv, sizeof(int)), *o = malloc(sizeof(int) * (nv + 1)), *adj = malloc(sizeof(int) * nt * 3), *dead = malloc(sizeof(int) * nt * 3 + 4);
  uint8_t *done = calloc(nt, 1); int32_t *out = malloc(sizeof(int32_t) * nt * 3);
  for (int i = 0; i < nt * 3; i++) live[idx[i]]++;
  o[0] = 0; for (int i = 0; i < nv; i++) o[i + 1] = o[i] + live[i];
  int *f = malloc(sizeof(int) * nv); memcpy(f, o, sizeof(int) * nv);
  for (int t = 0; t < nt; t++) for (int k = 0; k < 3; k++) adj[f[idx[t * 3 + k]]++] = t;
  int v = 0, s = cache + 1, nd = 0, cur = 1, w = 0;
  while (v >= 0) {
    int cand[256], nc = 0;
    for (int a = o[v]; a < o[v + 1]; a++) { int t = adj[a]; if (done[t]) continue; done[t] = 1;
      for (int k = 0; k < 3; k++) { int u = idx[t * 3 + k]; out[w++] = u; dead[nd++] = u; if (nc < 256) cand[nc++] = u; live[u]--; if (s - st[u] > cache) st[u] = s++; } }
    int best = -1, bp = -1;
    for (int i = 0; i < nc; i++) { int u = cand[i]; if (live[u] > 0) { int p = 0; if (s - st[u] + 2 * live[u] <= cache) p = s - st[u]; if (p > bp) { bp = p; best = u; } } }
    if (best < 0) { while (nd > 0) { int u = dead[--nd]; if (live[u] > 0) { best = u; break; } } while (best < 0 && cur < nv) { if (live[cur] > 0) best = cur; cur++; } if (best < 0 && live[0] > 0) best = 0; }
    v = best;
  }
  memcpy(idx, out, sizeof(int32_t) * nt * 3);
  free(live); free(st); free(o); free(adj); free(dead); free(done); free(out); free(f);
}
