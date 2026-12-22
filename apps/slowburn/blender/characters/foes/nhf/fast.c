/* Native helpers for the foe pipeline: BVH ray queries, ambient occlusion, UV raster, island packing, noise,
 * mesh simplification and a quick game-like preview renderer. Built on demand by fast.py. */
#include <float.h>
#include <math.h>
#include <omp.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define NT 2
typedef struct { float x, y, z; } v3;
static inline v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline v3 had(v3 a, v3 b) { return V(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline v3 cross(v3 a, v3 b) { return V(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline v3 norm(v3 a) { float l = sqrtf(dot(a, a)); return l > 1e-20f ? mul(a, 1 / l) : V(0, 1, 0); }
static inline v3 ld(const float *p) { return V(p[0], p[1], p[2]); }
static inline uint32_t hsh(uint32_t x) { x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16; return x; }
static inline float rnd(uint32_t *s) { *s = hsh(*s + 0x9e3779b9U); return (*s >> 8) * (1.f / 16777216.f); }

/* ---------------------------------------------------------------- BVH */
typedef struct { float lo[3]; int a; float hi[3]; int n; } Node;
typedef struct { Node *nodes; int nn, nt; int *id; float *tv; } BVH;

static void bnode(BVH *b, int ni, int s, int n, const float *tb, const float *tc) {
  Node *N = &b->nodes[ni];
  float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f}, cl[3] = {1e30f, 1e30f, 1e30f}, ch[3] = {-1e30f, -1e30f, -1e30f};
  for (int i = s; i < s + n; i++) {
    const float *B = tb + 6 * b->id[i], *C = tc + 3 * b->id[i];
    for (int k = 0; k < 3; k++) { lo[k] = MIN(lo[k], B[k]); hi[k] = MAX(hi[k], B[k + 3]); cl[k] = MIN(cl[k], C[k]); ch[k] = MAX(ch[k], C[k]); }
  }
  memcpy(N->lo, lo, 12); memcpy(N->hi, hi, 12);
  if (n <= 3) { N->a = s; N->n = n; return; }
  int ba = -1, bs = 0; float bc = 1e30f;
  enum { NB = 12 };
  for (int k = 0; k < 3; k++) {
    float ext = ch[k] - cl[k]; if (ext < 1e-9f) continue;
    int cnt[NB] = {0}; float bl[NB][3], bh[NB][3];
    for (int i = 0; i < NB; i++) for (int j = 0; j < 3; j++) { bl[i][j] = 1e30f; bh[i][j] = -1e30f; }
    for (int i = s; i < s + n; i++) {
      int t = b->id[i]; int q = MIN(NB - 1, (int)((tc[3 * t + k] - cl[k]) / ext * NB)); cnt[q]++;
      for (int j = 0; j < 3; j++) { bl[q][j] = MIN(bl[q][j], tb[6 * t + j]); bh[q][j] = MAX(bh[q][j], tb[6 * t + 3 + j]); }
    }
    float ra[NB]; int rc[NB]; float l[3] = {1e30f, 1e30f, 1e30f}, h[3] = {-1e30f, -1e30f, -1e30f}; int c = 0;
    for (int i = NB - 1; i > 0; i--) {
      for (int j = 0; j < 3; j++) { l[j] = MIN(l[j], bl[i][j]); h[j] = MAX(h[j], bh[i][j]); }
      c += cnt[i]; float dx = h[0] - l[0], dy = h[1] - l[1], dz = h[2] - l[2]; ra[i] = c ? dx * dy + dy * dz + dz * dx : 0; rc[i] = c;
    }
    for (int j = 0; j < 3; j++) { l[j] = 1e30f; h[j] = -1e30f; } c = 0;
    for (int i = 0; i < NB - 1; i++) {
      for (int j = 0; j < 3; j++) { l[j] = MIN(l[j], bl[i][j]); h[j] = MAX(h[j], bh[i][j]); }
      c += cnt[i]; if (!c || !rc[i + 1]) continue;
      float dx = h[0] - l[0], dy = h[1] - l[1], dz = h[2] - l[2]; float cost = (dx * dy + dy * dz + dz * dx) * c + ra[i + 1] * rc[i + 1];
      if (cost < bc) { bc = cost; ba = k; bs = i; }
    }
  }
  int m;
  if (ba < 0) m = n / 2;
  else {
    float ext = ch[ba] - cl[ba]; int i = s, j = s + n - 1;
    while (i <= j) {
      int q = MIN(NB - 1, (int)((tc[3 * b->id[i] + ba] - cl[ba]) / ext * NB));
      if (q <= bs) i++; else { int t = b->id[i]; b->id[i] = b->id[j]; b->id[j] = t; j--; }
    }
    m = i - s; if (m == 0 || m == n) m = n / 2;
  }
  int c = b->nn; b->nn += 2; N->a = c; N->n = 0;
  bnode(b, c, s, m, tb, tc); bnode(b, c + 1, s + m, n - m, tb, tc);
}
void *bvh_build(const float *v, const int *f, int nf) {
  BVH *b = calloc(1, sizeof(BVH)); b->nt = nf; b->nodes = malloc(sizeof(Node) * (2 * nf + 4)); b->id = malloc(4 * (nf + 1)); b->tv = malloc(36 * (nf + 1));
  float *tb = malloc(24 * (nf + 1)), *tc = malloc(12 * (nf + 1));
  for (int i = 0; i < nf; i++) {
    b->id[i] = i;
    for (int k = 0; k < 3; k++) {
      float a = v[3 * f[3 * i] + k], q = v[3 * f[3 * i + 1] + k], c = v[3 * f[3 * i + 2] + k];
      tb[6 * i + k] = MIN(a, MIN(q, c)); tb[6 * i + 3 + k] = MAX(a, MAX(q, c)); tc[3 * i + k] = (a + q + c) / 3;
    }
  }
  b->nn = 1; if (nf > 0) bnode(b, 0, 0, nf, tb, tc); else { memset(b->nodes, 0, sizeof(Node)); }
  for (int i = 0; i < nf; i++) {
    int t = b->id[i]; const float *a = v + 3 * f[3 * t], *q = v + 3 * f[3 * t + 1], *c = v + 3 * f[3 * t + 2];
    for (int k = 0; k < 3; k++) { b->tv[9 * i + k] = a[k]; b->tv[9 * i + 3 + k] = q[k] - a[k]; b->tv[9 * i + 6 + k] = c[k] - a[k]; }
  }
  free(tb); free(tc); return b;
}
void bvh_free(void *p) { BVH *b = p; free(b->nodes); free(b->id); free(b->tv); free(b); }
static inline float slab(const Node *n, const float *o, const float *inv, float tm) {
  float t0 = 0, t1 = tm;
  for (int k = 0; k < 3; k++) {
    float a = (n->lo[k] - o[k]) * inv[k], b = (n->hi[k] - o[k]) * inv[k];
    float l = MIN(a, b), h = MAX(a, b); t0 = MAX(t0, l); t1 = MIN(t1, h);
  }
  return t0 <= t1 * 1.00001f ? t0 : 1e30f;
}
/* returns slot (order index) or -1 */
static int trace(const BVH *b, v3 O, v3 D, float tmin, float tmax, int any, float *to, float *uo, float *vo) {
  float o[3] = {O.x, O.y, O.z}, d[3] = {D.x, D.y, D.z}, inv[3];
  for (int k = 0; k < 3; k++) inv[k] = 1.f / (fabsf(d[k]) > 1e-12f ? d[k] : 1e-12f);
  int st[96], sp = 0, best = -1; float tb = tmax; st[sp++] = 0;
  if (!b->nt || slab(&b->nodes[0], o, inv, tb) > 1e29f) return -1;
  while (sp) {
    const Node *n = &b->nodes[st[--sp]];
    if (n->n) {
      for (int i = n->a; i < n->a + n->n; i++) {
        const float *t = b->tv + 9 * i; v3 e1 = ld(t + 3), e2 = ld(t + 6), p = cross(D, e2); float det = dot(e1, p);
        if (fabsf(det) < 1e-16f) continue; float id = 1 / det; v3 s = sub(O, ld(t)); float u = dot(s, p) * id; if (u < -1e-6f || u > 1.000001f) continue;
        v3 q = cross(s, e1); float v = dot(D, q) * id; if (v < -1e-6f || u + v > 1.000001f) continue; float tt = dot(e2, q) * id;
        if (tt > tmin && tt < tb) { tb = tt; best = i; if (uo) { *uo = u; *vo = v; } if (any) return i; }
      }
    } else {
      float a = slab(&b->nodes[n->a], o, inv, tb), c = slab(&b->nodes[n->a + 1], o, inv, tb);
      if (a < c) { if (c < 1e29f) st[sp++] = n->a + 1; if (a < 1e29f) st[sp++] = n->a; }
      else { if (a < 1e29f) st[sp++] = n->a; if (c < 1e29f) st[sp++] = n->a + 1; }
    }
  }
  if (to) *to = tb; return best;
}
void bvh_closest(void *bp, const float *o, const float *d, int n, float tmin, float tmax, int *tri, float *t, float *uv) {
  BVH *b = bp;
#pragma omp parallel for num_threads(NT) schedule(dynamic, 512)
  for (int i = 0; i < n; i++) {
    float tt = tmax, u = 0, v = 0; int h = trace(b, ld(o + 3 * i), ld(d + 3 * i), tmin, tmax, 0, &tt, &u, &v);
    tri[i] = h < 0 ? -1 : b->id[h]; t[i] = h < 0 ? 1e30f : tt; uv[2 * i] = u; uv[2 * i + 1] = v;
  }
}
/* farthest hit along each ray (outermost skin when casting from inside) */
void bvh_farthest(void *bp, const float *o, const float *d, int n, float tmax, int *tri, float *t) {
  BVH *b = bp;
#pragma omp parallel for num_threads(NT) schedule(dynamic, 512)
  for (int i = 0; i < n; i++) {
    float t0 = 0; int last = -1; float lt = 1e30f;
    for (int k = 0; k < 64; k++) { float tt = 0; int h = trace(b, ld(o + 3 * i), ld(d + 3 * i), t0, tmax, 0, &tt, 0, 0); if (h < 0) break; last = b->id[h]; lt = tt; t0 = tt + 1e-5f; }
    tri[i] = last; t[i] = lt;
  }
}
static float cptri(v3 p, v3 a, v3 ab, v3 ac, float *bu, float *bv) {
  v3 ap = sub(p, a); float d1 = dot(ab, ap), d2 = dot(ac, ap); v3 q; float u = 0, v = 0;
  if (d1 <= 0 && d2 <= 0) goto done;
  { v3 bp = sub(ap, ab); float d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) { u = 1; goto done; }
    float vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { u = d1 / (d1 - d3); goto done; }
    v3 cp = sub(ap, ac); float d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) { v = 1; goto done; }
    float vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { v = d2 / (d2 - d6); goto done; }
    float va = d3 * d6 - d5 * d4; if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) { v = (d4 - d3) / ((d4 - d3) + (d5 - d6)); u = 1 - v; goto done; }
    float dn = 1 / (va + vb + vc); u = vb * dn; v = vc * dn; }
done:
  q = sub(ap, add(mul(ab, u), mul(ac, v))); *bu = u; *bv = v; return dot(q, q);
}
static float boxd(const Node *n, const float *p) { float s = 0; for (int k = 0; k < 3; k++) { float d = MAX(MAX(n->lo[k] - p[k], 0), p[k] - n->hi[k]); s += d * d; } return s; }
void bvh_nearest(void *bp, const float *p, int n, int *tri, float *uv, float *dist) {
  BVH *b = bp;
#pragma omp parallel for num_threads(NT) schedule(dynamic, 256)
  for (int i = 0; i < n; i++) {
    int st[96], sp = 0; float best = 1e30f; const float *q = p + 3 * i; st[sp++] = 0; tri[i] = -1;
    while (sp) {
      const Node *N = &b->nodes[st[--sp]]; if (boxd(N, q) >= best) continue;
      if (N->n) for (int k = N->a; k < N->a + N->n; k++) { const float *t = b->tv + 9 * k; float u, v, d = cptri(ld(q), ld(t), ld(t + 3), ld(t + 6), &u, &v); if (d < best) { best = d; tri[i] = b->id[k]; uv[2 * i] = u; uv[2 * i + 1] = v; } }
      else { float a = boxd(&b->nodes[N->a], q), c = boxd(&b->nodes[N->a + 1], q); if (a < c) { st[sp++] = N->a + 1; st[sp++] = N->a; } else { st[sp++] = N->a; st[sp++] = N->a + 1; } }
    }
    dist[i] = sqrtf(best);
  }
}
static void basis(v3 n, v3 *t, v3 *b) { float s = n.z >= 0 ? 1.f : -1.f, a = -1 / (s + n.z), c = n.x * n.y * a; *t = V(1 + s * n.x * n.x * a, s * c, -s * n.x); *b = V(c, s + n.y * n.y * a, -n.y); }
void bvh_ao(void *bp, const float *P, const float *N, int n, int rays, float maxd, float bias, float power, float *out) {
  BVH *b = bp;
#pragma omp parallel for num_threads(NT) schedule(dynamic, 256)
  for (int i = 0; i < n; i++) {
    uint32_t s = hsh(i * 2654435761U + 17); float r1 = rnd(&s), r2 = rnd(&s); v3 nn = norm(ld(N + 3 * i)), t, bt; basis(nn, &t, &bt); v3 o = add(ld(P + 3 * i), mul(nn, bias)); float occ = 0;
    for (int k = 0; k < rays; k++) {
      float u = fmodf(r1 + (k + .5f) / rays, 1.f), v = fmodf(r2 + k * .6180339887f, 1.f), r = sqrtf(u), ph = 6.2831853f * v, z = sqrtf(MAX(0, 1 - u));
      v3 d = add(add(mul(t, r * cosf(ph)), mul(bt, r * sinf(ph))), mul(nn, z)); float tt;
      if (trace(b, o, d, 1e-5f, maxd, 0, &tt, 0, 0) >= 0) occ += powf(1 - tt / maxd, power);
    }
    out[i] = 1 - occ / rays;
  }
}

/* ---------------------------------------------------------------- UV raster: tri id and barycentrics per texel */
void uvraster(const float *uv, const int *f, int nf, int W, int H, int *id, float *bc) {
  for (int i = 0; i < W * H; i++) id[i] = -1;
  for (int t = 0; t < nf; t++) {
    const float *a = uv + 2 * f[3 * t], *b = uv + 2 * f[3 * t + 1], *c = uv + 2 * f[3 * t + 2];
    float ax = a[0] * W - .5f, ay = a[1] * H - .5f, bx = b[0] * W - .5f, by = b[1] * H - .5f, cx = c[0] * W - .5f, cy = c[1] * H - .5f;
    float den = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay); if (fabsf(den) < 1e-12f) continue; den = 1 / den;
    int x0 = MAX(0, (int)floorf(MIN(ax, MIN(bx, cx)))), x1 = MIN(W - 1, (int)ceilf(MAX(ax, MAX(bx, cx)))), y0 = MAX(0, (int)floorf(MIN(ay, MIN(by, cy)))), y1 = MIN(H - 1, (int)ceilf(MAX(ay, MAX(by, cy))));
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
      float u = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) * den, v = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) * den;
      if (u >= -1e-4f && v >= -1e-4f && u + v <= 1.0001f) { int i = y * W + x; id[i] = t; bc[2 * i] = u; bc[2 * i + 1] = v; }
    }
  }
}
/* grow filled texels outwards by nearest neighbour: idx[i] = source texel */
void dilate(const unsigned char *mask, int W, int H, int iters, int *idx) {
  int n = W * H; for (int i = 0; i < n; i++) idx[i] = mask[i] ? i : -1; int *b = malloc(4 * n);
  static const int dx[8] = {1, -1, 0, 0, 1, 1, -1, -1}, dy[8] = {0, 0, 1, -1, 1, -1, 1, -1};
  for (int k = 0; k < iters; k++) {
    memcpy(b, idx, 4 * n); int ch = 0;
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int i = y * W + x; if (idx[i] >= 0) continue; for (int q = 0; q < 8; q++) { int X = x + dx[q], Y = y + dy[q]; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; if (idx[Y * W + X] >= 0) { b[i] = idx[Y * W + X]; ch = 1; break; } } }
    memcpy(idx, b, 4 * n); if (!ch) break;
  }
  free(b);
}

/* ---------------------------------------------------------------- island packing on a bitmap (first fit, lowest then leftmost) */
int pack(int W, int H, int n, const int *w, const int *h, const unsigned char *const *bm, const int *grp, int *ox, int *oy) {
  /* islands come as groups of alternatives (rotations) with the same grp; one of each group is placed. ox=-1: not chosen */
  int ws = (W + 63) / 64 + 1; uint64_t *occ = calloc(ws * H, 8); int ok = 1;
  for (int i = 0; i < n;) {
    int j = i; while (j < n && grp[j] == grp[i]) j++;
    int bi = -1, bx = 0, by = 0; long bestc = 1L << 60;
    for (int r = i; r < j; r++) {
      ox[r] = oy[r] = -1; int rw = w[r], rh = h[r]; if (rw > W || rh > H) continue; int mw = (rw + 63) / 64; uint64_t *m = calloc(mw * rh, 8);
      for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) if (bm[r][y * rw + x]) m[y * mw + x / 64] |= 1ULL << (x & 63);
      int done = 0;
      for (int y = 0; y + rh <= H && !done; y++) {
        long c = (long)(y + rh) * 4096; if (c >= bestc) break;
        for (int x = 0; x + rw <= W; x++) {
          int sh = x & 63, o = x / 64, hit = 0;
          for (int q = 0; q < rh && !hit; q++) { const uint64_t *R = occ + (y + q) * ws + o, *M = m + q * mw; for (int k = 0; k < mw; k++) { uint64_t v = (R[k] >> sh) | (sh ? R[k + 1] << (64 - sh) : 0); if (v & M[k]) { hit = 1; break; } } }
          if (!hit) { c += x; if (c < bestc) { bestc = c; bi = r; bx = x; by = y; } done = 1; break; }
        }
      }
      free(m);
    }
    if (bi < 0) { ok = 0; break; }
    ox[bi] = bx; oy[bi] = by; int rw = w[bi], rh = h[bi];
    for (int y = 0; y < rh; y++) for (int x = 0; x < rw; x++) if (bm[bi][y * rw + x]) { int X = bx + x; occ[(by + y) * ws + X / 64] |= 1ULL << (X & 63); }
    i = j;
  }
  free(occ); return ok;
}

/* ---------------------------------------------------------------- noise */
static inline float grad(uint32_t h, float x, float y, float z) { h &= 15; float u = h < 8 ? x : y, v = h < 4 ? y : (h == 12 || h == 14 ? x : z); return ((h & 1) ? -u : u) + ((h & 2) ? -v : v); }
static inline uint32_t h3(int x, int y, int z, uint32_t s) { return hsh((uint32_t)x * 73856093U ^ (uint32_t)y * 19349663U ^ (uint32_t)z * 83492791U ^ s * 2654435761U); }
static float perlin(float x, float y, float z, uint32_t s) {
  float fx = floorf(x), fy = floorf(y), fz = floorf(z); int X = (int)fx, Y = (int)fy, Z = (int)fz; x -= fx; y -= fy; z -= fz;
  float u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10), w = z * z * z * (z * (z * 6 - 15) + 10); float r[2];
  for (int k = 0; k < 2; k++) {
    float a = grad(h3(X, Y, Z + k, s), x, y, z - k), b = grad(h3(X + 1, Y, Z + k, s), x - 1, y, z - k), c = grad(h3(X, Y + 1, Z + k, s), x, y - 1, z - k), d = grad(h3(X + 1, Y + 1, Z + k, s), x - 1, y - 1, z - k);
    float p = a + u * (b - a), q = c + u * (d - c); r[k] = p + v * (q - p);
  }
  return r[0] + w * (r[1] - r[0]);
}
#define BL 64
static void perlin_block(const float *restrict x, const float *restrict y, const float *restrict z, uint32_t s, float *restrict out) {
  uint32_t ss = s * 2654435761U;
#pragma omp simd
  for (int i = 0; i < BL; i++) {
    float fx = floorf(x[i]), fy = floorf(y[i]), fz = floorf(z[i]), a = x[i] - fx, b = y[i] - fy, c = z[i] - fz;
    uint32_t X = (uint32_t)(int)fx * 73856093U, Y = (uint32_t)(int)fy * 19349663U, Z = (uint32_t)(int)fz * 83492791U;
    float u = a * a * a * (a * (a * 6 - 15) + 10), v = b * b * b * (b * (b * 6 - 15) + 10), w = c * c * c * (c * (c * 6 - 15) + 10);
#define HH(q) (q ^= q >> 16, q *= 0x7feb352dU, q ^= q >> 15, q *= 0x846ca68bU, q ^= q >> 16)
#define GR(R, dx, dy, dz) { uint32_t h = (X + dx * 73856093U) ^ (Y + dy * 19349663U) ^ (Z + dz * 83492791U) ^ ss; HH(h); float px = a - dx, py = b - dy, pz = c - dz; \
      /* gradient from the hash bits: components in -1..1, no table */ float g1 = (float)(int)(h & 1023) * (2.f / 1023) - 1, g2 = (float)(int)((h >> 10) & 1023) * (2.f / 1023) - 1, g3 = (float)(int)((h >> 20) & 1023) * (2.f / 1023) - 1; R = g1 * px + g2 * py + g3 * pz; }
    float n000, n100, n010, n110, n001, n101, n011, n111;
    GR(n000, 0, 0, 0) GR(n100, 1, 0, 0) GR(n010, 0, 1, 0) GR(n110, 1, 1, 0) GR(n001, 0, 0, 1) GR(n101, 1, 0, 1) GR(n011, 0, 1, 1) GR(n111, 1, 1, 1)
    float p0 = n000 + u * (n100 - n000), p1 = n010 + u * (n110 - n010), p2 = n001 + u * (n101 - n001), p3 = n011 + u * (n111 - n011), q0 = p0 + v * (p1 - p0), q1 = p2 + v * (p3 - p2);
    out[i] = (q0 + w * (q1 - q0)) * 1.45f;
  }
}
/* mode 0 fbm, 1 ridged (0..1), 2 billow (0..1) */
void noise3(const float *p, int n, const float *fr, int oct, float lac, float gain, int seed, int mode, float *out) {
  int nb = (n + BL - 1) / BL;
#pragma omp parallel for num_threads(NT) schedule(static) if (n > 60000)
  for (int b = 0; b < nb; b++) {
    float x[BL], y[BL], z[BL], v[BL], s[BL]; int m = MIN(BL, n - b * BL); const float *q = p + 3 * b * BL;
    for (int i = 0; i < BL; i++) { int j = i < m ? i : 0; x[i] = q[3 * j] * fr[0]; y[i] = q[3 * j + 1] * fr[1]; z[i] = q[3 * j + 2] * fr[2]; s[i] = 0; }
    float a = 1, t = 0;
    for (int o = 0; o < oct; o++) {
      perlin_block(x, y, z, seed + 31 * o, v);
      if (mode == 1) { for (int i = 0; i < BL; i++) { float r = 1 - fabsf(v[i]) * 1.6f; r = r < 0 ? 0 : r * r; s[i] += a * r; } }
      else if (mode == 2) { for (int i = 0; i < BL; i++) s[i] += a * fabsf(v[i]) * 1.6f; }
      else for (int i = 0; i < BL; i++) s[i] += a * v[i];
      t += a; a *= gain; for (int i = 0; i < BL; i++) { x[i] = x[i] * lac + 17.3f; y[i] = y[i] * lac + 5.1f; z[i] = z[i] * lac + 9.7f; }
    }
    float k = 1 / t * (mode ? 1.f : 1.55f); for (int i = 0; i < m; i++) out[b * BL + i] = s[i] * k;
  }
}
void worley3(const float *p, int n, const float *fr, int seed, float *f1, float *f2, float *cell) {
#pragma omp parallel for num_threads(NT) schedule(static)
  for (int i = 0; i < n; i++) {
    float x = p[3 * i] * fr[0], y = p[3 * i + 1] * fr[1], z = p[3 * i + 2] * fr[2]; int X = (int)floorf(x), Y = (int)floorf(y), Z = (int)floorf(z); float a = 1e9f, b = 1e9f; uint32_t c = 0;
    for (int k = -1; k < 2; k++) for (int j = -1; j < 2; j++) for (int q = -1; q < 2; q++) {
      uint32_t h = h3(X + q, Y + j, Z + k, seed); float dx = X + q + (h & 1023) / 1023.f - x, dy = Y + j + ((h >> 10) & 1023) / 1023.f - y, dz = Z + k + ((h >> 20) & 1023) / 1023.f - z, d = dx * dx + dy * dy + dz * dz;
      if (d < a) { b = a; a = d; c = h; } else if (d < b) b = d;
    }
    f1[i] = sqrtf(a); f2[i] = sqrtf(b); cell[i] = (hsh(c) >> 8) / 16777216.f;
  }
}

/* ---------------------------------------------------------------- quadric simplification */
typedef struct { double c; int a, b, va, vb; } HE;
typedef struct { int *d; int n, cap; } IV;
static void ivp(IV *v, int x) { if (v->n == v->cap) { v->cap = v->cap ? v->cap * 2 : 8; v->d = realloc(v->d, 4 * v->cap); } v->d[v->n++] = x; }
static void hpush(HE **h, int *n, int *cap, HE e) { if (*n == *cap) { *cap = *cap ? *cap * 2 : 1024; *h = realloc(*h, sizeof(HE) * *cap); } int i = (*n)++; HE *H = *h; while (i > 0) { int p = (i - 1) / 2; if (H[p].c <= e.c) break; H[i] = H[p]; i = p; } H[i] = e; }
static HE hpop(HE *H, int *n) { HE r = H[0], e = H[--(*n)]; int i = 0; for (;;) { int c = 2 * i + 1; if (c >= *n) break; if (c + 1 < *n && H[c + 1].c < H[c].c) c++; if (H[c].c >= e.c) break; H[i] = H[c]; i = c; } H[i] = e; return r; }
static void qadd(double *q, const double *p, double w) { double a = p[0], b = p[1], c = p[2], d = p[3]; double r[10] = {a * a, a * b, a * c, a * d, b * b, b * c, b * d, c * c, c * d, d * d}; for (int i = 0; i < 10; i++) q[i] += w * r[i]; }
static double qev(const double *q, const double *v) { double x = v[0], y = v[1], z = v[2]; return q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9]; }
static double ecost(const double *V_, const double *Q, int a, int b, const unsigned char *lk, double *best) {
  double q[10]; for (int i = 0; i < 10; i++) q[i] = Q[10 * a + i] + Q[10 * b + i];
  const double *A = V_ + 3 * a, *B = V_ + 3 * b; double L = 0; for (int k = 0; k < 3; k++) L += (A[k] - B[k]) * (A[k] - B[k]);
  double cand[4][3]; int n = 0;
  if (lk[a] && lk[b]) return 1e30;
  if (lk[a]) memcpy(cand[n++], A, 24); else if (lk[b]) memcpy(cand[n++], B, 24);
  else {
    double a11 = q[0], a12 = q[1], a13 = q[2], a22 = q[4], a23 = q[5], a33 = q[7], b1 = -q[3], b2 = -q[6], b3 = -q[8];
    double det = a11 * (a22 * a33 - a23 * a23) - a12 * (a12 * a33 - a23 * a13) + a13 * (a12 * a23 - a22 * a13), tr = a11 + a22 + a33;
    if (fabs(det) > 1e-4 * tr * tr * tr) {
      double x = (b1 * (a22 * a33 - a23 * a23) - a12 * (b2 * a33 - a23 * b3) + a13 * (b2 * a23 - a22 * b3)) / det, y = (a11 * (b2 * a33 - a23 * b3) - b1 * (a12 * a33 - a23 * a13) + a13 * (a12 * b3 - b2 * a13)) / det, z = (a11 * (a22 * b3 - b2 * a23) - a12 * (a12 * b3 - b2 * a13) + b1 * (a12 * a23 - a22 * a13)) / det;
      double m[3] = {(A[0] + B[0]) / 2, (A[1] + B[1]) / 2, (A[2] + B[2]) / 2}; double e = (x - m[0]) * (x - m[0]) + (y - m[1]) * (y - m[1]) + (z - m[2]) * (z - m[2]);
      if (e < .22 * L) { cand[n][0] = x; cand[n][1] = y; cand[n++][2] = z; }
    }
    memcpy(cand[n++], A, 24); memcpy(cand[n++], B, 24); for (int k = 0; k < 3; k++) cand[n][k] = (A[k] + B[k]) / 2; n++;
  }
  double bc = 1e300; for (int i = 0; i < n; i++) { double c = qev(q, cand[i]); if (c < bc) { bc = c; memcpy(best, cand[i], 24); } }
  return MAX(bc, 0) + 1e-9 * L + 1e-3 * L * L;
}
int simplify(double *P, int nv, int *F, int nf, int target, const float *vw, const unsigned char *lock, double bw, int *onv) {
  double *Q = calloc(10 * nv, 8); IV *vf = calloc(nv, sizeof(IV)); int *ver = calloc(nv, 4); unsigned char *fd = calloc(nf, 1), *vd = calloc(nv, 1); HE *H = 0; int hn = 0, hc = 0;
  for (int i = 0; i < nf; i++) {
    double *a = P + 3 * F[3 * i], *b = P + 3 * F[3 * i + 1], *c = P + 3 * F[3 * i + 2]; double u[3], v[3], n[3]; for (int k = 0; k < 3; k++) { u[k] = b[k] - a[k]; v[k] = c[k] - a[k]; }
    n[0] = u[1] * v[2] - u[2] * v[1]; n[1] = u[2] * v[0] - u[0] * v[2]; n[2] = u[0] * v[1] - u[1] * v[0]; double l = sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]); if (l < 1e-18) l = 1e-18;
    double p[4] = {n[0] / l, n[1] / l, n[2] / l, 0}; p[3] = -(p[0] * a[0] + p[1] * a[1] + p[2] * a[2]); for (int k = 0; k < 3; k++) { int q = F[3 * i + k]; qadd(Q + 10 * q, p, l * (vw ? vw[q] : 1)); ivp(&vf[q], i); }
  }
  /* boundary edges: keep them in place */
  for (int i = 0; i < nf; i++) for (int k = 0; k < 3; k++) {
    int a = F[3 * i + k], b = F[3 * i + (k + 1) % 3], c = 0; for (int q = 0; q < vf[a].n; q++) { int *g = F + 3 * vf[a].d[q]; if (g[0] == b || g[1] == b || g[2] == b) c++; }
    if (c == 1) {
      double *A = P + 3 * a, *B = P + 3 * b, *C = P + 3 * F[3 * i + (k + 2) % 3], e[3], w[3], n[3], m[3]; for (int q = 0; q < 3; q++) { e[q] = B[q] - A[q]; w[q] = C[q] - A[q]; }
      n[0] = e[1] * w[2] - e[2] * w[1]; n[1] = e[2] * w[0] - e[0] * w[2]; n[2] = e[0] * w[1] - e[1] * w[0]; m[0] = e[1] * n[2] - e[2] * n[1]; m[1] = e[2] * n[0] - e[0] * n[2]; m[2] = e[0] * n[1] - e[1] * n[0];
      double l = sqrt(m[0] * m[0] + m[1] * m[1] + m[2] * m[2]); if (l < 1e-18) continue; double p[4] = {m[0] / l, m[1] / l, m[2] / l, 0}; p[3] = -(p[0] * A[0] + p[1] * A[1] + p[2] * A[2]); double L = e[0] * e[0] + e[1] * e[1] + e[2] * e[2];
      qadd(Q + 10 * a, p, L * bw); qadd(Q + 10 * b, p, L * bw);
    }
  }
  double bp[3];
  for (int i = 0; i < nf; i++) for (int k = 0; k < 3; k++) { int a = F[3 * i + k], b = F[3 * i + (k + 1) % 3]; if (a < b) { HE e = {ecost(P, Q, a, b, lock, bp), a, b, 0, 0}; hpush(&H, &hn, &hc, e); } else { int c = 0; for (int q = 0; q < vf[a].n; q++) { int *g = F + 3 * vf[a].d[q]; if ((g[0] == b && g[1] == a) || (g[1] == b && g[2] == a) || (g[2] == b && g[0] == a)) c++; } if (!c) { HE e = {ecost(P, Q, b, a, lock, bp), b, a, 0, 0}; hpush(&H, &hn, &hc, e); } } }
  int live = nf;
  while (live > target && hn > 0) {
    HE e = hpop(H, &hn); int a = e.a, b = e.b; if (vd[a] || vd[b] || ver[a] != e.va || ver[b] != e.vb || e.c > 1e29) continue; double np[3]; ecost(P, Q, a, b, lock, np);
    /* link condition and flip test */
    int bad = 0, shared = 0;
    for (int s = 0; s < 2 && !bad; s++) { int v = s ? b : a, o = s ? a : b; for (int q = 0; q < vf[v].n && !bad; q++) {
      int fi = vf[v].d[q]; if (fd[fi]) continue; int *g = F + 3 * fi; if (g[0] == o || g[1] == o || g[2] == o) { shared += !s; continue; }
      int k = g[0] == v ? 0 : g[1] == v ? 1 : 2; double *p1 = P + 3 * g[(k + 1) % 3], *p2 = P + 3 * g[(k + 2) % 3], *p0 = P + 3 * v; double n0[3], n1[3];
      for (int w = 0; w < 2; w++) { double *o0 = w ? np : p0, *n = w ? n1 : n0, u[3], x[3]; for (int z = 0; z < 3; z++) { u[z] = p1[z] - o0[z]; x[z] = p2[z] - o0[z]; } n[0] = u[1] * x[2] - u[2] * x[1]; n[1] = u[2] * x[0] - u[0] * x[2]; n[2] = u[0] * x[1] - u[1] * x[0]; }
      double l0 = sqrt(n0[0] * n0[0] + n0[1] * n0[1] + n0[2] * n0[2]), l1 = sqrt(n1[0] * n1[0] + n1[1] * n1[1] + n1[2] * n1[2]), d = n0[0] * n1[0] + n0[1] * n1[1] + n0[2] * n1[2]; if (d < .3 * l0 * l1 || l1 < 1e-12) bad = 1;
      double L = 0; for (int z = 0; z < 3; z++) { double q1 = p1[z] - np[z], q2 = p2[z] - np[z], q3 = p1[z] - p2[z]; L = MAX(L, 0) + q1 * q1 + q2 * q2 + q3 * q3; } if (l1 < .012 * L) bad = 1;
    } }
    if (!bad) { int common = 0; for (int q = 0; q < vf[a].n; q++) { int fi = vf[a].d[q]; if (fd[fi]) continue; for (int k = 0; k < 3; k++) { int w = F[3 * fi + k]; if (w == a || w == b) continue; int f2 = 0; for (int r = 0; r < vf[b].n && !f2; r++) { int fj = vf[b].d[r]; if (fd[fj]) continue; int *g = F + 3 * fj; if (g[0] == w || g[1] == w || g[2] == w) f2 = 1; } common += f2; } } if (common > 2 * shared + (shared == 1 ? 0 : 0)) bad = 1; }
    if (bad) { continue; }
    memcpy(P + 3 * a, np, 24); for (int i = 0; i < 10; i++) Q[10 * a + i] += Q[10 * b + i]; vd[b] = 1; ver[a]++;
    IV nv2 = {0}; for (int s = 0; s < 2; s++) { int v = s ? b : a; for (int q = 0; q < vf[v].n; q++) { int fi = vf[v].d[q]; if (fd[fi]) continue; int *g = F + 3 * fi, ha = g[0] == a || g[1] == a || g[2] == a, hb = g[0] == b || g[1] == b || g[2] == b; if (ha && hb) { fd[fi] = 1; live--; continue; } if (hb) for (int k = 0; k < 3; k++) if (g[k] == b) g[k] = a; ivp(&nv2, fi); } }
    free(vf[a].d); vf[a] = nv2;
    for (int q = 0; q < vf[a].n; q++) { int *g = F + 3 * vf[a].d[q]; for (int k = 0; k < 3; k++) { int w = g[k]; if (w == a) continue; HE ne = {ecost(P, Q, a, w, lock, bp), a, w, ver[a], ver[w]}; hpush(&H, &hn, &hc, ne); } }
  }
  int *mp = malloc(4 * nv), n = 0, m = 0; for (int i = 0; i < nv; i++) mp[i] = -1;
  for (int i = 0; i < nf; i++) if (!fd[i]) { for (int k = 0; k < 3; k++) { int v = F[3 * i + k]; if (mp[v] < 0) mp[v] = -2; } }
  for (int i = 0; i < nv; i++) if (mp[i] == -2) { mp[i] = n; memmove(P + 3 * n, P + 3 * i, 24); n++; }
  for (int i = 0; i < nf; i++) if (!fd[i]) { int a = mp[F[3 * i]], b = mp[F[3 * i + 1]], c = mp[F[3 * i + 2]]; if (a == b || b == c || a == c) continue; F[3 * m] = a; F[3 * m + 1] = b; F[3 * m + 2] = c; m++; }
  *onv = n; for (int i = 0; i < nv; i++) free(vf[i].d); free(vf); free(Q); free(ver); free(fd); free(vd); free(H); free(mp); return m;
}

/* ---------------------------------------------------------------- preview renderer: rect lights with shadows, probe-like ambient, glossy reflection of lights */
typedef struct { const unsigned char *alb, *nrm, *msk; int w; } Tex; /* 8-bit rgb */
static float s2l[256]; static int s2l_ok = 0;
static v3 samp(const unsigned char *t, int w, float u, float v, int srgb) {
  u = u * w - .5f; v = v * w - .5f; int x = (int)floorf(u), y = (int)floorf(v); float fx = u - x, fy = v - y; float r[3] = {0, 0, 0};
  for (int k = 0; k < 4; k++) { int X = MIN(w - 1, MAX(0, x + (k & 1))), Y = MIN(w - 1, MAX(0, y + (k >> 1))); float g = ((k & 1) ? fx : 1 - fx) * ((k >> 1) ? fy : 1 - fy); const unsigned char *p = t + 3 * (Y * w + X); for (int c = 0; c < 3; c++) r[c] += g * (srgb ? s2l[p[c]] : p[c] / 255.f); }
  return V(r[0], r[1], r[2]);
}
/* lights: 13 floats: centre3 u3 v3 colour3 spread ; env: up3 mid3 down3 ; mats: 12 floats: const albedo3 rough metal emis3 emisAmt hastex pad2 */
void render(void *bp, const float *VN, const float *UV, const int *F, const int *FM, const Tex *tex, const float *mats, const float *cam, int W, int H, int spp, int nl, const float *L, const float *env, float aoK, float *out, int *ido) {
  BVH *b = bp; if (!s2l_ok) { for (int i = 0; i < 256; i++) { float c = i / 255.f; s2l[i] = c <= .04045f ? c / 12.92f : powf((c + .055f) / 1.055f, 2.4f); } s2l_ok = 1; }
  v3 eye = ld(cam), R = ld(cam + 3), U = ld(cam + 6), D = ld(cam + 9); float th = cam[12], ortho = cam[13]; int g = (int)(sqrtf(spp) + .5f);
#pragma omp parallel for num_threads(NT) schedule(dynamic, 4)
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
    v3 acc = V(0, 0, 0); float cov = 0; int oid = -1; uint32_t rs = hsh(y * 4099 + x);
    for (int s = 0; s < g * g; s++) {
      float px = ((x + ((s % g) + .5f) / g) / W * 2 - 1) * W / H, py = 1 - (y + ((s / g) + .5f) / g) / H * 2; v3 o, d;
      if (ortho > 0) { o = add(eye, add(mul(R, px * ortho), mul(U, py * ortho))); d = D; } else { o = eye; d = norm(add(D, add(mul(R, px * th), mul(U, py * th)))); }
      float t, u, v; int h = trace(b, o, d, 1e-4f, 1e4f, 0, &t, &u, &v);
      if (h < 0) { for (int k = 0; k < nl; k++) { const float *q = L + 13 * k; v3 n = cross(ld(q + 3), ld(q + 6)); float dn = dot(d, n); if (dn > -1e-9f) continue; v3 c = sub(ld(q), o); float tt = dot(c, n) / dn; v3 p = sub(add(o, mul(d, tt)), ld(q)); float a = dot(p, ld(q + 3)) / dot(ld(q + 3), ld(q + 3)), bb = dot(p, ld(q + 6)) / dot(ld(q + 6), ld(q + 6)); if (tt > 0 && fabsf(a) < 1 && fabsf(bb) < 1 && q[12] > 1.5f) acc = add(acc, ld(q + 9)); }
        float up = d.y; v3 e = up > 0 ? add(mul(ld(env + 3), 1 - up), mul(ld(env), up)) : add(mul(ld(env + 3), 1 + up), mul(ld(env + 6), -up)); acc = add(acc, mul(e, env[9])); continue; }
      cov += 1; int fi = b->id[h]; oid = fi; const int *f = F + 3 * fi; float w0 = 1 - u - v; const float *tv = b->tv + 9 * h; v3 e1 = ld(tv + 3), e2 = ld(tv + 6), gn = norm(cross(e1, e2));
      v3 n = norm(add(add(mul(ld(VN + 3 * f[0]), w0), mul(ld(VN + 3 * f[1]), u)), mul(ld(VN + 3 * f[2]), v))); int m = FM[fi]; const float *M = mats + 12 * m; int back = dot(gn, d) > 0; if (back) { gn = mul(gn, -1); n = mul(n, -1); }
      v3 al = ld(M), em = V(0, 0, 0); float ro = M[3], me = M[4], ao = 1; v3 P = add(o, mul(d, t));
      if (M[9] > .5f) {
        const Tex *T = tex + m; const float *a = UV + 2 * f[0], *bb = UV + 2 * f[1], *c = UV + 2 * f[2]; float uu = a[0] * w0 + bb[0] * u + c[0] * v, vv = a[1] * w0 + bb[1] * u + c[1] * v;
        v3 A = samp(T->alb, T->w, uu, vv, 1), N = samp(T->nrm, T->w, uu, vv, 0), K = samp(T->msk, T->w, uu, vv, 0); al = had(al, A); ro = N.z; me = K.x; ao = K.z; em = mul(ld(M + 5), K.y * M[8]);
        float nx = N.x * 2 - 1, ny = N.y * 2 - 1, nz = sqrtf(MAX(0.05f, 1 - nx * nx - ny * ny)); float du1 = bb[0] - a[0], dv1 = bb[1] - a[1], du2 = c[0] - a[0], dv2 = c[1] - a[1], r = du1 * dv2 - du2 * dv1; r = r > 0 ? 1 : -1;
        v3 T1 = mul(sub(mul(e1, dv2), mul(e2, dv1)), r), B1 = mul(sub(mul(e2, du1), mul(e1, du2)), -r); /* image up = -v */
        T1 = sub(T1, mul(n, dot(T1, n))); B1 = sub(B1, mul(n, dot(B1, n))); float ml = sqrtf(MAX(dot(T1, T1), dot(B1, B1))); if (ml > 1e-20f) { T1 = mul(T1, 1 / ml); B1 = mul(B1, 1 / ml); n = norm(add(add(mul(T1, nx), mul(B1, ny)), mul(n, nz))); }
      }
      v3 Vw = mul(d, -1); float nv = MAX(dot(n, Vw), 1e-3f); ro = MAX(.045f, ro); float a2 = ro * ro; a2 *= a2; v3 F0 = add(mul(V(.04f, .04f, .04f), 1 - me), mul(al, me)), df = mul(al, 1 - me); v3 col = em;
      float up = n.y; v3 E = up > 0 ? add(mul(ld(env + 3), 1 - up), mul(ld(env), up)) : add(mul(ld(env + 3), 1 + up), mul(ld(env + 6), -up)); float aok = 1 - aoK * (1 - ao); col = add(col, mul(had(df, E), aok));
      float fr = powf(1 - nv, 5); v3 Fr = V(F0.x + (MAX(1 - ro, F0.x) - F0.x) * fr, F0.y + (MAX(1 - ro, F0.y) - F0.y) * fr, F0.z + (MAX(1 - ro, F0.z) - F0.z) * fr); v3 rd = sub(mul(n, 2 * dot(n, Vw)), Vw); up = rd.y;
      v3 Rf = up > 0 ? add(mul(ld(env + 3), 1 - up), mul(ld(env), up)) : add(mul(ld(env + 3), 1 + up), mul(ld(env + 6), -up)); col = add(col, mul(had(Fr, Rf), aok));
      for (int k = 0; k < nl; k++) {
        const float *q = L + 13 * k; v3 lc = ld(q), lu = ld(q + 3), lv = ld(q + 6), li = ld(q + 9); v3 ln = norm(cross(lu, lv)); float A = 4 * sqrtf(dot(lu, lu) * dot(lv, lv));
        v3 lp = add(lc, add(mul(lu, rnd(&rs) * 2 - 1), mul(lv, rnd(&rs) * 2 - 1))), w = sub(lp, P); float d2 = dot(w, w), dl = sqrtf(d2); w = mul(w, 1 / dl); float cl = -dot(w, ln), nl_ = dot(n, w); if (cl <= 0) continue;
        int sh = trace(b, add(P, mul(gn, 1e-3f)), w, 1e-4f, dl - 1e-3f, 1, 0, 0, 0) >= 0; if (dot(gn, w) < 0) sh = 1;
        if (nl_ > 0 && !sh) { float k2 = A * cl / d2 * nl_ / 3.14159f; col = add(col, mul(had(df, li), k2)); }
        /* glossy: representative point on the rect */
        float dn = dot(rd, ln); v3 rp = lc; if (dn < -1e-4f) { float tt = dot(sub(lc, P), ln) / dn; v3 pp = sub(add(P, mul(rd, tt)), lc); float aa = dot(pp, lu) / dot(lu, lu), bb2 = dot(pp, lv) / dot(lv, lv); aa = MAX(-1, MIN(1, aa)); bb2 = MAX(-1, MIN(1, bb2)); rp = add(lc, add(mul(lu, aa), mul(lv, bb2))); }
        v3 wl = sub(rp, P); float r2 = dot(wl, wl), rl = sqrtf(r2); wl = mul(wl, 1 / rl); float nl2 = dot(n, wl); if (nl2 <= 0) continue; int sh2 = trace(b, add(P, mul(gn, 1e-3f)), wl, 1e-4f, rl - 1e-3f, 1, 0, 0, 0) >= 0; if (sh2) continue;
        v3 hv = norm(add(wl, Vw)); float nh = MAX(dot(n, hv), 0), vh = MAX(dot(Vw, hv), 0); float ap = MIN(1.f, ro * ro + .5f * sqrtf(A) / (2 * rl)), nrm = (ro * ro) / ap; nrm *= nrm; float dd = nh * nh * (a2 - 1) + 1, Dg = a2 / (3.14159f * dd * dd) * nrm;
        float kk = (ro + 1) * (ro + 1) / 8, Gg = 1 / ((nv * (1 - kk) + kk) * (nl2 * (1 - kk) + kk)) * .25f, ff = powf(1 - vh, 5); v3 Fs = V(F0.x + (1 - F0.x) * ff, F0.y + (1 - F0.y) * ff, F0.z + (1 - F0.z) * ff); float lcos = MAX(-dot(wl, ln), 0.f);
        col = add(col, mul(had(Fs, li), Dg * Gg * nl2 * A * lcos / r2));
      }
      acc = add(acc, col);
    }
    float k = 1.f / (g * g); float *O = out + 4 * (y * W + x); O[0] = acc.x * k; O[1] = acc.y * k; O[2] = acc.z * k; O[3] = cov * k; if (ido) ido[y * W + x] = oid;
  }
}

/* exact signed distance to a polygon in 2D (negative inside) */
void poly2(const double *p, int n, const double *v, int k, double *out) {
  double *e = malloc(sizeof(double) * 5 * k);
  for (int i = 0; i < k; i++) { int j = i ? i - 1 : k - 1; double ex = v[2 * j] - v[2 * i], ey = v[2 * j + 1] - v[2 * i + 1]; e[5 * i] = ex; e[5 * i + 1] = ey; double l = ex * ex + ey * ey; e[5 * i + 2] = l > 1e-24 ? 1 / l : 0; }
#pragma omp parallel for num_threads(NT) schedule(static) if (n > 20000)
  for (int q = 0; q < n; q++) {
    double x = p[2 * q], y = p[2 * q + 1], d = 1e30; int s = 0;
    for (int i = 0; i < k; i++) {
      double wx = x - v[2 * i], wy = y - v[2 * i + 1], ex = e[5 * i], ey = e[5 * i + 1], t = (wx * ex + wy * ey) * e[5 * i + 2]; t = t < 0 ? 0 : t > 1 ? 1 : t; double a = wx - t * ex, b = wy - t * ey, m = a * a + b * b; if (m < d) d = m;
      double y0 = v[2 * i + 1], y1 = y0 + ey; if ((y >= y0) != (y >= y1)) { double xx = v[2 * i] + (y - y0) / ey * ex; if (x < xx) s ^= 1; }
    }
    out[q] = s ? -sqrt(d) : sqrt(d);
  }
  free(e);
}
